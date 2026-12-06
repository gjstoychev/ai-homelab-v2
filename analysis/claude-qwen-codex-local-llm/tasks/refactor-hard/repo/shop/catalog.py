from shop.util import to_money

PRICES = {"tea": "4.50", "mug": "9.90", "honey": "7.25"}


def price_of(sku):
    return to_money(PRICES[sku])
