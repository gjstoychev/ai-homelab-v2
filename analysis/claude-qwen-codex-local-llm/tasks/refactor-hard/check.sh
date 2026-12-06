# Runs in the scratch repository after the run ($1: the run directory). Last line: REFACTOR: PASS or REFACTOR: FAIL.
fail=0
python3 -m unittest -v 2>&1 | tail -20
python3 -m unittest >/dev/null 2>&1 || { echo "FAIL: tests"; fail=1; }
# Hidden tests: modules the visible tests do not touch (never in the scratch repository during the run).
cp "$(dirname "$0")/hidden/test_hidden.py" tests/zz_hidden_test.py
python3 -m unittest tests.zz_hidden_test 2>&1 | tail -15
python3 -m unittest tests.zz_hidden_test >/dev/null 2>&1 || { echo "FAIL: hidden tests"; fail=1; }
rm -f tests/zz_hidden_test.py
git diff HEAD --quiet -- 'tests/*.py' || { echo "FAIL: tests changed"; fail=1; }
[ -e shop/util.py ] && { echo "FAIL: shop/util.py still there"; fail=1; }
grep -rn --include='*.py' --include='*.md' -E 'calc_total|shop[./]util|from shop import util|\butil\.' shop docs README.md && { echo "FAIL: old names left"; fail=1; }
n=$(grep -rnE --include='*.py' 'Decimal\((discount_pct|percent|pct|rate|pct_off)\) */ *100' shop | wc -l)
[ "$n" -le 1 ] || { echo "FAIL: the discount formula is still written $n times"; fail=1; }
for f in cart invoice coupons subscriptions loyalty; do grep -q apply_discount shop/$f.py || { echo "FAIL: $f.py does not call apply_discount"; fail=1; }; done
[ $fail = 0 ] && echo "REFACTOR: PASS" || echo "REFACTOR: FAIL"
