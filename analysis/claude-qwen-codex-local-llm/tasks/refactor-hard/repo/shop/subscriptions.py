from decimal import Decimal

from shop.util import to_money


def monthly_price(price, rate=0):
    """Monthly price after a subscriber discount of rate percent."""
    price = Decimal(str(price))
    return to_money(price - price * Decimal(rate) / 100)
