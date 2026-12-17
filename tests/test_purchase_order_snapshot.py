import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class PurchaseOrderSnapshotTests(unittest.TestCase):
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
        self.post('/suppliers', name='Original Supplier', email='', phone='')
        self.post(
            '/products', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1250', stock='3'
        )

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def query(self, sql, params=()):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(sql, params).fetchall()
        finally:
            connection.close()

    def test_order_captures_product_cost_at_creation(self):
        self.post('/orders', product_id='1', quantity='4')

        self.assertEqual(
            self.query('SELECT quantity,cost FROM orders'),
            [(4, 1250)]
        )

    def test_order_keeps_original_cost_after_product_cost_change(self):
        self.post('/orders', product_id='1', quantity='4')
        self.post(
            '/products', id='1', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='2000'
        )

        self.assertEqual(
            self.query('SELECT cost FROM orders'),
            [(1250,)]
        )
        self.assertEqual(
            self.query('SELECT cost FROM products WHERE id=1'),
            [(2000,)]
        )

    def test_order_keeps_original_supplier_after_product_reassignment(self):
        self.post('/orders', product_id='1', quantity='4')
        self.post('/suppliers', name='New Supplier', email='', phone='')
        self.post(
            '/products', id='1', sku='A1', name='Cable',
            category='Electronics', supplier_id='2',
            minimum='5', target='20', cost='1250'
        )

        self.assertEqual(
            self.query('SELECT supplier_id FROM orders'),
            [(1,)]
        )
        self.assertEqual(
            self.query('SELECT supplier_id FROM products WHERE id=1'),
            [(2,)]
        )

    def test_multiple_orders_keep_independent_quantities_and_costs(self):
        self.post('/orders', product_id='1', quantity='4')
        self.post(
            '/products', id='1', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1800'
        )
        self.post('/orders', product_id='1', quantity='6')

        self.assertEqual(
            self.query(
                'SELECT quantity,cost FROM orders ORDER BY id'
            ),
            [(4, 1250), (6, 1800)]
        )

    def test_order_creation_does_not_change_current_stock(self):
        self.post('/orders', product_id='1', quantity='7')

        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'),
            [(3,)]
        )
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM movements'),
            [(1,)]
        )


if __name__ == '__main__':
    unittest.main()
