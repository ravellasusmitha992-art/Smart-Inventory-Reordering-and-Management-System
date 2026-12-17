import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class StockMovementValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = str(Path(self.temp.name) / 'test.db')
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': self.database
        })
        self.client = self.app.test_client()
        self.client.get('/setup')
        self.post('/setup', username='admin', password='test-password')
        self.post('/login', username='admin', password='test-password')
        self.post('/suppliers', name='Supplier', email='', phone='')
        self.post(
            '/products',
            sku='A1', name='Cable', category='Electronics',
            supplier_id='1', minimum='5', target='20',
            cost='1000', stock='3'
        )
        self.initial_stock = self.stock_values()
        self.initial_movements = self.movement_count()

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def query_value(self, sql):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(sql).fetchone()[0]
        finally:
            connection.close()

    def stock_values(self):
        return self.query_value(
            'SELECT stock FROM products WHERE id=1'
        )

    def movement_count(self):
        return self.query_value(
            'SELECT COUNT(*) FROM movements'
        )

    def assert_rejected_without_changes(self, response, message):
        self.assertIn(message, response.data)
        self.assertEqual(self.stock_values(), self.initial_stock)
        self.assertEqual(self.movement_count(), self.initial_movements)

    def test_invalid_direction_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='2',
            direction='sideways', reason='Test'
        )
        self.assert_rejected_without_changes(response, b'Invalid movement')

    def test_zero_quantity_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='0',
            direction='in', reason='Test'
        )
        self.assert_rejected_without_changes(response, b'Invalid quantity')

    def test_negative_quantity_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='-2',
            direction='in', reason='Test'
        )
        self.assert_rejected_without_changes(response, b'Invalid quantity')

    def test_missing_reason_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='2',
            direction='in', reason=''
        )
        self.assert_rejected_without_changes(response, b'Invalid reason')

    def test_nonexistent_product_is_rejected(self):
        response = self.post(
            '/stock', product_id='999', quantity='2',
            direction='in', reason='Test'
        )
        self.assert_rejected_without_changes(
            response, b'Product not found or insufficient stock'
        )

    def test_valid_inbound_movement_updates_stock(self):
        response = self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='New delivery'
        )
        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(self.stock_values(), self.initial_stock + 4)
        self.assertEqual(self.movement_count(), self.initial_movements + 1)
        self.assertIn(b'+4', self.client.get('/stock').data)


if __name__ == '__main__':
    unittest.main()
