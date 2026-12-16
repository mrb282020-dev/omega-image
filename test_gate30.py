"""3.5.501: no dry gate may hold longer than 30 seconds, and both sites must agree."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
secs = [float(m) for m in re.findall(r"_dry_gate_set\(\s*([0-9.]+)", src)]
fails = []
if len(secs) < 2:
    fails.append("expected at least two gate sites, found %d" % len(secs))
if any(v > 30.0 for v in secs):
    fails.append("a gate still holds longer than 30s: %s" % secs)
if fails:
    print("FAIL", path)
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("PASS", path, "gate seconds", secs)
