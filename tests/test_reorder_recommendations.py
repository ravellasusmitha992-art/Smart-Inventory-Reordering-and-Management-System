import tempfile
import unittest
from pathlib import Path

from app import create_app


class ReorderRecommendationTests(unittest.TestCase):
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
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def add_product(self, sku, name, stock, minimum=5, target=20):
        return self.post(
            '/products',
            sku=sku, name=name, category='Electronics',
            supplier_id='', minimum=str(minimum), target=str(target),
            cost='1000', stock=str(stock)
        )

    def test_stock_at_minimum_is_recommended(self):
        self.add_product('A1', 'Threshold Cable', 5)
        response = self.client.get('/reorder')

        self.assertIn(b'Threshold Cable', response.data)
        self.assertIn(b'15', response.data)
        self.assertIn(b'Assign supplier', response.data)

    def test_stock_above_minimum_is_not_recommended(self):
        self.add_product('A2', 'Healthy Cable', 6)
        response = self.client.get('/reorder')

        self.assertNotIn(b'Healthy Cable', response.data)
        self.assertIn(b'healthy stock levels', response.data)

    def test_only_low_stock_products_appear_in_reorder_list(self):
        self.add_product('A3', 'Low Stock Cable', 2)
        self.add_product('A4', 'Healthy Adapter', 10)
        response = self.client.get('/reorder')

        self.assertIn(b'Low Stock Cable', response.data)
        self.assertNotIn(b'Healthy Adapter', response.data)


if __name__ == '__main__':
    unittest.main()
