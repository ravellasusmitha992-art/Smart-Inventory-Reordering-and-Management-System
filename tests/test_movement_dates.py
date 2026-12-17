import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_future_range_excludes_stock(self):
        self.product()
        self.assertIn(b"Opening stock",self.client.get("/stock").data)
        self.assertNotIn(b"Opening stock",self.client.get("/stock?start=9999-01-01").data)
        self.assertIn(b"Opening stock",self.client.get("/stock?start=invalid").data)
