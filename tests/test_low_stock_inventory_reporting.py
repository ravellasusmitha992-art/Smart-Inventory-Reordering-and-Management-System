import tempfile
import unittest
from pathlib import Path

from app import create_app


class LowStockInventoryReportingTests(unittest.TestCase):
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
        self.post('/suppliers', name='Supplier', email='', phone='')
        self.post(
            '/products', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1000', stock='3'
        )

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def test_reorder_page_displays_low_stock_product(self):
        response = self.client.get('/reorder')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Cable', response.data)

    def test_reorder_page_excludes_products_above_minimum_stock(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='6'
        )

        response = self.client.get('/reorder')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Cable', response.data)
        self.assertNotIn(b'Mouse', response.data)

    def test_reorder_page_includes_product_at_minimum_stock(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='5'
        )

        response = self.client.get('/reorder')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Mouse', response.data)

    def test_suggested_quantity_uses_target_minus_current_stock(self):
        response = self.client.get('/reorder')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'17', response.data)

    def test_suggested_quantity_accounts_for_pending_incoming_stock(self):
        self.post('/orders', product_id='1', quantity='4')

        response = self.client.get('/reorder')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'13', response.data)


if __name__ == '__main__':
    unittest.main()
