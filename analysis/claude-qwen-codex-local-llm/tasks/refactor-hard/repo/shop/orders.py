from shop.shipping import shipping_cost
from shop.util import calc_total


class Order:
    def __init__(self, lines, weight_kg=0):
        self.lines, self.weight_kg = lines, weight_kg

    def subtotal(self):
        return calc_total(self.lines)

    def grand_total(self):
        sub = self.subtotal()
        return sub + shipping_cost(sub, self.weight_kg)
