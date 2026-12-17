import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as inventory_app
from app import create_app


class OrderStatusWorkflowTests(unittest.TestCase):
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
            minimum='5', target='20', cost='1000', stock='3'
        )
        self.post('/orders', product_id='1', quantity='4')

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def database_rows(self, query):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(query).fetchall()
        finally:
            connection.close()

    def test_receiving_order_creates_exactly_one_movement(self):
        response = self.post('/orders/1/Received')
        self.assertIn(b'Changes saved successfully', response.data)
        movements = self.database_rows(
            "SELECT quantity, reason FROM movements WHERE product_id=1"
        )
        self.assertEqual(len(movements), 2)
        self.assertEqual(movements[-1], (4, 'Purchase order #1'))

    def test_repeated_receipt_does_not_add_stock_twice(self):
        self.post('/orders/1/Received')
        self.post('/orders/1/Received')
        stock = self.database_rows(
            "SELECT stock FROM products WHERE id=1"
        )[0][0]
        self.assertEqual(stock, 7)
        receipts = self.database_rows(
            "SELECT id FROM movements WHERE reason='Purchase order #1'"
        )
        self.assertEqual(len(receipts), 1)

    def test_invalid_order_status_is_rejected(self):
        response = self.post('/orders/1/Delivered')
        self.assertIn(b'Invalid status', response.data)
        status = self.database_rows(
            "SELECT status FROM orders WHERE id=1"
        )[0][0]
        self.assertEqual(status, 'Pending')

    def test_repeated_cancellation_does_not_change_order(self):
        self.post('/orders/1/Cancelled')
        response = self.post('/orders/1/Cancelled')
        self.assertIn(b'Order already closed or missing', response.data)
        status = self.database_rows(
            "SELECT status FROM orders WHERE id=1"
        )[0][0]
        self.assertEqual(status, 'Cancelled')



if __name__ == '__main__':
    unittest.main()


