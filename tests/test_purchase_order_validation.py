import tempfile
import unittest
from pathlib import Path

from app import create_app


class PurchaseOrderValidationTests(unittest.TestCase):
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

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def add_product(self, sku, name, supplier_id='1', stock='0'):
        self.post(
            '/products',
            sku=sku, name=name, category='Electronics',
            supplier_id=supplier_id, minimum='5', target='20',
            cost='1000', stock=stock
        )

    def test_zero_order_quantity_is_rejected(self):
        self.add_product('A1', 'Cable')
        response = self.post('/orders', product_id='1', quantity='0')

        self.assertIn(b'Invalid quantity', response.data)
        self.assertNotIn(b'Changes saved successfully', response.data)

    def test_negative_order_quantity_is_rejected(self):
        self.add_product('A2', 'Adapter')
        response = self.post('/orders', product_id='1', quantity='-3')

        self.assertIn(b'Invalid quantity', response.data)

    def test_order_without_supplier_is_rejected(self):
        self.add_product('A3', 'Mouse', supplier_id='')
        response = self.post('/orders', product_id='1', quantity='5')

        self.assertIn(b'Assign a supplier first', response.data)

    def test_nonexistent_product_order_is_rejected(self):
        response = self.post('/orders', product_id='999', quantity='5')

        self.assertIn(b'Assign a supplier first', response.data)

    def test_smart_order_without_reorder_need_is_rejected(self):
        self.add_product('A4', 'Keyboard', stock='10')
        response = self.post(
            '/orders', product_id='1', quantity='5', smart='1'
        )

        self.assertIn(b'No reorder needed', response.data)


if __name__ == '__main__':
    unittest.main()

