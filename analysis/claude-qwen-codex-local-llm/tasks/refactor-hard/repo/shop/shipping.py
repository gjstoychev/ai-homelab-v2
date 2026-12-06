from decimal import Decimal

from shop.util import to_money

FREE_FROM = Decimal("50.00")


def shipping_cost(subtotal, weight_kg):
    if Decimal(str(subtotal)) >= FREE_FROM:
        return Decimal("0.00")
    return to_money(Decimal("3.90") + Decimal(str(weight_kg)) * Decimal("0.80"))
