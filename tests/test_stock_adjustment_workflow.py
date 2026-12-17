import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class StockAdjustmentWorkflowTests(unittest.TestCase):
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
        self.initial_movements = self.query(
            'SELECT COUNT(*) FROM movements'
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
            return connection.execute(sql).fetchone()[0]
        finally:
            connection.close()

    def test_movement_failure_rolls_back_stock_update(self):
        connection = sqlite3.connect(self.database)
        try:
            connection.execute("""
                CREATE TRIGGER reject_movement
                BEFORE INSERT ON movements
                WHEN NEW.reason = 'Reject movement'
                BEGIN
                    SELECT RAISE(ABORT, 'movement write blocked');
                END
            """)
            connection.commit()
        finally:
            connection.close()

        response = self.post(
            '/stock', product_id='1', quantity='5',
            direction='in', reason='Reject movement'
        )

        self.assertNotIn(b'Changes saved successfully', response.data)
        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'), 3
        )
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM movements'),
            self.initial_movements
        )

    def test_multiple_adjustments_preserve_stock_and_audit_history(self):
        inbound = self.post(
            '/stock', product_id='1', quantity='5',
            direction='in', reason='Supplier delivery'
        )
        outbound = self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer dispatch'
        )

        self.assertIn(b'Changes saved successfully', inbound.data)
        self.assertIn(b'Changes saved successfully', outbound.data)
        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'), 6
        )
        self.assertEqual(
            self.query("""
                SELECT COUNT(*) FROM movements
                WHERE product_id=1
                AND reason IN ('Supplier delivery', 'Customer dispatch')
            """),
            2
        )
        self.assertEqual(
            self.query("""
                SELECT quantity FROM movements
                WHERE reason='Supplier delivery'
            """),
            5
        )
        self.assertEqual(
            self.query("""
                SELECT quantity FROM movements
                WHERE reason='Customer dispatch'
            """),
            -2
        )


if __name__ == '__main__':
    unittest.main()
