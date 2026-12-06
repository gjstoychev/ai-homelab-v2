from shop.util import to_money


def refund(order, lines_back):
    """Refund for returned lines (computed like the order's subtotal, see shop.util.calc_total)."""
    from shop.util import calc_total
    return to_money(min(calc_total(lines_back), order.subtotal()))
