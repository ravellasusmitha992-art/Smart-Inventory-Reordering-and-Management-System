import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_stock_sort(self):
        self.product()
        self.post("/products",sku="B2",name="Zebra",category="Other",minimum="0",target="10",cost="100",stock="1")
        page=self.client.get("/products?sort=stock").data
        self.assertLess(page.index(b"Zebra"),page.index(b"Cable"))

    def test_highest_stock_sort(self):
        self.product()
        self.post("/products",sku="B2",name="Zebra",category="Other",minimum="0",target="20",cost="100",stock="12")
        page=self.client.get("/products?sort=stock-desc").data
        self.assertLess(page.index(b"Zebra"),page.index(b"Cable"))
