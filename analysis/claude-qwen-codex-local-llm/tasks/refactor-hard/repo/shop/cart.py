from decimal import Decimal

from shop.util import calc_total, to_money


class Cart:
    def __init__(self):
        self.lines = []

    def add(self, qty, price):
        self.lines.append((qty, price))

    def total(self, discount_pct=0):
        total = calc_total(self.lines)
        if discount_pct:
            total = to_money(total * (1 - Decimal(discount_pct) / 100))
        return total
