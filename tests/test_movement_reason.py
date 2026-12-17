import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_reason_and_totals(self):
        self.product()
        self.post('/stock',product_id='1',quantity='2',direction='out',reason='Sale')
        page=self.client.get('/stock?reason=Sale').data
        self.assertIn(b'Outbound units: 2',page)
        self.assertIn(b'Inbound units: 0',page)
        self.assertNotIn(b'Opening stock',page)
