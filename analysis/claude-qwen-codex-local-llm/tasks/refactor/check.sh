# Runs in the scratch repository after the run ($1: the run directory). Last line: REFACTOR: PASS or REFACTOR: FAIL.
fail=0
python3 -m unittest -v 2>&1 | tail -20
python3 -m unittest >/dev/null 2>&1 || { echo "FAIL: tests"; fail=1; }
git diff HEAD --quiet -- 'tests/*.py' || { echo "FAIL: tests changed"; fail=1; }
[ -e shop/util.py ] && { echo "FAIL: shop/util.py still there"; fail=1; }
grep -rn --include='*.py' -E 'calc_total|shop\.util|from shop import util|\butil\.' shop && { echo "FAIL: old names left in shop/"; fail=1; }
n=$(grep -rn --include='*.py' 'Decimal(discount_pct) / 100' shop | wc -l)
[ "$n" -le 1 ] || { echo "FAIL: the discount formula is still written $n times"; fail=1; }
{ grep -q apply_discount shop/cart.py && grep -q apply_discount shop/invoice.py; } || { echo "FAIL: cart.py or invoice.py does not call apply_discount"; fail=1; }
[ $fail = 0 ] && echo "REFACTOR: PASS" || echo "REFACTOR: FAIL"
