import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class PurchaseOrderWorkflowTests(unittest.TestCase):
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
        self.post('/orders', product_id='1', quantity='2')
        self.order_id = self.query(
            'SELECT id FROM orders ORDER BY id DESC LIMIT 1'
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

    def order_status(self):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(
                'SELECT status FROM orders WHERE id=?',
                (self.order_id,)
            ).fetchone()[0]
        finally:
            connection.close()

    def test_receiving_order_updates_stock_and_movement(self):
        response = self.post(
            f'/orders/{self.order_id}/Received'
        )
        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(self.stock(), 5)
        self.assertEqual(
            self.movements(), self.initial_movements + 1
        )
        self.assertEqual(self.order_status(), 'Received')
        self.assertEqual(
            self.query(
                'SELECT quantity FROM movements ORDER BY id DESC LIMIT 1'
            ),
            2
        )

    def test_cancelling_order_does_not_change_stock(self):
        response = self.post(
            f'/orders/{self.order_id}/Cancelled'
        )
        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.movements(), self.initial_movements)
        self.assertEqual(self.order_status(), 'Cancelled')

    def test_received_order_cannot_be_cancelled_again(self):
        self.post(f'/orders/{self.order_id}/Received')
        response = self.post(
            f'/orders/{self.order_id}/Cancelled'
        )
        self.assertIn(b'Order already closed or missing', response.data)
        self.assertEqual(self.stock(), 5)
        self.assertEqual(self.order_status(), 'Received')

    def test_cancelled_order_cannot_be_received(self):
        self.post(f'/orders/{self.order_id}/Cancelled')
        response = self.post(
            f'/orders/{self.order_id}/Received'
        )
        self.assertIn(b'Order already closed or missing', response.data)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.order_status(), 'Cancelled')

    def test_nonexistent_order_cannot_be_updated(self):
        response = self.post('/orders/999/Received')
        self.assertIn(b'Order already closed or missing', response.data)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.order_status(), 'Pending')


if __name__ == '__main__':
    unittest.main()

