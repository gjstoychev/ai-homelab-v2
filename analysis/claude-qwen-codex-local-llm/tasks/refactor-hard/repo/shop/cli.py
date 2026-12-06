"""python3 -m shop.cli total 2x1.10 1x0.05  ->  2.25"""
import sys

from shop import util as u


def parse(items):
    return [(int(q), p) for q, p in (i.split("x", 1) for i in items)]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["total"]:
        print(u.calc_total(parse(argv[1:])))
        return 0
    print("usage: python3 -m shop.cli total QTYxPRICE...", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
