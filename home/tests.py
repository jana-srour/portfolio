from django.test import RequestFactory, SimpleTestCase, TestCase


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


class AdminPasswordResetRemovalTest(SimpleTestCase):
    def test_admin_login_has_no_forgot_password_link(self):
        response = self.client.get('/admin/login/')

        self.assertNotContains(response, 'Forgotten your login credentials?')

    def test_password_reset_path_only_redirects_to_admin_login(self):
        response = self.client.get('/admin/password_reset/')

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('/admin/login/'))
