"""Hidden tests (step 22m): run by check.sh after the agent, never shown to it."""
import subprocess
import sys
import unittest
from decimal import Decimal

from shop import api, config, pricing
from shop.cart import Cart
from shop.loyalty import loyalty_price
from shop.orders import Order
from shop.receipts import receipt
from shop.refunds import refund
from shop.subscriptions import monthly_price


class HiddenTest(unittest.TestCase):
    def test_apply_discount_edges(self):
        self.assertEqual(pricing.apply_discount("0.05", 50), Decimal("0.03"))
        self.assertEqual(pricing.apply_discount("10", 0, cap=1), Decimal("10.00"))
        self.assertEqual(pricing.apply_discount("10.00", 30, cap="2.50"), Decimal("7.50"))
        self.assertEqual(pricing.apply_discount("10.00", 30, cap=100), Decimal("7.00"))

    def test_subscriptions_and_loyalty(self):
        self.assertEqual(monthly_price("12.99", 15), Decimal("11.04"))
        self.assertEqual(monthly_price("12.99"), Decimal("12.99"))
        self.assertEqual(loyalty_price("80.00", 10, 5), Decimal("75.00"))
        self.assertEqual(loyalty_price("30.00", 10, 5), Decimal("27.00"))

    def test_config_api_cli(self):
        self.assertEqual(config.resolve("total_fn")([(2, "1.10")]), Decimal("2.20"))
        self.assertEqual(api.handle("total", {"lines": [(1, "0.05"), (3, "1")]}), "3.05")
        self.assertEqual(api.handle("coupon", {"amount": "200", "percent": 10, "cap": 5}), "195.00")
        out = subprocess.run([sys.executable, "-m", "shop.cli", "total", "2x1.10", "1x0.05"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "2.25")

    def test_orders_refunds_receipts(self):
        o = Order([(2, "10.00")], weight_kg=1.5)
        self.assertEqual(o.grand_total(), Decimal("25.10"))
        self.assertEqual(refund(o, [(1, "10.00")]), Decimal("10.00"))
        self.assertTrue(receipt([(1, "2")]).endswith("TOTAL 2.00"))
        c = Cart()
        c.add(1, "19.99")
        self.assertEqual(c.total(15), Decimal("16.99"))


if __name__ == "__main__":
    unittest.main()
