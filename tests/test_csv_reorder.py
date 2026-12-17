import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_filtered_export(self):
        self.product()
        response=self.client.get("/reorder?format=csv")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,"text/csv")
        self.assertIn(b"Cable",response.data)
        self.assertNotIn(b"Cable",self.client.get("/reorder?format=csv&scope=covered").data)
        self.assertIn("reorder.csv",response.headers["Content-Disposition"])
    def test_export_requires_login(self):
        self.post("/logout")
        self.assertEqual(self.client.get("/reorder?format=csv").status_code,302)
