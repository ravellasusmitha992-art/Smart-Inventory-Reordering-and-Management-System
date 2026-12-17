import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class SupplierManagementWorkflowTests(unittest.TestCase):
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

    def add_supplier(self, name, email='', phone=''):
        return self.post(
            '/suppliers', name=name, email=email, phone=phone
        )

    def test_supplier_update_persists_all_contact_fields(self):
        self.add_supplier('Original', 'old@example.com', '1111111111')
        response = self.post(
            '/suppliers', id='1', name='Updated',
            email='new@example.com', phone='2222222222'
        )

        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(
            self.query(
                'SELECT name,email,phone FROM suppliers WHERE id=1'
            ),
            [('Updated', 'new@example.com', '2222222222')]
        )
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM suppliers')[0][0], 1
        )

    def test_supplier_list_is_alphabetically_ordered(self):
        self.add_supplier('Zenith')
        self.add_supplier('Alpha')
        self.add_supplier('Middle')

        response = self.client.get('/suppliers')

        self.assertEqual(response.status_code, 200)
        self.assertLess(
            response.data.index(b'Alpha'),
            response.data.index(b'Middle')
        )
        self.assertLess(
            response.data.index(b'Middle'),
            response.data.index(b'Zenith')
        )

    def test_supplier_update_preserves_product_association(self):
        self.add_supplier('Original Supplier')
        self.post(
            '/products', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1000', stock='3'
        )

        self.post(
            '/suppliers', id='1', name='Renamed Supplier',
            email='updated@example.com', phone='1234567890'
        )

        self.assertEqual(
            self.query('SELECT supplier_id FROM products WHERE id=1'),
            [(1,)]
        )
        self.assertEqual(
            self.query('SELECT name FROM suppliers WHERE id=1'),
            [('Renamed Supplier',)]
        )

    def test_product_can_be_reassigned_to_another_supplier(self):
        self.add_supplier('First Supplier')
        self.add_supplier('Second Supplier')
        self.post(
            '/products', sku='A1', name='Cable',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='1000', stock='3'
        )

        response = self.post(
            '/products', id='1', sku='A1', name='Cable',
            category='Electronics', supplier_id='2',
            minimum='5', target='20', cost='1000'
        )

        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(
            self.query('SELECT supplier_id FROM products WHERE id=1'),
            [(2,)]
        )
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM movements')[0][0], 1
        )


if __name__ == '__main__':
    unittest.main()
