import tempfile
import unittest
from pathlib import Path

from app import create_app


class ProductValidationTests(unittest.TestCase):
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

    def product_data(self, **overrides):
        data = {
            'sku': 'TEST-01',
            'name': 'Test Product',
            'category': 'Electronics',
            'supplier_id': '',
            'minimum': '5',
            'target': '20',
            'cost': '1000',
            'stock': '0'
        }
        data.update(overrides)
        return data

    def assert_rejected(self, response, message):
        self.assertIn(message.encode(), response.data)
        self.assertIn(b'No matching products found', response.data)

    def test_target_below_minimum_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(minimum='10', target='5')
        )
        self.assert_rejected(response, 'Target must be at least minimum')

    def test_missing_product_name_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(name='')
        )
        self.assert_rejected(response, 'Invalid name')

    def test_missing_sku_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(sku='')
        )
        self.assert_rejected(response, 'Invalid sku')

    def test_negative_minimum_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(minimum='-1')
        )
        self.assert_rejected(response, 'Invalid minimum')

    def test_non_numeric_cost_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(cost='invalid')
        )
        self.assert_rejected(response, 'invalid literal for int()')

    def test_excessive_target_is_rejected(self):
        response = self.post(
            '/products',
            **self.product_data(target='100000001')
        )
        self.assert_rejected(response, 'Invalid target')


if __name__ == '__main__':
    unittest.main()


