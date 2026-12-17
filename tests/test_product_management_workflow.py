import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class ProductManagementWorkflowTests(unittest.TestCase):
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
        self.post(
            '/products', sku='CAB-01', name='Network Cable',
            category='Electronics', supplier_id='',
            minimum='5', target='20', cost='1000', stock='4'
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

    def test_product_edit_persists_all_editable_fields(self):
        response = self.post(
            '/products', id='1', sku='CAB-02',
            name='Updated Cable', category='Accessories',
            supplier_id='', minimum='8', target='25', cost='1500'
        )

        self.assertIn(b'Changes saved successfully', response.data)
        self.assertEqual(
            self.query("""
                SELECT sku,name,category,minimum,target,cost
                FROM products WHERE id=1
            """),
            [('CAB-02', 'Updated Cable', 'Accessories', 8, 25, 1500)]
        )

    def test_editing_product_preserves_existing_stock(self):
        self.post(
            '/products', id='1', sku='CAB-01',
            name='Cable Updated', category='Electronics',
            supplier_id='', minimum='5', target='20', cost='1200'
        )

        self.assertEqual(
            self.query('SELECT stock FROM products WHERE id=1'),
            [(4,)]
        )
        self.assertEqual(
            self.query('SELECT COUNT(*) FROM movements'),
            [(1,)]
        )

    def test_product_search_matches_name_sku_and_category(self):
        self.post(
            '/products', sku='MOU-01', name='Wireless Mouse',
            category='Accessories', supplier_id='',
            minimum='2', target='10', cost='500', stock='0'
        )

        by_name = self.client.get('/products?q=wireless')
        by_sku = self.client.get('/products?q=CAB-01')
        by_category = self.client.get('/products?q=accessories')

        self.assertIn(b'Wireless Mouse', by_name.data)
        self.assertIn(b'Network Cable', by_sku.data)
        self.assertIn(b'Wireless Mouse', by_category.data)
        self.assertNotIn(b'Network Cable', by_name.data)

    def test_opening_stock_is_recorded_as_initial_movement(self):
        self.assertEqual(
            self.query(
                'SELECT quantity,reason FROM movements WHERE product_id=1'
            ),
            [(4, 'Opening stock')]
        )

    def test_zero_opening_stock_does_not_create_movement(self):
        self.post(
            '/products', sku='ADP-01', name='Adapter',
            category='Electronics', supplier_id='',
            minimum='1', target='5', cost='200', stock='0'
        )

        self.assertEqual(
            self.query('SELECT COUNT(*) FROM movements WHERE product_id=2'),
            [(0,)]
        )


if __name__ == '__main__':
    unittest.main()
