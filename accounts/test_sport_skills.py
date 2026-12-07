"""Members set a skill level for each of their favorite sports."""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from events.models import RSVP, Activity, Event
from parks.models import Borough, Park
from reports.targets import target_snapshot

from .models import Profile

User = get_user_model()
PASSWORD = 'Hudson-River-Run-77'


class SportSkillTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('parkfan', 'parkfan@nyu.edu', PASSWORD)
        cls.profile = Profile.objects.create(user=cls.user, display_username='parkfan')

    def setUp(self):
        self.client.force_login(self.user)

    def save_profile(self, sports, levels=None, **changes):
        """Submit Edit profile with `sports` ticked and `levels` as {sport: level} rows."""
        levels = levels or {}
        data = {
            'display_username': 'parkfan',
            'bio': '',
            'first_name': '',
            'last_name': '',
            'home_borough': '',
            'favorite_sports': sports,
            'skill_level': '',
            'sport_skill_name': list(levels),
            'sport_skill_level': list(levels.values()),
            **changes,
        }
        return self.client.post(reverse('edit_profile'), data)

    def refreshed(self):
        self.profile.refresh_from_db()
        return self.profile


class SetLevelsTests(SportSkillTestCase):
    def test_each_sport_keeps_its_own_level(self):
        response = self.save_profile(
            ['Basketball', 'Tennis', 'Running'],
            {'Basketball': 'competitive', 'Tennis': 'beginner', 'Running': ''},
        )
        self.assertEqual(response.status_code, 302)
        profile = self.refreshed()
        self.assertEqual(profile.sport_skill_levels, {'Basketball': 'competitive', 'Tennis': 'beginner'})
        self.assertEqual(
            profile.sport_skills(),
            [('Basketball', 'Competitive'), ('Tennis', 'Beginner / Casual'), ('Running', '')],
        )

    def test_previously_saved_custom_sport_can_have_a_level(self):
        Profile.objects.filter(pk=self.profile.pk).update(favorite_sports=['Basketball', 'Spikeball'])
        self.save_profile(['Basketball', 'Spikeball'], {'Spikeball': 'intermediate'})
        profile = self.refreshed()
        self.assertEqual(profile.favorite_sports, ['Basketball', 'Spikeball'])
        self.assertEqual(profile.sport_skill_levels, {'Spikeball': 'intermediate'})

    def test_add_another_sport_box_is_gone(self):
        page = self.client.get(reverse('edit_profile'))
        self.assertNotContains(page, 'Add another sport')
        self.assertNotContains(page, 'id="add-custom-sport"')

    def test_levels_match_sports_ignoring_case_and_use_the_saved_spelling(self):
        self.save_profile(['Basketball', 'basketball'], {'BASKETBALL': 'intermediate'})
        self.assertEqual(self.refreshed().sport_skill_levels, {'Basketball': 'intermediate'})

    def test_removing_a_sport_drops_its_level(self):
        self.save_profile(['Basketball', 'Tennis'], {'Basketball': 'competitive', 'Tennis': 'beginner'})
        self.save_profile(['Tennis'], {'Basketball': 'competitive', 'Tennis': 'beginner'})
        self.assertEqual(self.refreshed().sport_skill_levels, {'Tennis': 'beginner'})

    def test_changing_one_level_leaves_the_others(self):
        self.save_profile(['Basketball', 'Tennis'], {'Basketball': 'competitive', 'Tennis': 'beginner'})
        self.save_profile(['Basketball', 'Tennis'], {'Basketball': 'intermediate', 'Tennis': 'beginner'})
        self.assertEqual(self.refreshed().sport_skill_levels, {'Basketball': 'intermediate', 'Tennis': 'beginner'})

    def test_overall_level_is_still_saved(self):
        self.save_profile(['Tennis'], {'Tennis': 'beginner'}, skill_level='competitive')
        profile = self.refreshed()
        self.assertEqual((profile.skill_level, profile.sport_skill_levels), ('competitive', {'Tennis': 'beginner'}))

    def test_unknown_level_is_rejected_and_nothing_changes(self):
        self.save_profile(['Tennis'], {'Tennis': 'beginner'})
        response = self.save_profile(['Tennis', 'Soccer'], {'Tennis': 'pro', 'Soccer': 'beginner'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Choose a skill level from the list for each sport.')
        profile = self.refreshed()
        self.assertEqual((profile.favorite_sports, profile.sport_skill_levels), (['Tennis'], {'Tennis': 'beginner'}))

    def test_saving_without_rows_clears_levels(self):
        # A profile saved without JavaScript still sends a row for each sport shown, so no rows means no levels.
        self.save_profile(['Tennis'], {'Tennis': 'beginner'})
        self.save_profile(['Tennis'])
        self.assertEqual(self.refreshed().sport_skill_levels, {})


class EditPageTests(SportSkillTestCase):
    def test_edit_page_shows_a_row_per_sport_with_its_saved_level(self):
        self.save_profile(['Basketball', 'Tennis'], {'Basketball': 'competitive'})
        page = self.client.get(reverse('edit_profile'))
        rows = page.context['form'].sport_skill_rows
        self.assertEqual(rows, [{'sport': 'Basketball', 'level': 'competitive'}, {'sport': 'Tennis', 'level': ''}])
        self.assertContains(page, 'Skill level by sport')
        self.assertContains(page, '<input type="hidden" name="sport_skill_name" value="Basketball">', html=True)
        self.assertContains(page, '<option value="competitive" selected>Competitive</option>', html=True)
        self.assertContains(page, 'id="profile-sport-skill-template"')

    def test_list_is_hidden_until_a_sport_is_chosen(self):
        page = self.client.get(reverse('edit_profile'))
        self.assertContains(page, 'id="profile-sport-skills" hidden')

    def test_failed_save_reshows_the_submitted_levels(self):
        User.objects.create_user('taken', 'taken@nyu.edu', PASSWORD)
        response = self.save_profile(
            ['Basketball', 'Tennis'], {'Basketball': 'intermediate', 'Tennis': 'beginner'}, display_username='taken'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context['form'].sport_skill_rows,
            [{'sport': 'Basketball', 'level': 'intermediate'}, {'sport': 'Tennis', 'level': 'beginner'}],
        )


class ShownLevelsTests(SportSkillTestCase):
    def setUp(self):
        super().setUp()
        self.save_profile(['Basketball', 'Tennis'], {'Basketball': 'competitive'}, skill_level='beginner')

    def test_public_profile_lists_each_sport_with_its_level(self):
        page = self.client.get(reverse('public_profile', args=['parkfan']))
        self.assertContains(page, 'Basketball <span class="profile-tag-level">· Competitive</span>', html=True)
        self.assertContains(page, '<li class="event-badge">Tennis</li>', html=True)
        self.assertContains(page, 'Overall skill level')

    def test_roster_shows_the_level_for_the_events_sport_else_overall(self):
        park = Park.objects.create(gispropnum='SK1', name='Skill Park', borough=Borough.BROOKLYN)
        host = User.objects.create_user('host', 'host@nyu.edu', PASSWORD)
        expected = {Activity.BASKETBALL: 'Competitive', Activity.SOCCER: 'Beginner / Casual'}
        for activity, label in expected.items():
            with self.subTest(activity=activity):
                event = Event.objects.create(
                    organizer=host,
                    park=park,
                    title=f'{activity} game',
                    activity=activity,
                    date=timezone.localdate() + datetime.timedelta(days=3),
                    time=datetime.time(10),
                    description='x',
                )
                RSVP.objects.create(event=event, user=self.user)
                page = self.client.get(reverse('event_detail', args=[event.pk]))
                self.assertContains(page, f'<span class="event-roster-skill">{label}</span>', html=True)

    def test_skill_label_for_falls_back_to_nothing(self):
        profile = self.refreshed()
        profile.skill_level = ''
        self.assertEqual(profile.skill_label_for('Basketball'), 'Competitive')
        self.assertEqual(profile.skill_label_for('Soccer'), '')

    def test_report_snapshot_includes_the_levels(self):
        self.assertIn(
            'Favorite sports: Basketball (Competitive), Tennis', target_snapshot(User.objects.get(pk=self.user.pk))
        )
