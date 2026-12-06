"""Defaults that name functions by dotted path, so a deployment can override them."""
import importlib

DEFAULTS = {"total_fn": "shop.util.calc_total", "money_fn": "shop.util.to_money"}


def resolve(name):
    module, _, attr = DEFAULTS[name].rpartition(".")
    return getattr(importlib.import_module(module), attr)
