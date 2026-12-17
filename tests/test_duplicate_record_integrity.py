import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class DuplicateRecordIntegrityTests(unittest.TestCase):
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

    def add_supplier(self, name):
        return self.post('/suppliers', name=name, email='', phone='')

    def add_product(self, sku, name):
        return self.post(
            '/products', sku=sku, name=name, category='Electronics',
            supplier_id='', minimum='2', target='10', cost='500', stock='0'
        )

    def test_duplicate_product_sku_is_rejected(self):
        self.add_product('SKU-1', 'Cable')
        response = self.add_product('SKU-1', 'Adapter')

        self.assertIn(b'UNIQUE constraint failed', response.data)
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM products'), [(1,)]
        )

    def test_duplicate_supplier_name_is_rejected(self):
        self.add_supplier('Acme')
        response = self.add_supplier('Acme')

        self.assertIn(b'UNIQUE constraint failed', response.data)
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM suppliers'), [(1,)]
        )

    def test_duplicate_product_update_preserves_original_record(self):
        self.add_product('SKU-1', 'Cable')
        self.add_product('SKU-2', 'Adapter')

        response = self.post(
            '/products', id='1', sku='SKU-2', name='Changed Cable',
            category='Electronics', supplier_id='', minimum='2',
            target='10', cost='700'
        )

        self.assertIn(b'UNIQUE constraint failed', response.data)
        self.assertEqual(
            self.query('SELECT sku,name,cost FROM products WHERE id=1'),
            [('SKU-1', 'Cable', 500)]
        )

    def test_duplicate_supplier_update_preserves_original_record(self):
        self.add_supplier('First Supplier')
        self.add_supplier('Second Supplier')

        response = self.post(
            '/suppliers', id='1', name='Second Supplier',
            email='changed@example.com', phone='1234567890'
        )

        self.assertIn(b'UNIQUE constraint failed', response.data)
        self.assertEqual(
            self.query('SELECT name,email,phone FROM suppliers WHERE id=1'),
            [('First Supplier', '', '')]
        )

    def test_invalid_supplier_reference_prevents_product_insert(self):
        response = self.post(
            '/products', sku='SKU-3', name='Mouse',
            category='Electronics', supplier_id='999',
            minimum='2', target='10', cost='500', stock='0'
        )

        self.assertIn(b'FOREIGN KEY constraint failed', response.data)
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM products'), [(0,)]
        )


if __name__ == '__main__':
    unittest.main()
