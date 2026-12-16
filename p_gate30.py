"""3.5.501 (Main 15:09): the dry gate holds for 30 seconds, not 120.

Now that _pool_dry() re-checks the state the gate stands for, a long window buys nothing: if
the providers recover, the gate clears on the next call anyway, so the only thing 120 seconds
adds is refusing customers after a recovery the check has already noticed. What the gate is
still for is not hammering a provider that just failed, and that job takes seconds.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

PAIRS = [
    ('_dry_gate_set(120.0, "core answer: every provider failed")',
     '_dry_gate_set(30.0, "core answer: every provider failed")'),
    ('_dry_gate_set(120.0, "pool and legs cooling")',
     '_dry_gate_set(30.0, "pool and legs cooling")'),
]
for old, new in PAIRS:
    assert s.count(old) == 1, "gate site not found once: %s -> %d" % (old, s.count(old))
assert s.count('VERSION = "3.5.500"') == 1, "version anchor missing"
assert s.count("_dry_gate_set(120.0") == 2, "unexpected extra 120s gate sites"

for old, new in PAIRS:
    s = s.replace(old, new)
s = s.replace('VERSION = "3.5.500"', 'VERSION = "3.5.501"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: dry gate 120s -> 30s, version 3.5.501" % path)
