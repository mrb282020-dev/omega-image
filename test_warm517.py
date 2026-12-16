"""3.5.517: the boot warm-up touches the database, the catalogue and one render - and nothing else."""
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

if "_boot_warm" not in FUNCS:
    print("FAIL\n - no _boot_warm")
    sys.exit(1)

# 1. What the warm-up may call. Each step must exist and be reachable from _boot_warm.
body = ast.get_source_segment(src, FUNCS["_boot_warm"]) or ""
for step in ('"db", _warm_db', '"catalogue", _warm_catalogue', '"page", _warm_page'):
    if step not in body:
        fails.append("_boot_warm does not run %s" % step)
if body.find("_warm_db") > body.find("_warm_catalogue") or body.find("_warm_catalogue") > body.find("_warm_page"):
    fails.append("the steps are not in the order the spec fixes: db, catalogue, page")

# 2. What it may NOT do: no model, no tool, no search, no provider, no network.
FORBIDDEN = ("warmup", "groq", "gemini", "openai", "anthropic", "openrouter", "providers",
             "urllib", "requests.", "httpx", "search_", "_web_", "tool_", "model_charge",
             "_legtest", "telegram")
for name in ("_warm_db", "_warm_catalogue", "_warm_page", "_boot_warm"):
    seg = ast.get_source_segment(src, FUNCS.get(name)) or ""
    for bad in FORBIDDEN:
        if bad in seg:
            fails.append("%s reaches %r - a warm-up must not spend a provider call" % (name, bad))

# 3. It is started from the startup hook, in a thread, after the knowledge store.
startup = ast.get_source_segment(src, FUNCS.get("startup")) or ""
if "Thread(target=_boot_warm" not in startup:
    fails.append("_boot_warm is not started from startup()")
if startup.find("_kb_boot") > startup.find("_boot_warm"):
    fails.append("the warm-up is started before the knowledge store, not after")

# 4. Bounded, idempotent, one attempt, and no swallowed failure.
if "_WARM[\"budget_s\"]" not in src:
    fails.append("no budget")
if "if _WARM[\"done\"]:" not in src:
    fails.append("not idempotent")
seg_all = "".join((ast.get_source_segment(src, FUNCS.get(n)) or "")
                  for n in ("_warm_step", "_boot_warm"))
if "except Exception:  # noqa: BLE001\n        pass" in seg_all:
    fails.append("a failure is swallowed")
if "_log.warning" not in seg_all:
    fails.append("a failed step is not logged")

# 5. A read-only way to read the numbers.
if '@app.get("/selftest/warm")' not in src:
    fails.append("no /selftest/warm")
if 'if not _probe_ok(request):' not in src.split('@app.get("/selftest/warm")')[1][:400]:
    fails.append("/selftest/warm is not probe gated")

if 'VERSION = "3.5.517"' not in src:
    fails.append("version is not 3.5.517")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: three cheap steps, in order, no provider, bounded and idempotent")
