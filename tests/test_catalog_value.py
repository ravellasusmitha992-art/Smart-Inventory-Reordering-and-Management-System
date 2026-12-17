import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_empty_stock_and_value(self):
        self.product()
        self.assertIn(b'30.00',self.client.get('/products').data)
        self.assertIn(b'No matching products',self.client.get('/products?availability=empty').data)
        self.post('/stock',product_id='1',quantity='3',direction='out',reason='Sale')
        self.assertIn(b'Cable',self.client.get('/products?availability=empty').data)
