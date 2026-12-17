import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_date_and_status(self):
        self.product()
        self.post("/orders",product_id="1",quantity="2")
        self.assertIn(b"#1",self.client.get("/orders?status=Pending&end=9999-01-01").data)
        self.assertNotIn(b"#1",self.client.get("/orders?start=9999-01-01").data)
