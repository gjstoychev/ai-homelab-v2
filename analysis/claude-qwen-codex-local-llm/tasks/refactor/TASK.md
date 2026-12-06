# refactor

A multi-file refactor with tests that define the target API: rename a module and a function, move a calculation that
two modules repeat into one function, update every import and call site, leave the tests alone. `setup.sh` copies
`repo/` into the scratch repository (the runners copy only a task's top-level files). `check.sh` prints
`REFACTOR: PASS` only when the tests pass, the tests are unchanged, the old module and names are gone from `shop/`, the
discount formula is written once, and `cart.py` and `invoice.py` call `apply_discount`.
