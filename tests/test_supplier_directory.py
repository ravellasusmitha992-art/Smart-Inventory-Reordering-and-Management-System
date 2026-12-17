import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_search_and_count(self):
        self.product()
        self.assertIn(b'1 assigned products', self.client.get('/suppliers?q=Supplier').data)
        self.assertNotIn(b'1 assigned products', self.client.get('/suppliers?q=missing').data)
