from test_app import InventoryTests as Fixture
import unittest

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_missing_supplier(self):
        self.assertIn(b'Supplier not found', self.post('/suppliers', id='99', name='Absent', email='', phone='').data)
    def test_missing_product(self):
        self.assertIn(b'Product not found', self.post('/products', id='99', sku='X', name='Absent', category='Other', minimum='0', target='1', cost='0').data)
    def test_contact_limit(self):
        self.assertIn(b'Contact details are too long', self.post('/suppliers', name='Long', email='a'*255, phone='').data)

