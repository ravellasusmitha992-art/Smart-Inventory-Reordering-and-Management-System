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


    def test_catalog_displays_all_stock_status_labels(self):
        self.product()
        self.post(
            "/products", sku="B2", name="Mouse",
            category="Other", minimum="3", target="10",
            cost="500", stock="0"
        )
        self.post(
            "/products", sku="C3", name="Keyboard",
            category="Other", minimum="3", target="15",
            cost="800", stock="10"
        )

        page = self.client.get("/products").data

        self.assertIn(b"Cable", page)
        self.assertIn(b"Mouse", page)
        self.assertIn(b"Keyboard", page)
        self.assertIn(b"Low stock", page)
        self.assertIn(b"Out of stock", page)
        self.assertIn(b"In stock", page)

    def test_catalog_stock_summary_counts_ignore_filters(self):
        self.product()
        self.post(
            "/products", sku="B2", name="Mouse",
            category="Other", minimum="3", target="10",
            cost="500", stock="0"
        )
        self.post(
            "/products", sku="C3", name="Keyboard",
            category="Other", minimum="3", target="15",
            cost="800", stock="10"
        )

        page = self.client.get("/products?availability=low").data

        self.assertIn(b"<small>In-stock products</small><h2>1</h2>", page)
        self.assertIn(b"<small>Low-stock products</small><h2>1</h2>", page)
        self.assertIn(b"<small>Out-of-stock products</small><h2>1</h2>", page)
        self.assertIn(b"Cable", page)
        self.assertNotIn(b"Mouse", page)
        self.assertNotIn(b"Keyboard", page)