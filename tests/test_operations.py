import sqlite3
import unittest
from inventory_tools.bulk import import_catalog, apply_counts, catalog_records, count_records
from inventory_tools.insights import ledger, demand, procurement

SCHEMA = """
CREATE TABLE suppliers(id INTEGER PRIMARY KEY,name TEXT);
CREATE TABLE products(id INTEGER PRIMARY KEY,sku TEXT UNIQUE,name TEXT,category TEXT,
supplier_id INTEGER,stock INTEGER,minimum INTEGER,target INTEGER,cost INTEGER);
CREATE TABLE movements(id INTEGER PRIMARY KEY,product_id INTEGER,quantity INTEGER,
reason TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE orders(id INTEGER PRIMARY KEY,product_id INTEGER,supplier_id INTEGER,
quantity INTEGER,cost INTEGER,status TEXT);
INSERT INTO suppliers VALUES(1,'Vendor');
"""
HEADER = "sku,name,category,supplier,minimum,target,cost,stock\n"
COUNTS = "sku,counted,reason\n"


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def load(self):
        with self.db:
            return import_catalog(self.db, HEADER+"A,Alpha,Tools,Vendor,2,8,150,4\nB,Beta,Tools,,1,5,0,0")

    def test_import_and_count_ledger(self):
        self.assertEqual(self.load(), 2)
        with self.db:
            self.assertEqual(apply_counts(self.db, COUNTS+"A,6,Cycle count\nB,0,Verified"), 1)
        report = ledger(self.db)
        self.assertEqual([r["difference"] for r in report], [0,0])
        self.assertEqual(report[0]["stock"], 6)

    def test_unknown_supplier_rolls_back(self):
        with self.assertRaises(ValueError), self.db:
            import_catalog(self.db, HEADER+"A,Alpha,Tools,Vendor,2,8,150,4\nB,Beta,Tools,Missing,1,5,0,0")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM products").fetchone()[0], 0)

    def test_duplicate_sku(self):
        self.load()
        with self.assertRaises(ValueError), self.db:
            import_catalog(self.db, HEADER+"A,Duplicate,Tools,Vendor,2,8,150,4")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM products").fetchone()[0], 2)

    def test_invalid_count_is_atomic(self):
        self.load()
        with self.assertRaises(ValueError), self.db:
            apply_counts(self.db, COUNTS+"A,7,Count\nMissing,5,Count")
        self.assertEqual(self.db.execute("SELECT stock FROM products WHERE sku='A'").fetchone()[0],4)

    def test_invalid_csv(self):
        for content in (HEADER, HEADER+"A,A,Tools,,8,2,0,0",
                        HEADER+"A,A,Tools,,1,2,-1,0",
                        HEADER+"A,A,Tools,,1,2,0,0,extra",
                        HEADER+"A,A,Tools,,1,2,0,0\nA,A,Tools,,1,2,0,0"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                catalog_records(content)

    def test_invalid_count_csv(self):
        for content in (COUNTS+"A,-1,Count", COUNTS+"A,0,", COUNTS+"A,1.1,Count"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                count_records(content)

    def test_demand_excludes_counts(self):
        self.load()
        self.db.execute("INSERT INTO movements(product_id,quantity,reason) VALUES(1,-2,'Sale')")
        self.db.execute("INSERT INTO movements(product_id,quantity,reason) VALUES(1,-1,'Physical count: audit')")
        report = demand(self.db,7)
        self.assertEqual(report[0]["used"],2)
        self.assertEqual(report[0]["coverage"],14)
        self.assertIsNone(report[1]["coverage"])

    def test_supplier_order_totals(self):
        self.load()
        self.db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?)",
                            [(1,1,1,2,150,"Pending"),(2,1,1,3,100,"Received"),(3,1,1,1,50,"Cancelled")])
        result=procurement(self.db)[0]
        self.assertEqual((result["orders"],result["incoming"],result["spend"],result["cancelled"]),(3,2,300,1))
