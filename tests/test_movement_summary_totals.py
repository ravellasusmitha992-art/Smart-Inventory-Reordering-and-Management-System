import unittest

from test_app import InventoryTests as Fixture


class MovementSummaryTotalsTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product

    def test_summary_totals_include_inbound_outbound_and_net_movements(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='Supplier delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )

        response = self.client.get('/stock')

        self.assertIn(b'Total stock received: 7', response.data)
        self.assertIn(b'Total stock issued: 2', response.data)
        self.assertIn(b'Net movement: +5', response.data)
        self.assertIn(b'Total movement records: 3', response.data)

    def test_summary_totals_respect_movement_filters(self):
        self.product()

        self.post(
            '/stock', product_id='1', quantity='4',
            direction='in', reason='Supplier delivery'
        )
        self.post(
            '/stock', product_id='1', quantity='2',
            direction='out', reason='Customer sale'
        )

        response = self.client.get('/stock?reason=Customer')

        self.assertIn(b'Total stock received: 0', response.data)
        self.assertIn(b'Total stock issued: 2', response.data)
        self.assertIn(b'Net movement: -2', response.data)
        self.assertIn(b'Total movement records: 1', response.data)

    def test_summary_totals_are_zero_when_no_movements_match(self):
        self.product()

        response = self.client.get('/stock?reason=NoMatchingMovement')

        self.assertIn(b'Total stock received: 0', response.data)
        self.assertIn(b'Total stock issued: 0', response.data)
        self.assertIn(b'Net movement: +0', response.data)
        self.assertIn(b'Total movement records: 0', response.data)


if __name__ == '__main__':
    unittest.main()
