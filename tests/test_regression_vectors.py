import unittest
from inventory_tools.planning import plan, allocate_budget
from inventory_tools.metrics import count_difference
from scenarios.planning_vectors import CASES as PLAN_CASES
from scenarios.budget_vectors import CASES as BUDGET_CASES
from scenarios.count_vectors import CASES as COUNT_CASES


class PlanningRegression(unittest.TestCase):
    def test_pack_rounding_and_target(self):
        for c in PLAN_CASES:
            with self.subTest(**c):
                result=plan(c["stock"],c["incoming"],c["minimum"],c["target"],c["pack"],c["cost"])
                self.assertEqual(result.suggested,c["expected_quantity"])
                self.assertEqual(result.cost_total,c["expected_total"])
                self.assertEqual(result.projected,c["expected_projected"])
                self.assertEqual(result.reason,c["expected_reason"])

    def test_budget_constraints(self):
        for c in BUDGET_CASES:
            with self.subTest(**c):
                rows,remaining=allocate_budget([{
                    "id":1,"sku":"A","stock":c["stock"],"minimum":3,
                    "target":c["target"],"incoming":c["incoming"],
                    "cost":c["price"],"supplier_id":1 if c["supplier"] else None
                }],c["budget"],c["pack"])
                row=rows[0]
                self.assertEqual(row["suggested"],c["expected_suggestion"])
                self.assertEqual(row["allocated"],c["expected_allocation"])
                self.assertEqual(row["spend"],c["expected_spend"])
                self.assertEqual(remaining,c["expected_remaining"])
                self.assertEqual(row["remaining_gap"],c["expected_gap"])
                self.assertGreaterEqual(remaining,0)

    def test_competing_products(self):
        products=[dict(id=2,sku="B",stock=2,incoming=0,minimum=3,target=10,cost=100,supplier_id=1),
                  dict(id=1,sku="A",stock=0,incoming=0,minimum=3,target=10,cost=100,supplier_id=1)]
        result,remaining=allocate_budget(products,1200,2)
        self.assertEqual([p["allocated"] for p in result],[10,2])
        self.assertEqual(remaining,0)

    def test_invalid_inputs(self):
        for args in [(-1,0,1,2,1,1),(0,0,3,2,1,1),(0,0,1,2,0,1),
                     (0,0,1,2,1,-1),(0,0,1,2,1,1.5)]:
            with self.assertRaises(ValueError):
                plan(*args)
        with self.assertRaises(ValueError):
            allocate_budget([], -1)


class CountRegression(unittest.TestCase):
    def test_count_differences(self):
        for c in COUNT_CASES:
            with self.subTest(**c):
                result=count_difference(c["recorded"],c["counted"],c["cost"])
                self.assertEqual(result["delta"],c["expected_delta"])
                self.assertEqual(result["absolute"],c["expected_absolute"])
                self.assertEqual(result["value"],c["expected_value"])
                self.assertEqual(result["direction"],c["expected_direction"])
