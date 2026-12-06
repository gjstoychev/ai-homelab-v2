from decimal import Decimal

from shop import util


def invoice_total(lines, discount_pct=0, tax_pct=20):
    net = util.calc_total(lines)
    if discount_pct:
        net = util.to_money(net * (1 - Decimal(discount_pct) / 100))
    return util.to_money(net * (1 + Decimal(tax_pct) / 100))
