from decimal import Decimal

from shop.util import to_money


def redeem(amount, percent, cap=None):
    """Take percent off amount, but never more than cap (when given)."""
    amount = Decimal(str(amount))
    off = amount * Decimal(percent) / 100
    if cap is not None and off > Decimal(str(cap)):
        off = Decimal(str(cap))
    return to_money(amount - off)
