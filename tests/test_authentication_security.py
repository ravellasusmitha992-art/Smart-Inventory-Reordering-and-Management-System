import tempfile
import unittest
from pathlib import Path

from app import create_app


class AuthenticationSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': str(Path(self.temp.name) / 'test.db')
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get(path)
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def setup_admin(self):
        self.post('/setup', username='admin', password='test-password')

    def test_setup_rejects_short_password(self):
        response = self.post('/setup', username='admin', password='short')
        self.assertIn(b'10 characters', response.data)
        self.assertEqual(self.client.get('/login').status_code, 302)

    def test_login_rejects_invalid_password(self):
        self.setup_admin()
        response = self.post('/login', username='admin', password='wrong-password')
        self.assertIn(b'Invalid username or password', response.data)
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_login_rejects_unknown_username(self):
        self.setup_admin()
        response = self.post('/login', username='unknown', password='test-password')
        self.assertIn(b'Invalid username or password', response.data)
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_setup_redirects_after_account_creation(self):
        self.setup_admin()
        response = self.client.get('/setup')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/login'))

    def test_successful_login_clears_old_session_data(self):
        self.setup_admin()
        with self.client.session_transaction() as session:
            session['temporary'] = 'remove-me'
        response = self.post('/login', username='admin', password='test-password')
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertEqual(session.get('user'), 'admin')
            self.assertNotIn('temporary', session)


if __name__ == '__main__':
    unittest.main()
