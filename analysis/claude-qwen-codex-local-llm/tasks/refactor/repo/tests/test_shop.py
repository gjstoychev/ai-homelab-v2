import importlib.util
import unittest
from decimal import Decimal

from shop.cart import Cart
from shop.invoice import invoice_total
from shop.pricing import apply_discount, order_total
from shop.report import summary


class ShopTest(unittest.TestCase):
    def test_order_total(self):
        self.assertEqual(order_total([(2, "1.10"), (1, "0.05")]), Decimal("2.25"))

    def test_apply_discount(self):
        self.assertEqual(apply_discount(Decimal("10.00"), 15), Decimal("8.50"))
        self.assertEqual(apply_discount(Decimal("10.00"), 0), Decimal("10.00"))

    def test_cart(self):
        c = Cart()
        c.add(3, "2.00")
        self.assertEqual(c.total(), Decimal("6.00"))
        self.assertEqual(c.total(10), Decimal("5.40"))

    def test_invoice(self):
        self.assertEqual(invoice_total([(1, "100")], 10, 20), Decimal("108.00"))

    def test_report(self):
        self.assertEqual(summary({"b": [(1, "1")], "a": [(2, "2.5")]}), {"a": "5.00", "b": "1.00"})

    def test_old_module_gone(self):
        self.assertIsNone(importlib.util.find_spec("shop.util"))
