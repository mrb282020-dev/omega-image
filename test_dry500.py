"""3.5.500: the dry gate must not outlive the cooling that set it.

Behavioural, not textual: the real _pool_dry source is extracted from the file under test and
run against a stubbed clock and provider state, in both directions.
"""
import io, sys, types, re

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
start = src.index("def _pool_cooling") if "def _pool_cooling" in src else src.index("def _pool_dry")
end = src.index("\ndef ", src.index("def _pool_dry"))
body = src[start:end]

NOW = [1000.0]
def _dry_gate_set(secs, why):
    ns["_DRY_GATE"]["until"] = max(float(ns["_DRY_GATE"].get("until") or 0.0), NOW[0] + float(secs))

ns = {
    "_time": types.SimpleNamespace(time=lambda: NOW[0]),
    "_DRY_GATE": {"until": 0.0},
    "_POOL": {"state": {}},
    "_PROV": {},
    "_DRY": {},
    "_guard_err": lambda *a: None,
    "_dry_gate_set": _dry_gate_set,
}
exec(compile(body, path, "exec"), ns)
pool_dry = ns["_pool_dry"]

def state(pool_cooling, gemini_down, groq_down):
    ns["_POOL"]["state"] = {"m%d" % i: {"down_until": NOW[0] + (60 if pool_cooling else -60)} for i in range(3)}
    ns["_PROV"]["gemini_down_until"] = NOW[0] + (60 if gemini_down else -60)
    ns["_PROV"]["groq_down_until"] = NOW[0] + (60 if groq_down else -60)

fails = []
def check(name, got, want):
    if got != want:
        fails.append("%s: got %s want %s" % (name, got, want))

# A. the bug: gate set on a real failure, providers recovered, gate still has 100s to run
state(True, True, True)
ns["_DRY_GATE"]["until"] = NOW[0] + 100
state(False, False, False)          # cooldowns expired while the gate did not
check("A gate on, providers recovered", pool_dry(), False)

# B. gate set and the condition still holds: must stay dry
state(True, True, True)
ns["_DRY_GATE"]["until"] = NOW[0] + 100
check("B gate on, providers still cooling", pool_dry(), True)

# C. no gate, everything cooling: dry, and the gate arms itself
state(True, True, True)
ns["_DRY_GATE"]["until"] = 0.0
check("C no gate, all cooling", pool_dry(), True)
check("C gate armed", ns["_DRY_GATE"]["until"] > NOW[0], True)

# D. no gate, one leg live: not dry
state(True, True, False)
ns["_DRY_GATE"]["until"] = 0.0
check("D no gate, groq live", pool_dry(), False)

# E. after clearing, the very next call must not be dry again
state(False, False, False)
check("E gate cleared, next call live", pool_dry(), False)

if fails:
    print("FAIL", path)
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("PASS", path)
