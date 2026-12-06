from shop.util import calc_total


def summary(orders):
    """{name: lines} -> {name: total as a string}, sorted by name."""
    return {name: str(calc_total(lines)) for name, lines in sorted(orders.items())}
