import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class ReorderWorkflowTests(unittest.TestCase):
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
            '/products', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1000', stock='2'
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

    def add_order(self, quantity):
        return self.post(
            '/orders', product_id='1', quantity=str(quantity)
        )

    def test_multiple_pending_orders_combine_incoming_quantity(self):
        self.add_order(3)
        self.add_order(4)

        self.assertEqual(
            self.query("""
                SELECT incoming FROM (
                    SELECT COALESCE(SUM(quantity), 0) AS incoming
                    FROM orders
                    WHERE product_id=1 AND status='Pending'
                )
            """),
            [(7,)]
        )
        response = self.client.get('/reorder')
        self.assertIn(b'11', response.data)

    def test_receiving_order_updates_stock_and_clears_incoming(self):
        self.add_order(5)

        self.post('/orders/1/Received')

        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'),
            [(7,)]
        )
        self.assertEqual(
            self.query(
                "SELECT status FROM orders WHERE id=1"
            ),
            [('Received',)]
        )
        self.assertEqual(
            self.query(
                "SELECT COUNT(*) FROM orders WHERE status='Pending'"
            ),
            [(0,)]
        )
        self.assertEqual(
            self.query(
                "SELECT quantity, reason FROM movements WHERE product_id=1 ORDER BY id DESC LIMIT 1"
            ),
            [(5, 'Purchase order #1')]
        )
        self.assertNotIn(b'Cable', self.client.get('/reorder').data)
    def test_cancelling_order_restores_reorder_requirement(self):
        self.add_order(5)

        before = self.client.get('/reorder')
        self.assertIn(b'13', before.data)

        self.post('/orders/1/Cancelled')

        after = self.client.get('/reorder')
        self.assertIn(b'18', after.data)
        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'),
            [(2,)]
        )

    def test_pending_order_reduces_suggested_quantity(self):
        initial = self.client.get('/reorder')
        self.assertIn(b'18', initial.data)

        self.add_order(8)

        updated = self.client.get('/reorder')
        self.assertIn(b'10', updated.data)
        self.assertEqual(
            self.query("""
                SELECT status, quantity FROM orders WHERE id=1
            """),
            [('Pending', 8)]
        )


if __name__ == '__main__':
    unittest.main()



