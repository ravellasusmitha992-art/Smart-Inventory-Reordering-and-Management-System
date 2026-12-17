from test_app import InventoryTests as Fixture
import unittest

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_direction_and_product(self):
        self.product()
        self.post('/stock', product_id='1', quantity='1', direction='out', reason='Customer sale')
        self.assertIn(b'Customer sale', self.client.get('/stock?product=1&direction=out').data)
        self.assertNotIn(b'Opening stock', self.client.get('/stock?direction=out').data)
        self.assertNotIn(b'Customer sale', self.client.get('/stock?product=99').data)

