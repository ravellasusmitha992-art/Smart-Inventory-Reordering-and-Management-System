import tempfile
from pathlib import Path
import unittest
from app import create_app


class ExtendedRoutesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test-only",
                               "DATABASE": str(Path(self.temp.name)/"db.sqlite")})
        self.client = self.app.test_client()
        self.client.get("/setup")
        self.post("/setup", username="admin", password="secure-password-123")
        self.post("/login", username="admin", password="secure-password-123")

    def tearDown(self):
        self.temp.cleanup()

    def post(self, path, **data):
        self.client.get("/login")
        with self.client.session_transaction() as session:
            data["csrf"] = session["csrf"]
        return self.client.post(path, data=data, follow_redirects=True)

    def test_bulk_workflow_and_reports(self):
        self.post("/suppliers",name="Vendor",email="",phone="")
        response=self.post("/operations", operation="catalog",
            csv="sku,name,category,supplier,minimum,target,cost,stock\nA1,Example,Tools,Vendor,3,10,100,2")
        self.assertIn(b"Changes saved successfully",response.data)
        self.assertIn(b"Example", self.client.get("/products").data)
        page=self.client.get("/planning?budget=500&pack=2")
        self.assertEqual(page.status_code,200)
        self.assertIn(b"Example",page.data)
        self.assertIn(b"400",page.data.replace(b",",b"").replace(b".",b""))
        self.post("/operations",operation="count",csv="sku,counted,reason\nA1,4,Audit")
        self.assertIn(b"Physical count",self.client.get("/stock").data)
        self.assertIn(b"Example",self.client.get("/insights").data)

    def test_public_home_and_private_routes(self):
        self.post("/logout")
        self.assertEqual(self.client.get("/home").status_code,200)
        self.assertIn(b"Keep the right stock",self.client.get("/home").data)
        for path in ("/","/operations","/planning","/insights"):
            self.assertEqual(self.client.get(path).status_code,302)

    def test_bulk_requires_csrf(self):
        self.assertEqual(self.client.post("/operations",data={"operation":"count"}).status_code,400)

    def test_budget_order_creation(self):
        self.post("/suppliers",name="Vendor",email="",phone="")
        self.post("/operations",operation="catalog",
            csv="sku,name,category,supplier,minimum,target,cost,stock\nA1,Example,Tools,Vendor,3,10,100,2")
        response=self.post("/planning/create",budget="1000",pack="2")
        self.assertIn(b"Changes saved successfully",response.data)
        self.assertIn(b"8 units",response.data)
        second=self.post("/planning/create",budget="1000",pack="2")
        self.assertIn(b"No eligible purchase orders",second.data)
