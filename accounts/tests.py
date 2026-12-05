from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase
from django.urls import reverse

from buildhub.settings import get_email_backend, get_storage_config

User = get_user_model()
PASSWORD = 'StrongPass#2026'


def make_user(username='juan', role=User.Role.HOMEOWNER, email=None):
    return User.objects.create_user(
        username=username,
        email=email or f'{username}@example.com',
        password=PASSWORD,
        role=role,
        first_name='Test',
        last_name='User',
    )


class DeploymentSettingsTests(TestCase):
    def test_email_backend_defaults_to_console_locally_and_smtp_in_production(self):
        self.assertEqual(
            get_email_backend(debug=True, env={}),
            'django.core.mail.backends.console.EmailBackend',
        )
        self.assertEqual(
            get_email_backend(debug=False, env={}),
            'django.core.mail.backends.smtp.EmailBackend',
        )
        self.assertEqual(
            get_email_backend(debug=False, env={'DJANGO_EMAIL_BACKEND': 'custom.Backend'}),
            'custom.Backend',
        )

    def test_media_storage_stays_local_when_supabase_storage_is_not_configured(self):
        config = get_storage_config(env={})
        self.assertEqual(
            config['default']['BACKEND'],
            'django.core.files.storage.FileSystemStorage',
        )

    def test_supabase_storage_requires_all_credentials_and_uses_path_style(self):
        storage_env = {
            'DJANGO_STORAGE_BUCKET': 'profile-photos',
            'DJANGO_STORAGE_ENDPOINT_URL': 'https://project.storage.supabase.co/storage/v1/s3',
            'DJANGO_STORAGE_ACCESS_KEY_ID': 'access-key',
            'DJANGO_STORAGE_SECRET_ACCESS_KEY': 'secret-key',
            'DJANGO_STORAGE_REGION': 'ap-northeast-2',
        }
        config = get_storage_config(env=storage_env)
        self.assertEqual(config['default']['BACKEND'], 'storages.backends.s3.S3Storage')
        self.assertEqual(config['default']['OPTIONS']['addressing_style'], 'path')
        self.assertEqual(config['default']['OPTIONS']['bucket_name'], 'profile-photos')

        partial_env = {
            key: value
            for key, value in storage_env.items()
            if key != 'DJANGO_STORAGE_REGION'
        }
        with self.assertRaisesMessage(ImproperlyConfigured, 'DJANGO_STORAGE_REGION'):
            get_storage_config(env=partial_env)


class PublicHomeTests(TestCase):
    def test_home_displays_landing_page_to_visitors(self):
        response = self.client.get(reverse('accounts:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Renovation management, simplified')
        self.assertContains(response, 'Create an account')

    def test_home_sends_authenticated_users_to_dashboard(self):
        make_user('owner')
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('accounts:home'))
        self.assertRedirects(
            response,
            reverse('accounts:dashboard'),
            fetch_redirect_response=False,
        )


class RegistrationTests(TestCase):
    url = reverse('accounts:register')

    def data(self, **overrides):
        data = {
            'first_name': 'Juan',
            'last_name': 'Dela Cruz',
            'username': 'juandc',
            'email': 'juan@example.com',
            'role': User.Role.HOMEOWNER.value,
            'password1': PASSWORD,
            'password2': PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_success_hashes_password(self):
        response = self.client.post(self.url, self.data(), follow=True)
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertContains(response, 'Account created successfully')
        user = User.objects.get(username='juandc')
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.password.startswith('pbkdf2_sha256$'))
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.role, User.Role.HOMEOWNER)

    def test_register_contractor_role(self):
        self.client.post(self.url, self.data(role=User.Role.CONTRACTOR.value))
        self.assertEqual(User.objects.get(username='juandc').role, User.Role.CONTRACTOR)

    def test_required_fields(self):
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 200)
        errors = response.context['form'].errors
        for field in ('first_name', 'last_name', 'username', 'email', 'role', 'password1', 'password2'):
            self.assertIn(field, errors)
        self.assertEqual(User.objects.count(), 0)

    def test_invalid_email_format(self):
        response = self.client.post(self.url, self.data(email='not-an-email'))
        self.assertIn('email', response.context['form'].errors)
        self.assertEqual(User.objects.count(), 0)

    def test_duplicate_username(self):
        make_user(username='juandc', email='other@example.com')
        response = self.client.post(self.url, self.data())
        self.assertIn('username', response.context['form'].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_is_case_insensitive(self):
        make_user(username='someone', email='juan@example.com')
        response = self.client.post(self.url, self.data(email='JUAN@Example.com'))
        self.assertContains(response, 'already exists')
        self.assertEqual(User.objects.count(), 1)

    def test_password_confirmation_must_match(self):
        response = self.client.post(self.url, self.data(password2='DifferentPass#2026'))
        self.assertIn('password2', response.context['form'].errors)
        self.assertEqual(User.objects.count(), 0)

    def test_weak_password_rejected(self):
        response = self.client.post(self.url, self.data(password1='12345678', password2='12345678'))
        self.assertIn('password2', response.context['form'].errors)
        self.assertEqual(User.objects.count(), 0)


class LoginLogoutTests(TestCase):
    login_url = reverse('accounts:login')

    def test_login_homeowner_goes_to_homeowner_dashboard(self):
        make_user('owner', User.Role.HOMEOWNER)
        response = self.client.post(
            self.login_url, {'username': 'owner', 'password': PASSWORD}, follow=True
        )
        self.assertRedirects(response, reverse('accounts:homeowner_dashboard'))
        self.assertContains(response, 'Homeowner Dashboard')

    def test_login_contractor_goes_to_contractor_dashboard(self):
        make_user('builder', User.Role.CONTRACTOR)
        response = self.client.post(
            self.login_url, {'username': 'builder', 'password': PASSWORD}, follow=True
        )
        self.assertRedirects(response, reverse('accounts:contractor_dashboard'))
        self.assertContains(response, 'Contractor Dashboard')

    def test_invalid_credentials_show_error(self):
        make_user('owner')
        response = self.client.post(self.login_url, {'username': 'owner', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_ends_session(self):
        make_user('owner')
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.post(reverse('accounts:logout'), follow=True)
        self.assertRedirects(response, self.login_url)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_requires_post(self):
        make_user('owner')
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)


class PasswordResetTests(TestCase):
    def test_login_page_links_to_password_reset(self):
        response = self.client.get(reverse('accounts:login'))
        self.assertContains(response, 'Forgot your password?')
        self.assertContains(response, reverse('accounts:password_reset'))

    def test_password_reset_request_sends_email(self):
        user = make_user('owner', email='owner@example.com')
        with self.settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            response = self.client.post(
                reverse('accounts:password_reset'),
                {'email': user.email},
                follow=True,
            )
        self.assertRedirects(response, reverse('accounts:password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('password reset', mail.outbox[0].subject.lower())


class ProtectedPageTests(TestCase):
    def test_anonymous_users_are_sent_to_login(self):
        for name in (
            'dashboard',
            'homeowner_dashboard',
            'contractor_dashboard',
            'profile',
            'profile_edit',
        ):
            with self.subTest(page=name):
                url = reverse(f'accounts:{name}')
                response = self.client.get(url)
                self.assertRedirects(
                    response,
                    f"{reverse('accounts:login')}?next={url}",
                    fetch_redirect_response=False,
                )


class RoleDashboardTests(TestCase):
    def test_homeowner_cannot_open_contractor_dashboard(self):
        make_user('owner', User.Role.HOMEOWNER)
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('accounts:contractor_dashboard'), follow=True)
        self.assertRedirects(response, reverse('accounts:homeowner_dashboard'))
        self.assertContains(response, 'do not have access')
        self.assertNotContains(response, 'Contractor Dashboard')

    def test_contractor_cannot_open_homeowner_dashboard(self):
        make_user('builder', User.Role.CONTRACTOR)
        self.client.login(username='builder', password=PASSWORD)
        response = self.client.get(reverse('accounts:homeowner_dashboard'), follow=True)
        self.assertRedirects(response, reverse('accounts:contractor_dashboard'))
        self.assertContains(response, 'do not have access')

    def test_each_role_sees_its_own_navigation(self):
        make_user('owner', User.Role.HOMEOWNER)
        self.client.login(username='owner', password=PASSWORD)
        response = self.client.get(reverse('accounts:homeowner_dashboard'))
        self.assertContains(response, 'My Projects')
        self.assertNotContains(response, 'Assigned Jobs')

    def test_homeowner_dashboard_shows_actionable_summaries(self):
        from datetime import date

        from projects.models import Expense, Project, ProjectTask

        owner = make_user('summary-owner', User.Role.HOMEOWNER)
        project = Project.objects.create(
            owner=owner,
            title='Summary Project',
            estimated_budget='50000.00',
            start_date=date(2026, 11, 1),
            target_completion_date=date(2027, 1, 1),
        )
        ProjectTask.objects.create(
            project=project,
            title='Overdue milestone',
            due_date=date(2020, 1, 1),
            created_by=owner,
        )
        Expense.objects.create(
            project=project,
            description='Materials',
            amount='12500.00',
            date=date(2026, 11, 2),
            created_by=owner,
        )
        self.client.login(username='summary-owner', password=PASSWORD)
        response = self.client.get(reverse('accounts:homeowner_dashboard'))
        self.assertContains(response, 'Needs attention')
        self.assertContains(response, 'Overdue milestone')
        self.assertEqual(response.context['overdue_task_count'], 1)
        self.assertEqual(response.context['remaining_budget'], 37500)


class ProfileTests(TestCase):
    edit_url = reverse('accounts:profile_edit')

    def setUp(self):
        self.user = make_user('owner')
        self.client.login(username='owner', password=PASSWORD)

    def edit_data(self, **overrides):
        data = {
            'first_name': 'Juan',
            'last_name': 'Dela Cruz',
            'email': 'owner@example.com',
            'contact_number': '+63 912 345 6789',
        }
        data.update(overrides)
        return data

    def test_view_own_profile(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertContains(response, 'owner@example.com')
        self.assertContains(response, 'Homeowner')

    def test_update_profile(self):
        response = self.client.post(self.edit_url, self.edit_data(), follow=True)
        self.assertRedirects(response, reverse('accounts:profile'))
        self.assertContains(response, 'Your profile has been updated')
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Juan')
        self.assertEqual(self.user.contact_number, '+63 912 345 6789')

    def test_cannot_use_another_users_email(self):
        make_user('other', email='taken@example.com')
        response = self.client.post(self.edit_url, self.edit_data(email='taken@example.com'))
        self.assertIn('email', response.context['form'].errors)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'owner@example.com')

    def test_invalid_contact_number(self):
        response = self.client.post(self.edit_url, self.edit_data(contact_number='abc'))
        self.assertIn('contact_number', response.context['form'].errors)

    def test_editing_only_changes_own_profile(self):
        other = make_user('other')
        self.client.post(self.edit_url, self.edit_data(first_name='Changed'))
        other.refresh_from_db()
        self.assertEqual(other.first_name, 'Test')
        self.assertNotEqual(self.user.pk, other.pk)
