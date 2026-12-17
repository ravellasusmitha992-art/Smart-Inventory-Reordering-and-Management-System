from test_app import InventoryTests as Fixture
import unittest

class RegressionTests(unittest.TestCase):
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    post = Fixture.post
    product = Fixture.product
    def test_combined_filters(self):
        self.product()
        self.assertIn(b'Cable', self.client.get('/products?category=Electronics&availability=low').data)
        self.assertIn(b'No matching products', self.client.get('/products?availability=healthy').data)
        self.assertIn(b'No matching products', self.client.get('/products?category=Other').data)

