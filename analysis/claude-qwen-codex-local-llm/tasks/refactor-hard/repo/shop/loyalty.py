from decimal import Decimal

from shop.util import to_money


def loyalty_price(amount, pct_off, max_off):
    """Loyalty discount: pct_off percent, at most max_off."""
    amount = Decimal(str(amount))
    off = min(amount * Decimal(pct_off) / 100, Decimal(str(max_off)))
    return to_money(amount - off)
