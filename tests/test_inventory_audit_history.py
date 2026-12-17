import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class InventoryAuditHistoryTests(unittest.TestCase):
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
            '/products', sku='A1', name='Cable', category='Electronics',
            supplier_id='1', minimum='5', target='20',
            cost='1000', stock='3'
        )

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
            return connection.execute(sql).fetchall()
        finally:
            connection.close()

    def test_stock_history_shows_product_name_and_sku(self):
        response = self.client.get('/stock')
        self.assertIn(b'Cable', response.data)
        self.assertIn(b'A1', response.data)

    def test_stock_history_displays_opening_stock(self):
        response = self.client.get('/stock')
        self.assertIn(b'Opening stock', response.data)
        self.assertEqual(
            self.query("""
                SELECT quantity, reason FROM movements
                WHERE product_id=1
            """),
            [(3, 'Opening stock')]
        )

    def test_stock_history_orders_latest_movements_first(self):
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='in', reason='First delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='1',
            direction='out', reason='Latest dispatch'
        )
        response = self.client.get('/stock')
        first = response.data.index(b'Latest dispatch')
        second = response.data.index(b'First delivery')
        third = response.data.index(b'Opening stock')
        self.assertLess(first, second)
        self.assertLess(second, third)

    def test_stock_history_keeps_signed_movement_quantities(self):
        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='Restock'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Dispatch'
        )
        self.assertEqual(
            self.query("""
                SELECT quantity, reason FROM movements
                WHERE reason IN ('Restock', 'Dispatch')
                ORDER BY id
            """),
            [(4, 'Restock'), (-2, 'Dispatch')]
        )

    def test_stock_history_includes_movements_for_multiple_products(self):
        self.post(
            '/products', sku='B2', name='Keyboard',
            category='Electronics', supplier_id='1',
            minimum='2', target='10', cost='2000', stock='5'
        )
        response = self.client.get('/stock')
        self.assertIn(b'Cable', response.data)
        self.assertIn(b'Keyboard', response.data)
        self.assertIn(b'A1', response.data)
        self.assertIn(b'B2', response.data)


if __name__ == '__main__':
    unittest.main()
