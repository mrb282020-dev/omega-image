"""3.5.518: the model probe is paid by the first real request, once, and /health says when we booted."""
import ast
import io
import sys

src = io.open(sys.argv[1], encoding="utf-8").read()
fails = []
tree = ast.parse(src)

FUNCS = {}
for node in tree.body:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        FUNCS[node.name] = node

# 1. The boot thread is gone: no startup thread that runs warmup().
startup = ast.get_source_segment(src, FUNCS.get("startup")) or ""
if "target=warmup" in startup:
    fails.append("startup() still starts warmup() - that is the per-boot provider call")
if "warmup" in startup:
    fails.append("startup() still mentions warmup")

# 2. The probe exists, is locked, is cached, and does not run inline.
probe = ast.get_source_segment(src, FUNCS.get("_probe_once")) or ""
if not probe:
    fails.append("no _probe_once")
else:
    if "_PROBE_LOCK" not in probe:
        fails.append("the probe is not guarded by a lock")
    if 'if _PROBE["started"]:' not in probe:
        fails.append("the probe has no once-only guard")
    if "Thread(target=_run" not in probe:
        fails.append("the probe does not run in a thread - the request would wait for it")
    if "_PROBE[\"done\"] = True" not in probe:
        fails.append("the probe does not cache that it finished, so a failure could re-run")
    if "except Exception:  # noqa: BLE001\n        pass" in probe:
        fails.append("the probe swallows its failure")

# 3. It is triggered by the request path, not by boot, and not by health or the probes.
mw = ast.get_source_segment(src, FUNCS.get("_security_middleware")) or ""
if "_probe_once()" not in mw:
    fails.append("the middleware never starts the probe")
if "_PROBE_SKIP" not in mw:
    fails.append("the middleware does not skip health and probe paths")

# 4. /health carries started_at and nothing was removed from it.
health = ast.get_source_segment(src, FUNCS.get("health")) or ""
if '"started_at": _PROCESS_STARTED_ISO' not in health:
    fails.append("/health does not report started_at")
if "def _PROCESS_STARTED_ISO" in src:
    fails.append("started_at is a function, not a value")

# 5. The chain's fall-through is untouched: the probe is an optimisation, never a dependency.
if "_probe_once" in (ast.get_source_segment(src, FUNCS.get("_model_charge")) or ""):
    fails.append("the probe is wired into the charge path - it must never gate an answer")

if 'VERSION = "3.5.518"' not in src:
    fails.append("version is not 3.5.518")
if 'VERSION = "3.5.517"' in src:
    fails.append("the old version string is still there")

_imp = src.find("import time as _time")
_use = src.find("_PROCESS_STARTED = _time.time()")
if _imp < 0 or _use < 0 or _imp > _use:
    fails.append("_time is used at import time before it is imported")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: no boot probe, one locked probe per process from the first real request, started_at in /health")
