from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.test.utils import override_settings
from django.urls import reverse


class SimpleTest(TestCase):
    def test_home_status(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)


class LocalHostTest(SimpleTestCase):
    def test_home_accepts_local_development_hosts(self):
        factory = RequestFactory()
        for host in ('localhost:8000', '127.0.0.1:8000'):
            with self.subTest(host=host):
                request = factory.get('/', HTTP_HOST=host)
                self.assertEqual(request.get_host(), host)


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='admin@example.test',
    PASSWORD_RESET_TIMEOUT=3600,
)
class AdminPasswordResetTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username='admin',
            email='admin@example.test',
            password='Original-Strong-Password-2026!',
            is_staff=True,
            is_superuser=True,
        )

    def test_admin_login_links_to_email_reset_form(self):
        response = self.client.get(reverse('admin:login'))

        self.assertContains(response, reverse('admin_password_reset'))
        self.assertEqual(
            self.client.get(reverse('admin_password_reset')).status_code,
            200,
        )

    def test_email_reset_token_is_https_and_single_use(self):
        response = self.client.post(
            reverse('admin_password_reset'),
            {'email': self.admin.email},
            secure=True,
        )

        self.assertRedirects(
            response,
            reverse('password_reset_done'),
            fetch_redirect_response=False,
        )
        self.assertEqual(len(mail.outbox), 1)

        reset_url = next(
            line
            for line in mail.outbox[0].body.splitlines()
            if line.startswith('https://')
        )
        reset_path = urlsplit(reset_url).path
        self.assertIn('/admin/reset/', reset_path)

        response = self.client.get(reset_path, secure=True)
        self.assertEqual(response.status_code, 302)
        set_password_path = response['Location']
        self.assertEqual(
            self.client.get(set_password_path, secure=True).status_code,
            200,
        )

        response = self.client.post(
            set_password_path,
            {
                'new_password1': 'Changed-Strong-Password-2026!',
                'new_password2': 'Changed-Strong-Password-2026!',
            },
            secure=True,
        )
        self.assertRedirects(
            response,
            reverse('password_reset_complete'),
            fetch_redirect_response=False,
        )

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('Changed-Strong-Password-2026!'))
        response = self.client.get(reset_path, secure=True)
        self.assertContains(response, 'password reset link was invalid', status_code=200)

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_expired_reset_token_is_rejected(self):
        self.client.post(
            reverse('admin_password_reset'),
            {'email': self.admin.email},
            secure=True,
        )
        reset_url = next(
            line
            for line in mail.outbox[0].body.splitlines()
            if line.startswith('https://')
        )

        response = self.client.get(urlsplit(reset_url).path, secure=True)

        self.assertContains(response, 'password reset link was invalid', status_code=200)

    def test_non_staff_account_does_not_receive_admin_reset_email(self):
        get_user_model().objects.create_user(
            username='visitor',
            email='visitor@example.test',
            password='Visitor-Strong-Password-2026!',
        )

        response = self.client.post(
            reverse('admin_password_reset'),
            {'email': 'visitor@example.test'},
        )

        self.assertRedirects(
            response,
            reverse('password_reset_done'),
            fetch_redirect_response=False,
        )
        self.assertEqual(mail.outbox, [])
