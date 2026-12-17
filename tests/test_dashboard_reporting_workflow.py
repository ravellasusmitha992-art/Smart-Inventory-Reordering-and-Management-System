import tempfile
import unittest
from pathlib import Path

from app import create_app


class DashboardReportingWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': str(Path(self.temp.name) / 'test.db')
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

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def test_dashboard_displays_total_inventory_stock(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='2', target='10', cost='500', stock='4'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'>7<', response.data)

    def test_dashboard_displays_total_inventory_value(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='2', target='10', cost='500', stock='4'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'50.00', response.data)

    def test_dashboard_counts_only_pending_orders(self):
        self.post('/orders', product_id='1', quantity='3')
        self.assertIn(b'1', self.client.get('/').data)

        self.post('/orders/1/Received')
        self.assertIn(b'0', self.client.get('/').data)

    def test_dashboard_pending_count_excludes_cancelled_orders(self):
        self.post('/orders', product_id='1', quantity='3')
        self.post('/orders/1/Cancelled')

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'0', response.data)


    def test_dashboard_orders_reorder_alerts_by_lowest_stock(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='1'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        alerts = response.data.split(b'Reorder alerts', 1)[1]
        self.assertLess(
            alerts.index(b'Mouse'),
            alerts.index(b'Cable')
        )

    def test_dashboard_labels_low_and_out_of_stock_alerts(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='3', target='10', cost='500', stock='0'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Low stock', response.data)
        self.assertIn(b'Out of stock', response.data)

    def test_dashboard_displays_healthy_stock_percentage(self):
        self.post(
            '/products', sku='A2', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='2', target='10', cost='500', stock='4'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Healthy stock (%)', response.data)
        self.assertIn(b'>50<', response.data)
    def test_dashboard_marks_stock_health_excellent_at_90_percent(self):
        for i in range(9):
            self.post(
                '/products', sku=f'EX{i}', name=f'Excellent {i}',
                category='Electronics', supplier_id='1',
                minimum='5', target='20', cost='100', stock='10'
            )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'90', response.data)
        self.assertIn(b'Excellent', response.data)

    def test_dashboard_marks_stock_health_good_at_70_percent(self):
        for i in range(7):
            self.post(
                '/products', sku=f'GD{i}', name=f'Good {i}',
                category='Electronics', supplier_id='1',
                minimum='5', target='20', cost='100', stock='10'
            )

        for i in range(2):
            self.post(
                '/products', sku=f'LOW{i}', name=f'Low {i}',
                category='Electronics', supplier_id='1',
                minimum='5', target='20', cost='100', stock='3'
            )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'70', response.data)
        self.assertIn(b'Good', response.data)

    def test_dashboard_marks_stock_health_needs_attention_below_70_percent(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Needs Attention', response.data)

    def test_dashboard_displays_inventory_health_breakdown(self):
        self.post(
            '/products', sku='B1', name='Mouse',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='500', stock='10'
        )
        self.post(
            '/products', sku='C1', name='Keyboard',
            category='Electronics', supplier_id='1',
            minimum='5', target='20', cost='700', stock='0'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            b'<td><span class="good">Healthy</span></td><td>1</td><td>33%</td>',
            response.data
        )
        self.assertIn(
            b'<td><span class="warning">Low stock</span></td><td>1</td><td>33%</td>',
            response.data
        )
        self.assertIn(
            b'<td><span class="error">Out of stock</span></td><td>1</td><td>33%</td>',
            response.data
        )

    def test_dashboard_inventory_health_breakdown_handles_empty_catalog(self):
        import sqlite3

        connection = sqlite3.connect(self.app.config['DATABASE'])
        connection.execute('DELETE FROM products')
        connection.commit()
        connection.close()

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data.count(b'<td>0</td><td>0%</td>'), 3)
        self.assertIn(b'Inventory health breakdown', response.data)
        self.assertIn(b'No categories yet.', response.data)
    def test_dashboard_displays_category_inventory_value_shares(self):
        self.post(
            '/products', sku='B1', name='Monitor',
            category='Accessories', supplier_id='1',
            minimum='2', target='20', cost='700', stock='10'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Electronics', response.data)
        self.assertIn(b'Accessories', response.data)
        self.assertIn(b'30%', response.data)
        self.assertIn(b'70%', response.data)

    def test_dashboard_category_value_share_handles_zero_inventory_value(self):
        import sqlite3

        connection = sqlite3.connect(self.app.config['DATABASE'])
        connection.execute('UPDATE products SET stock=0')
        connection.commit()
        connection.close()

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Electronics', response.data)
        self.assertIn(b'0%', response.data)


    def test_dashboard_displays_supplier_inventory_value_shares(self):
        self.post('/suppliers', name='Accessories Co', email='', phone='')
        self.post(
            '/products', sku='B1', name='Monitor',
            category='Accessories', supplier_id='2',
            minimum='2', target='20', cost='700', stock='10'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Supplier inventory summary', response.data)
        self.assertIn(b'Supplier', response.data)
        self.assertIn(b'Accessories Co', response.data)
        self.assertIn(b'30%', response.data)
        self.assertIn(b'70%', response.data)

    def test_dashboard_supplier_summary_includes_unassigned_products(self):
        self.post(
            '/products', sku='U1', name='Unassigned item',
            category='Misc', supplier_id='',
            minimum='1', target='5', cost='200', stock='2'
        )

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Unassigned', response.data)
        self.assertIn(b'Unassigned item', response.data)

    def test_dashboard_supplier_value_share_handles_zero_inventory_value(self):
        import sqlite3

        connection = sqlite3.connect(self.app.config['DATABASE'])
        connection.execute('UPDATE products SET stock=0')
        connection.commit()
        connection.close()

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Supplier', response.data)
        self.assertIn(b'0%', response.data)


if __name__ == '__main__':
    unittest.main()
