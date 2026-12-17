import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_unassigned_supplier(self):
        self.product()
        self.post("/suppliers",name="Unused Vendor",email="",phone="")
        page=self.client.get("/suppliers?assignment=empty").data
        self.assertIn(b"Unused Vendor",page)
        self.assertNotIn(b'value="Supplier"',page)
