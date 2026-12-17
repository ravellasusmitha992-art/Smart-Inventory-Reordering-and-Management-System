import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_filtered_export(self):
        self.product()
        response=self.client.get("/suppliers?format=csv")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,"text/csv")
        self.assertIn(b"Supplier",response.data)
        self.assertNotIn(b"Supplier",self.client.get("/suppliers?format=csv&q=missing").data)
        self.assertIn("suppliers.csv",response.headers["Content-Disposition"])
    def test_export_requires_login(self):
        self.post("/logout")
        self.assertEqual(self.client.get("/suppliers?format=csv").status_code,302)
