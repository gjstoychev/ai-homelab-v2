"""CSV export. Columns are computed by functions named as "module:function", so a deployment can swap them."""
import csv
import importlib
import io

COLUMNS = [("total", "shop.util:calc_total")]


def _resolve(ref):
    module, name = ref.split(":")
    return getattr(importlib.import_module(module), name)


def to_csv(orders):
    """{name: lines} -> CSV text with a header, one row per order, sorted by name."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["name"] + [c for c, _ in COLUMNS])
    for name, lines in sorted(orders.items()):
        w.writerow([name] + [str(_resolve(ref)(lines)) for _, ref in COLUMNS])
    return out.getvalue()
