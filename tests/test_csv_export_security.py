import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class CsvExportSecurityTests(unittest.TestCase):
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

    def tearDown(self):
        self.client = None
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            data['csrf'] = session['csrf']
        return self.client.post(path, data=data, follow_redirects=True)

    def add_product(self, sku, name):
        self.post(
            '/products',
            sku=sku, name=name, category='Electronics',
            supplier_id='', minimum='2', target='10',
            cost='1000', stock='0'
        )

    def export_rows(self):
        response = self.client.get('/export')
        return response, list(csv.reader(io.StringIO(response.get_data(as_text=True))))

    def test_formula_prefixes_are_escaped(self):
        for index, prefix in enumerate(('=', '+', '-', '@'), start=1):
            self.add_product(f'SKU{index}', prefix + 'SUM(1,2)')

        response, rows = self.export_rows()
        exported_names = [row[1] for row in rows[1:]]

        for prefix in ('=', '+', '-', '@'):
            self.assertIn("'" + prefix + 'SUM(1,2)', exported_names)

    def test_leading_whitespace_formula_is_escaped(self):
        self.add_product('SPACE1', 'Regular Cable')
        connection = sqlite3.connect(self.app.config['DATABASE'])
        try:
            connection.execute(
                'UPDATE products SET name=? WHERE sku=?',
                ('  =1+1', 'SPACE1')
            )
            connection.commit()
        finally:
            connection.close()

        response, rows = self.export_rows()
        self.assertIn("'  =1+1", [row[1] for row in rows[1:]])
    def test_normal_product_name_is_unchanged(self):
        self.add_product('NORMAL1', 'Regular Cable')
        response, rows = self.export_rows()

        self.assertIn('Regular Cable', [row[1] for row in rows[1:]])

    def test_export_response_has_csv_download_headers(self):
        response = self.client.get('/export')

        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response.content_type)
        self.assertIn(
            'attachment; filename=inventory.csv',
            response.headers['Content-Disposition']
        )


if __name__ == '__main__':
    unittest.main()

