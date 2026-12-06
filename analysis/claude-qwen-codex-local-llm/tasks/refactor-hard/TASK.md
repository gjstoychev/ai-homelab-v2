# refactor-hard

A harder version of `../refactor` (which stays as it was, so its results compare): the same rename (`shop/util.py` to
`shop/pricing.py`, `calc_total` to `order_total`) and extraction (`apply_discount(amount, pct, cap=None)`) in a
package of 16 modules, where the visible tests point at only part of the work:

- The discount is repeated in five modules in four forms: `total * (1 - pct / 100)` (cart, invoice),
  `amount - off` with a cap (coupons), `price - price * rate / 100` (subscriptions), `min(…, max_off)` (loyalty). The
  prompt does not name them; the visible tests cover only cart, invoice and coupons.
- The old names appear as an import alias (`from shop import util as u`, cli), a `module:function` string resolved
  with importlib (export), a dotted path in a dict (config), a lambda table (api), a local import inside a function
  (refunds), a docstring, `README.md` and `docs/pricing.md`.
- No alias: `shop.pricing` must not keep `calc_total`.
- `hidden/test_hidden.py`: run by `check.sh` after the agent (copied into `tests/` for the check and removed again;
  `setup.sh` copies only `repo/`): apply_discount's edges (rounding half up, a cap above and below the discount),
  subscriptions, loyalty, config, api, the CLI by subprocess, orders, refunds, receipts. Its values were checked
  against the original code.

`check.sh` prints `REFACTOR: PASS` only when the visible and the hidden tests pass, the visible tests are unchanged,
`shop/util.py` is gone, no old name is left in `shop/`, `docs/` or `README.md`, the discount formula is written at
most once, and cart, invoice, coupons, subscriptions and loyalty call `apply_discount`.
