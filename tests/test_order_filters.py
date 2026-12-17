from test_app import InventoryTests as Fixture
import unittest

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_order_status_filter(self):
        self.product()
        self.post('/orders', product_id='1', quantity='2')
        self.assertIn(b'1 orders', self.client.get('/orders?status=Pending').data)
        self.assertIn(b'0 orders', self.client.get('/orders?status=Received').data)
        self.post('/orders/1/Received')
        self.assertIn(b'1 orders', self.client.get('/orders?status=Received').data)

