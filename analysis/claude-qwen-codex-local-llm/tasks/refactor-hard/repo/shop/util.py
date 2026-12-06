"""Money helpers."""
from decimal import ROUND_HALF_UP, Decimal


def to_money(x):
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calc_total(lines):
    """Sum of quantity * unit price over (quantity, price) lines."""
    return to_money(sum(Decimal(str(q)) * Decimal(str(p)) for q, p in lines))
