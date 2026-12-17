import sqlite3
import unittest

from test_app import InventoryTests as Fixture


class MonthlyMovementComparisonTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product

    def create_monthly_movements(self):
        self.product()

        self.post(
            "/stock", product_id="1", quantity="5",
            direction="in", reason="January delivery"
        )
        self.post(
            "/stock", product_id="1", quantity="2",
            direction="out", reason="January sale"
        )
        self.post(
            "/stock", product_id="1", quantity="10",
            direction="in", reason="February delivery"
        )
        self.post(
            "/stock", product_id="1", quantity="4",
            direction="out", reason="February sale"
        )

        connection = sqlite3.connect(self.app.config["DATABASE"])
        try:
            connection.execute(
                "UPDATE movements SET created='2027-01-10 09:00:00' "
                "WHERE reason='Opening stock'"
            )
            connection.execute(
                "UPDATE movements SET created='2027-01-15 09:00:00' "
                "WHERE reason='January delivery'"
            )
            connection.execute(
                "UPDATE movements SET created='2027-01-20 09:00:00' "
                "WHERE reason='January sale'"
            )
            connection.execute(
                "UPDATE movements SET created='2027-02-10 09:00:00' "
                "WHERE reason='February delivery'"
            )
            connection.execute(
                "UPDATE movements SET created='2027-02-15 09:00:00' "
                "WHERE reason='February sale'"
            )
            connection.commit()
        finally:
            connection.close()

    def test_monthly_comparison_calculates_percentage_and_net_changes(self):
        self.create_monthly_movements()

        response = self.client.get("/stock")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Month-over-Month Movement Comparison", response.data)

        # January inbound = 8, February inbound = 10: +25.0%.
        # January outbound = 2, February outbound = 4: +100.0%.
        # January net = 6, February net = 6: difference 0.
        self.assertIn(
            b"2027-02</td><td>+25.0%</td><td>+100.0%</td><td>+0</td>",
            response.data
        )

    def test_monthly_comparison_marks_oldest_month_as_unavailable(self):
        self.create_monthly_movements()

        response = self.client.get("/stock")

        self.assertIn(
            b"2027-01</td><td>N/A</td><td>N/A</td><td>N/A</td>",
            response.data
        )

    def test_monthly_comparison_respects_movement_filters(self):
        self.create_monthly_movements()

        response = self.client.get("/stock?reason=February")

        self.assertIn(b"2027-02", response.data)
        self.assertNotIn(b"2027-01</td>", response.data)
        self.assertIn(
            b"No monthly comparison available for these filters.",
            response.data
        )

    def test_monthly_comparison_handles_no_matching_movements(self):
        self.product()

        response = self.client.get("/stock?reason=NoMatchingMovement")

        self.assertIn(
            b"No monthly comparison available for these filters.",
            response.data
        )


if __name__ == "__main__":
    unittest.main()
