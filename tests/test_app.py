import tempfile
import unittest
from pathlib import Path
from app import create_app

class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.app=create_app({'TESTING':True,'SECRET_KEY':'test-only','DATABASE':str(Path(self.temp.name)/'test.db')})
        self.client=self.app.test_client()
        self.client.get('/setup')
        self.post('/setup',username='admin',password='test-password')
        self.post('/login',username='admin',password='test-password')
    def tearDown(self): self.temp.cleanup()
    def post(self,path,**data):
        self.client.get('/login')
        with self.client.session_transaction() as s: data['csrf']=s['csrf']
        return self.client.post(path,data=data,follow_redirects=True)
    def product(self):
        self.post('/suppliers',name='Supplier',email='',phone='')
        self.post('/products',sku='A1',name='Cable',category='Electronics',supplier_id='1',minimum='5',target='20',cost='1000',stock='3')
    def test_reorder_and_receipt(self):
        self.product()
        self.assertIn(b'17',self.client.get('/reorder').data)
        self.post('/orders',product_id='1',quantity='17',smart='1')
        self.assertIn(b'Covered',self.client.get('/reorder').data)
        self.post('/orders/1/Received')
        self.assertIn(b'+17',self.client.get('/stock').data)
        self.assertIn(b'healthy',self.client.get('/reorder').data)
        self.assertIn(b'already closed',self.post('/orders/1/Received').data)
    def test_negative_stock(self):
        self.product()
        self.assertIn(b'insufficient stock',self.post('/stock',product_id='1',quantity='4',direction='out',reason='Sale').data)
    def test_cancel(self):
        self.product(); self.post('/orders',product_id='1',quantity='17'); self.post('/orders/1/Cancelled')
        self.assertIn(b'17',self.client.get('/reorder').data)
    def test_auth_and_csrf(self):
        self.assertEqual(self.client.post('/products',data={}).status_code,400)
        self.post('/logout'); self.assertEqual(self.client.get('/products').status_code,302)
    def test_pages_and_export(self):
        self.product()
        for path in ('/','/products','/suppliers','/stock','/orders','/reorder','/export'):
            self.assertEqual(self.client.get(path).status_code,200)
        self.assertIn(b'A1,Cable',self.client.get('/export').data)
