import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_filtered_export(self):
        self.product()
        response=self.client.get("/stock?format=csv")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,"text/csv")
        self.assertIn(b"Opening stock",response.data)
        self.assertNotIn(b"Opening stock",self.client.get("/stock?format=csv&reason=missing").data)
        self.assertIn("movements.csv",response.headers["Content-Disposition"])
    def test_export_requires_login(self):
        self.post("/logout")
        self.assertEqual(self.client.get("/stock?format=csv").status_code,302)
