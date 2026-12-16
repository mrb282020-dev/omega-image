"""3.5.507: the pool fallback spends the caller's clock, not the walk's six-second floor."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

fails = []

# The floor is what made a three-second leg six seconds. Both constants must still be the ones
# this change was reasoned about; if either moves, the arithmetic below stops describing the code.
if "max(min(timeout * 1.5, 10.0), 6.0)" not in src:
    fails.append("the walk's planned deadline line changed shape")
if "max(2.0, float(budget))" not in src:
    fails.append("the budget branch changed shape")


def plan(timeout, budget=0.0):
    """What _pool_answer plans, from the two lines above."""
    d = max(min(timeout * 1.5, 10.0), 6.0)
    if budget:
        d = min(d, max(2.0, float(budget)))
    return d


if plan(3.0) != 6.0:
    fails.append("the floor no longer doubles a 3s leg: %r" % (plan(3.0),))
if plan(3.0, 3.0) != 3.0:
    fails.append("a named 3s budget no longer plans 3s: %r" % (plan(3.0, 3.0),))

# The fallback inside _groq_answer must hand the pool the caller's timeout as its budget.
m = re.search(r"def _groq_answer\(.*?\n(?=\ndef |\n@)", src, re.S)
if not m:
    fails.append("_groq_answer not found")
else:
    body = m.group(0)
    call = re.search(r"_pool_answer\(system, prompt, timeout, max_tokens([^)]*)\)", body)
    if not call:
        fails.append("the pool fallback call changed shape")
    elif "budget=timeout" not in call.group(1):
        fails.append("the fallback still calls the pool without a budget: %r" % (call.group(0),))

# One change, one site: no other pool call in the file gained a budget in this build.
budget_sites = [ln for ln in src.splitlines() if "budget=" in ln and "_pool_answer" in ln]
if len(budget_sites) > 2:
    fails.append("more pool call sites carry a budget than this change accounts for: %d"
                 % len(budget_sites))

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
