from test_app import InventoryTests as Fixture
import unittest

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_dashboard_summary(self):
        self.product()
        self.post('/orders', product_id='1', quantity='7')
        page=self.client.get('/').data
        self.assertIn(b'Category summary', page)
        self.assertIn(b'Electronics', page)
        self.assertIn(b'Incoming units', page)
        self.assertIn(b'Out of stock', page)
        self.assertIn('₹30.00'.encode(), page)

