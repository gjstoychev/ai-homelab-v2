STOCK = {}


def add_stock(sku, n):
    STOCK[sku] = STOCK.get(sku, 0) + n


def take(sku, n):
    if STOCK.get(sku, 0) < n:
        raise ValueError(f"not enough {sku}")
    STOCK[sku] -= n
