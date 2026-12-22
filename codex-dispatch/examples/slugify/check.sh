#!/bin/bash
# Exit 0 = pass. Print what failed: this output is all the executor gets back.
cd "$(dirname "$0")/work" && python3 - <<'PY'
import sys
from slugify import slugify
cases = [  # (args, expected, kind)
    (("Crème Brûlée",), "creme-brulee", "fix"),
    (("hello big world", 10), "hello-big", "fix"),
    (("Ångström unit", 9), "angstrom", "fix"),
    (("Hello, World!",), "hello-world", "must not change"),
    (("a--b  c",), "a-b-c", "must not change"),
    (("",), "", "must not change"),
]
bad = [f"[{k}] slugify{a} = {slugify(*a)!r}, want {w!r}" for a, w, k in cases if slugify(*a) != w]
print("\n".join(bad) or "all passed")
sys.exit(bool(bad))
PY
