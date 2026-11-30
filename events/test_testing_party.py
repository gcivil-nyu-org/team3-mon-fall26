"""Regression checks for testing-party input validation and stale navigation."""

from urllib.parse import parse_qs, urlsplit

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.urls import reverse

from accounts.forms import ProfileSetupForm
from parks.forms import ReviewForm
from parks.models import Review
from .forms import EventCreateForm, EventUpdateForm
from .hub import EXPLORE_SESSION_KEY
from .models import Event, EventStatus, Message
from .test_event_edit import EventEditTestCase


class TextLimitTests(TestCase):
    def test_review_limit_and_browser_hint(self):
        self.assertTrue(ReviewForm({'rating': 5, 'body': 'a' * 2000}).is_valid())
        form = ReviewForm({'rating': 5, 'body': 'a' * 2001})
        self.assertIn('body', form.errors)
        self.assertIn('maxlength="2000"', str(form['body']))

    def test_multiline_review_and_bio_count_newlines_once(self):
        for field, limit in ((ReviewForm.base_fields['body'], 2000), (ProfileSetupForm.base_fields['bio'], 500)):
            body = 'a' * (limit - 2) + '\r\nb'
            self.assertEqual(len(field.clean(body)), limit)
            with self.assertRaises(ValidationError):
                field.clean('a' * (limit + 1))


class PartyFlowTests(EventEditTestCase):
    def test_capacity_invalid_input_is_preserved_and_rejected_on_create_and_edit(self):
        for form_class in (EventCreateForm, EventUpdateForm):
            for value in ('e', '1e2', '-1', '1.5', '10001'):
                with self.subTest(form=form_class.__name__, value=value):
                    form = form_class(self.payload(park=self.park.pk, capacity=value))
                    self.assertIn('capacity', form.errors)
            self.assertIn('type="text"', str(form_class()['capacity']))

    def test_host_playing_requires_room_for_another_player(self):
        for form_class in (EventCreateForm, EventUpdateForm):
            for capacity, playing, valid in ((1, 'on', False), (1, '', True), (2, 'on', True), ('', 'on', True)):
                form = form_class(self.payload(park=self.park.pk, capacity=capacity, host_is_playing=playing))
                self.assertEqual(form.is_valid(), valid, form.errors)

    def test_invalid_capacity_does_not_publish_or_change_event(self):
        count = Event.objects.count()
        response = self.client.post(reverse('event_create'), self.payload(park=self.park.pk, capacity='e'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Event.objects.count(), count)
        self.client.post(self.url, self.payload(capacity='e'))
        self.event.refresh_from_db()
        self.assertEqual(self.event.capacity, 10)

    def test_multiline_message_post_and_edit_boundary(self):
        body = 'a' * 1998 + '\r\nb'
        url = reverse('event_message_post', args=[self.event.pk])
        response = self.client.post(url, {'body': body}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        message = Message.objects.get(event=self.event)
        self.assertEqual(message.body, body.replace('\r\n', '\n'))
        edit = reverse('event_message_edit', args=[self.event.pk, message.pk])
        self.assertEqual(
            self.client.post(edit, {'body': body}, HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 200
        )
        for endpoint in (url, edit):
            self.assertEqual(
                self.client.post(endpoint, {'body': body + 'x'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code,
                400,
            )

    def test_oversized_review_create_and_edit_do_not_save(self):
        park_url = reverse('park_detail', args=[self.park.pk])
        self.client.post(park_url, {'rating': 5, 'body': 'a' * 2001})
        self.assertFalse(Review.objects.exists())
        review = Review.objects.create(park=self.park, user=self.host, rating=4, body='Original')
        self.client.post(reverse('park_review_edit', args=[review.pk]), {'rating': 5, 'body': 'a' * 2001})
        review.refresh_from_db()
        self.assertEqual(review.body, 'Original')

    def test_saved_page_recovers_after_results_shrink(self):
        for index in range(24):
            self.make_event(title=f'Other {index}')
        query = {'view': 'list', 'page': 2, 'sport': 'basketball'}
        page = self.client.get(reverse('event_list'), query)
        self.assertEqual(page.context['page_obj'].number, 2)
        saved = self.client.session[EXPLORE_SESSION_KEY]
        Event.objects.exclude(pk=self.event.pk).update(status=EventStatus.CANCELLED)
        response = self.client.get(reverse('event_list') + '?' + saved)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 1)
        self.assertNotIn('page', parse_qs(self.client.session[EXPLORE_SESSION_KEY]))
        result = self.client.get(reverse('explore_results'), query).json()
        self.assertNotIn('page', parse_qs(urlsplit(result['url']).query))
        self.assertIn('sport=basketball', self.client.session[EXPLORE_SESSION_KEY])
        Event.objects.update(status=EventStatus.CANCELLED)
        self.assertEqual(self.client.get(reverse('event_list'), query).status_code, 200)
