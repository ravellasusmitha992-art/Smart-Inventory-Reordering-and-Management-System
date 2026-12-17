import tempfile
import unittest
from pathlib import Path

from app import create_app


class SmartReorderWorkflowTests(unittest.TestCase):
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

    def test_smart_reorder_creates_order_for_suggested_quantity(self):
        self.post('/orders', product_id='1', quantity='2', smart='1')

        response = self.client.get('/orders')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'17', response.data)
        self.assertIn(b'Pending', response.data)

    def test_smart_reorder_accounts_for_existing_incoming_stock(self):
        self.post('/orders', product_id='1', quantity='4')
        self.post('/orders', product_id='1', quantity='2', smart='1')

        response = self.client.get('/orders')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'13', response.data)

    def test_smart_reorder_rejects_product_above_minimum_stock(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='6'
        )

        response = self.post(
            '/orders', product_id='2', quantity='2', smart='1'
        )

        self.assertIn(b'No reorder needed', response.data)

    def test_smart_reorder_rejects_product_already_at_target(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='20'
        )

        response = self.post(
            '/orders', product_id='2', quantity='2', smart='1'
        )

        self.assertIn(b'No reorder needed', response.data)

    def test_order_creation_requires_assigned_supplier(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='',
            minimum='5', target='20', cost='500', stock='3'
        )

        response = self.post('/orders', product_id='2', quantity='3')

        self.assertIn(b'Assign a supplier first', response.data)


if __name__ == '__main__':
    unittest.main()

