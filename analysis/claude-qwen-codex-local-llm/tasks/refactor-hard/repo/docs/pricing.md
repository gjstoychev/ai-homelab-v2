# Pricing

Totals come from `calc_total` in `shop/util.py`; `to_money` rounds half up to cents. Discounts are percentages:
cart and invoice take `discount_pct`, coupons and loyalty a cap as well, subscriptions a `rate`.
The CLI (`python3 -m shop.cli total 2x1.10`) and the API's `total` handler call `shop.util.calc_total` too.
