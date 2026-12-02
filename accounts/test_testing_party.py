"""Profile and account bugs reported at the testing party (#156, #159, #160, #162, #163, #172)."""

import importlib
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.urls import reverse

from .forms import RegisterForm
from .models import Profile
from .test_admin_access import AdminAccessTestCase

User = get_user_model()
PASSWORD = 'Hudson-River-Run-77'
EMAIL_INDEX_MIGRATION = importlib.import_module('accounts.migrations.0007_user_email_ci_unique')


def register(client, **overrides):
    data = {
        'display_username': 'parkfan',
        'email': 'parkfan@nyu.edu',
        'password1': PASSWORD,
        'password2': PASSWORD,
        **overrides,
    }
    return client.post(reverse('register'), data)


class DotUsernameTests(TestCase):
    """#172: "." and ".." pass Django's username validator but break /users/<username>/."""

    def test_registration_rejects_usernames_made_only_of_dots(self):
        for username in ('.', '..', '....'):
            with self.subTest(username=username):
                response = register(self.client, display_username=username)
                self.assertContains(response, 'Usernames can&#x27;t be only dots.')
        self.assertFalse(User.objects.exists())

    def test_profile_edit_rejects_usernames_made_only_of_dots(self):
        user = User.objects.create_user('runner', 'runner@nyu.edu', PASSWORD)
        Profile.objects.create(user=user, display_username='runner')
        self.client.force_login(user)

        response = self.client.post(reverse('edit_profile'), {'display_username': '..'})

        self.assertContains(response, 'Usernames can&#x27;t be only dots.')
        user.refresh_from_db()
        self.assertEqual(user.username, 'runner')

    def test_usernames_with_dots_and_other_characters_still_work(self):
        response = register(self.client, display_username='j.doe.')

        self.assertRedirects(response, reverse('register_profile'))
        self.assertEqual(reverse('public_profile', kwargs={'username': 'j.doe.'}), '/users/j.doe./')


class EmailUniqueTests(TestCase):
    """#160: one account per email, ignoring case, so every account can log in."""

    def test_database_refuses_the_same_email_in_a_different_case(self):
        User.objects.create_user('first', 'Same@nyu.edu', PASSWORD)

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user('second', 'same@NYU.edu', PASSWORD)

    def test_accounts_without_an_email_are_still_allowed(self):
        User.objects.create_user('staff1', '', PASSWORD)
        User.objects.create_user('staff2', '', PASSWORD)

        self.assertEqual(User.objects.filter(email='').count(), 2)

    def test_simultaneous_sign_up_gets_a_form_error_instead_of_a_second_account(self):
        User.objects.create_user('first', 'Same@nyu.edu', PASSWORD)

        # Stand in for a second sign-up that passed the email check before the first one saved.
        with patch.object(RegisterForm, 'clean_email', lambda form: form.cleaned_data['email']):
            response = register(self.client, display_username='second', email='same@nyu.edu')

        self.assertContains(response, 'That username or email is no longer available.')
        self.assertEqual(User.objects.filter(email__iexact='same@nyu.edu').count(), 1)
        self.assertEqual(authenticate(username='SAME@nyu.edu', password=PASSWORD).username, 'first')


class EmailIndexMigrationTests(TestCase):
    """The #160 migration stops on emails that already clash instead of half-applying."""

    class SchemaEditor:
        quote_name = staticmethod(connection.ops.quote_name)

        def execute(self, sql):
            with connection.cursor() as cursor:
                cursor.execute(sql)

    def setUp(self):
        # Each test runs in a transaction, so the index comes back afterwards.
        self.SchemaEditor().execute(f'DROP INDEX {EMAIL_INDEX_MIGRATION.INDEX}')

    def test_migration_lists_emails_that_already_belong_to_two_accounts(self):
        User.objects.create_user('first', 'Same@nyu.edu', PASSWORD)
        User.objects.create_user('second', 'same@nyu.edu', PASSWORD)
        User.objects.create_user('staff1', '', PASSWORD)
        User.objects.create_user('staff2', '', PASSWORD)

        with self.assertRaisesMessage(RuntimeError, 'run the migration again: same@nyu.edu'):
            EMAIL_INDEX_MIGRATION.add_index(apps, self.SchemaEditor())

    def test_migration_adds_the_index_when_emails_are_unique(self):
        User.objects.create_user('first', 'Same@nyu.edu', PASSWORD)

        EMAIL_INDEX_MIGRATION.add_index(apps, self.SchemaEditor())

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user('second', 'same@nyu.edu', PASSWORD)


class AdminEmailTests(AdminAccessTestCase):
    def test_admin_form_says_when_another_account_has_the_email(self):
        self.client.force_login(self.superuser)

        response = self.post_user_change(self.participant, email='HOST@example.test')

        self.assertContains(response, 'Another account already uses this email.')
        self.participant.refresh_from_db()
        self.assertEqual(self.participant.email, 'player@example.test')

    def test_admin_forms_reject_usernames_made_only_of_dots(self):
        self.client.force_login(self.superuser)

        change = self.post_user_change(self.participant, username='..')
        add = self.client.post(
            reverse('admin:auth_user_add'),
            {'username': '.', 'usable_password': 'false', 'password1': '', 'password2': ''},
        )

        self.assertContains(change, 'Usernames can&#x27;t be only dots.')
        self.assertContains(add, 'Usernames can&#x27;t be only dots.')
        self.participant.refresh_from_db()
        self.assertEqual(self.participant.username, 'player')
        self.assertFalse(User.objects.filter(username='.').exists())

    def test_admin_add_form_still_creates_accounts(self):
        # AccountCreationForm calls super().clean_username(), which UserCreationForm provides.
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse('admin:auth_user_add'),
            {'username': 'new.player', 'usable_password': 'false', 'password1': '', 'password2': ''},
        )

        created = User.objects.get(username='new.player')
        self.assertRedirects(response, reverse('admin:auth_user_change', args=[created.pk]))

    def test_admin_add_form_still_refuses_a_username_taken_in_another_case(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse('admin:auth_user_add'),
            {'username': 'PLAYER', 'usable_password': 'false', 'password1': '', 'password2': ''},
        )

        self.assertContains(response, 'A user with that username already exists.')

    def test_admin_can_still_change_an_email_to_a_free_one(self):
        self.client.force_login(self.superuser)

        self.post_user_change(self.participant, email='new-player@example.test')

        self.participant.refresh_from_db()
        self.assertEqual(self.participant.email, 'new-player@example.test')


class SelfSuspendTests(AdminAccessTestCase):
    """#159 was fixed by #145; this pins the exact case from the report."""

    def test_administrators_own_active_box_is_read_only(self):
        self.client.force_login(self.admin)

        page = self.client.get(self.user_change_url(self.admin))
        self.post_user_change(self.admin, is_active=False)

        self.assertNotContains(page, 'name="is_active"')
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)


class ProfileLimitsTests(TestCase):
    """#163: text fields show their limit, and #156: big photos are stopped before upload."""

    def setUp(self):
        self.user = User.objects.create_user('runner', 'runner@nyu.edu', PASSWORD)
        self.client.force_login(self.user)

    def test_edit_page_marks_limited_fields_for_the_character_count(self):
        response = self.client.get(reverse('edit_profile'))
        content = response.content.decode()

        for name, limit in (
            ('display_username', 150),
            ('first_name', 150),
            ('last_name', 150),
            ('bio', 500),
            ('custom_sport', 50),
        ):
            with self.subTest(name=name):
                tag = content[content.index(f'name="{name}"') :]
                tag = tag[: tag.index('>')]
                self.assertIn('data-char-count', tag)
                self.assertIn(f'maxlength="{limit}"', tag)
        self.assertContains(response, 'js/char-count.js')
        self.assertContains(response, 'js/profile-photo.js')

    def test_bio_line_breaks_count_once_like_the_character_count(self):
        # Browsers send each line break as \r\n; char-count.js counts it once, so the server must too.
        bio = 'Pickup soccer\r\n' * 30 + 'x' * 70  # 490 characters with \n, 520 with \r\n

        response = self.client.post(reverse('edit_profile'), {'display_username': 'runner', 'bio': bio})

        self.assertRedirects(response, reverse('public_profile', kwargs={'username': 'runner'}))
        self.assertEqual(Profile.objects.get(user=self.user).bio, bio.replace('\r\n', '\n'))

    def test_sport_summary_text_has_its_own_element(self):
        response = self.client.get(reverse('edit_profile'))

        self.assertContains(response, 'id="profile-sport-summary-text"')
