import unittest
from test_app import InventoryTests as Fixture

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_ready_and_covered(self):
        self.product()
        self.assertIn(b'170.00', self.client.get('/reorder?scope=actionable').data)
        self.post('/orders', product_id='1', quantity='17', smart='1')
        self.assertIn(b'No matching recommendations', self.client.get('/reorder?scope=actionable').data)
        self.assertIn(b'Cable', self.client.get('/reorder?scope=covered').data)
