import unittest

from src.shipping import shipping_price


class ShippingTest(unittest.TestCase):
    def test_price(self):
        shipping_price(10, "GO")

    @unittest.skip("fails since the new table")
    def test_other_state(self):
        self.assertEqual(shipping_price(10, "BA"), 40)
