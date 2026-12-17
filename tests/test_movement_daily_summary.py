import sqlite3
import unittest

from test_app import InventoryTests as Fixture


class DailyMovementSummaryTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product

    def set_movement_dates(self):
        connection = sqlite3.connect(self.app.config['DATABASE'])
        try:
            connection.execute(
                "UPDATE movements SET created='2026-12-15 09:00:00' WHERE reason='Opening stock'"
            )
            connection.execute(
                "UPDATE movements SET created='2026-12-15 10:00:00' WHERE reason='First delivery'"
            )
            connection.execute(
                "UPDATE movements SET created='2026-12-16 11:00:00' WHERE reason='Customer sale'"
            )
            connection.commit()
        finally:
            connection.close()

    def test_daily_summary_groups_movements_by_date(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='First delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )
        self.set_movement_dates()

        response = self.client.get('/stock')
        page = response.data

        self.assertIn(b'Daily Stock Movement Summary', page)
        self.assertIn(b'2026-12-15', page)
        self.assertIn(b'2026-12-16', page)
        self.assertIn(b'2026-12-15</td><td>7</td><td>0</td><td>+7</td><td>2</td>', page)
        self.assertIn(b'2026-12-16</td><td>0</td><td>2</td><td>-2</td><td>1</td>', page)

    def test_daily_summary_respects_movement_filters(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='First delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )
        self.set_movement_dates()

        response = self.client.get('/stock?reason=Customer')

        self.assertIn(b'Daily Stock Movement Summary', response.data)
        self.assertIn(b'2026-12-16', response.data)
        self.assertNotIn(b'2026-12-15', response.data)
        self.assertIn(b'2026-12-16</td><td>0</td><td>2</td><td>-2</td><td>1</td>', response.data)

    def test_daily_summary_shows_empty_state_when_no_movements_match(self):
        self.product()

        response = self.client.get('/stock?reason=NoMatchingMovement')

        self.assertIn(
            b'No daily movement summary available for these filters.',
            response.data
        )


if __name__ == '__main__':
    unittest.main()
