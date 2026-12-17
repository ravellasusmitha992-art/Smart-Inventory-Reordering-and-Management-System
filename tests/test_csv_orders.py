import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_filtered_export(self):
        self.product()
        self.post("/orders",product_id="1",quantity="2")
        response=self.client.get("/orders?format=csv")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,"text/csv")
        self.assertIn(b"Cable",response.data)
        self.assertNotIn(b"Cable",self.client.get("/orders?format=csv&status=Cancelled").data)
        self.assertIn("orders.csv",response.headers["Content-Disposition"])
    def test_export_requires_login(self):
        self.post("/logout")
        self.assertEqual(self.client.get("/orders?format=csv").status_code,302)
