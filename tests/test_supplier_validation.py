import tempfile
import unittest
from pathlib import Path

from app import create_app


class SupplierValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': str(Path(self.temp.name) / 'test.db')
        })
        self.client = self.app.test_client()
        self.client.get('/setup')
        self.post('/setup', username='admin', password='test-password')
        self.post('/login', username='admin', password='test-password')

    def tearDown(self):
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def test_missing_supplier_name_is_rejected(self):
        response = self.post('/suppliers', name='', email='', phone='')
        self.assertIn(b'Invalid name', response.data)
        self.assertIn(b'No suppliers have been added yet', response.data)

    def test_whitespace_supplier_name_is_rejected(self):
        response = self.post('/suppliers', name='   ', email='', phone='')
        self.assertIn(b'Invalid name', response.data)
        self.assertIn(b'No suppliers have been added yet', response.data)

    def test_supplier_name_over_200_characters_is_rejected(self):
        response = self.post('/suppliers', name='S' * 201, email='', phone='')
        self.assertIn(b'Invalid name', response.data)
        self.assertIn(b'No suppliers have been added yet', response.data)

    def test_supplier_name_is_trimmed_when_saved(self):
        response = self.post(
            '/suppliers',
            name='  Acme Supplies  ',
            email='contact@example.com',
            phone='1234567890'
        )
        self.assertIn(b'Acme Supplies', response.data)
        self.assertNotIn(b'No suppliers have been added yet', response.data)


if __name__ == '__main__':
    unittest.main()
