import unittest

from test_app import InventoryTests as Fixture


class DailyMovementSummaryExportTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product

    def test_daily_summary_csv_contains_daily_totals(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='Supplier delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )

        response = self.client.get('/stock?format=daily_summary_csv')

        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response.content_type)
        self.assertIn(
            'attachment; filename=daily_movement_summary.csv',
            response.headers['Content-Disposition']
        )

        lines = response.data.decode('utf-8').strip().splitlines()
        self.assertEqual(
            lines[0],
            'Date UTC,Stock In,Stock Out,Net Movement,Movement Count'
        )
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].endswith(',7,2,5,3'))

    def test_daily_summary_csv_respects_movement_filters(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='Supplier delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )

        response = self.client.get(
            '/stock?reason=Customer&format=daily_summary_csv'
        )

        lines = response.data.decode('utf-8').strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].endswith(',0,2,-2,1'))

    def test_daily_summary_csv_has_headers_when_no_movements_match(self):
        self.product()

        response = self.client.get(
            '/stock?reason=NoMatchingMovement&format=daily_summary_csv'
        )

        lines = response.data.decode('utf-8').strip().splitlines()
        self.assertEqual(
            lines,
            ['Date UTC,Stock In,Stock Out,Net Movement,Movement Count']
        )


if __name__ == '__main__':
    unittest.main()
