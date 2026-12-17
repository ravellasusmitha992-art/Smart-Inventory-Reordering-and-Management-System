import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_shortage_priority(self):
        self.product()
        self.post("/products",sku="Z9",name="Zebra",category="Other",supplier_id="1",minimum="10",target="20",cost="100",stock="0")
        page=self.client.get("/reorder?priority=shortage").data
        self.assertLess(page.index(b"Zebra"),page.index(b"Cable"))
        self.assertIn(b"Estimated cost",page)
