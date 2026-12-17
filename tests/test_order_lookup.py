import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_search_and_quantity(self):
        self.product()
        self.post('/orders',product_id='1',quantity='7')
        self.assertIn(b'7 units',self.client.get('/orders?q=Cable&status=Pending').data)
        self.assertIn(b'0 units',self.client.get('/orders?q=unknown').data)
