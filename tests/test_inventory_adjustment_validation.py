import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class InventoryAdjustmentEdgeCaseTests(unittest.TestCase):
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
        self.initial_movements = self.movements()

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def query(self, sql):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(sql).fetchone()[0]
        finally:
            connection.close()

    def stock(self):
        return self.query('SELECT stock FROM products WHERE id=1')

    def movements(self):
        return self.query('SELECT COUNT(*) FROM movements')

    def test_valid_outbound_adjustment(self):
        response = self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Damaged items'
        )
        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(self.stock(), 1)
        self.assertEqual(self.movements(), self.initial_movements + 1)
        self.assertEqual(
            self.query('SELECT quantity FROM movements ORDER BY id DESC LIMIT 1'),
            -2
        )

    def test_outbound_adjustment_cannot_exceed_stock(self):
        response = self.post(
            '/stock', product_id='1', quantity='4',
            direction='out', reason='Stock correction'
        )
        self.assertIn(
            b'Product not found or insufficient stock',
            response.data
        )
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.movements(), self.initial_movements)

    def test_quantity_above_maximum_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='100000001',
            direction='in', reason='Bulk delivery'
        )
        self.assertIn(b'Invalid quantity', response.data)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.movements(), self.initial_movements)

    def test_non_numeric_quantity_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='abc',
            direction='in', reason='Delivery'
        )
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.movements(), self.initial_movements)

    def test_reason_longer_than_200_characters_is_rejected(self):
        response = self.post(
            '/stock', product_id='1', quantity='2',
            direction='in', reason='R' * 201
        )
        self.assertIn(b'Invalid reason', response.data)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.movements(), self.initial_movements)


if __name__ == '__main__':
    unittest.main()


