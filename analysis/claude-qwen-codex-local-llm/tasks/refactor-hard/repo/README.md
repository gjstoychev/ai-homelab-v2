# shop

Small money helpers for the shop.

- `shop/util.py`: `to_money` rounds to cents; `calc_total` sums (quantity, price) lines.
- `shop/cart.py`, `shop/invoice.py`: totals with a discount (invoice adds tax).
- `shop/coupons.py`: a percentage coupon with an optional cap.
- `shop/subscriptions.py`, `shop/loyalty.py`: subscriber and loyalty prices.
- `shop/cli.py`, `shop/api.py`, `shop/config.py`: command line, request handlers, overridable defaults.
- `shop/report.py`, `shop/export.py`: per-order totals as a dict and as CSV.

See `docs/pricing.md`. Use `shop.util.calc_total` for any new total.
