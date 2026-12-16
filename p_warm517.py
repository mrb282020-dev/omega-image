"""3.5.517: a cheap boot warm-up - the database, the price catalogue, one page render.

Main 19:54 spec. On free compute the instance sleeps, and the first request after a sleep pays
process start plus everything the first real request would have paid. The request that wakes the
instance cannot be helped; the ones after it can. Three steps, all cheap, none of them touching a
model, a tool, a search or a provider: those cost Omar's credits and a warm-up must never spend
them. It runs in a background thread after the other boot threads, bounded by a deadline, one
attempt per step, every failure logged and none swallowed.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

WARM = '''

# --- 3.5.517 (Main 19:54): the boot warm-up, and what it is allowed to touch -------------------
# Three steps, in this order, each one the same code path a real request takes:
#   1. the database, opened and proven with the cheapest statement there is;
#   2. the price catalogue, built the way a price answer builds it;
#   3. one product page, rendered into a string and thrown away.
# Nothing else. No provider call, no tool, no search, no summary - those cost credits, and a
# warm-up that spends money to save a second is a worse bug than the cold start it fixes.
# It runs in a thread started from the startup hook, so it can never delay the port binding: a
# warm-up that blocks boot fails the health check and turns a slow first request into a boot loop.
_WARM = {"done": False, "at": None, "steps": {}, "budget_s": 8.0}
_WARM_LOCK = threading.Lock()


def _warm_step(name: str, fn, started: float) -> None:
    """One step, once, inside the budget. Logs its own outcome either way."""
    _log = logging.getLogger("omega.warm")
    _left = _WARM["budget_s"] - (_time.time() - started)
    if _left <= 0:
        _WARM["steps"][name] = {"ok": False, "ms": 0, "note": "skipped: budget spent"}
        _log.warning("warm %s skipped: budget spent", name)
        return
    _t0 = _time.time()
    try:
        ok, note = fn()
    except Exception as exc:  # noqa: BLE001 - a failed warm-up is reported, never fatal
        ok, note = False, "%s: %s" % (type(exc).__name__, str(exc)[:120])
    _ms = int((_time.time() - _t0) * 1000)
    _WARM["steps"][name] = {"ok": bool(ok), "ms": _ms, "note": str(note)[:160]}
    (_log.info if ok else _log.warning)("warm %s ok=%s ms=%d %s", name, bool(ok), _ms,
                                        str(note)[:120])


def _warm_db() -> tuple:
    """The connection, opened and kept, proven with the cheapest query available."""
    r = _neon_sql("SELECT 1 AS one", [])
    if not r:
        return False, "no store answered"
    rows = r.get("rows") or []
    return (True, "rows=%d" % len(rows)) if rows else (False, "empty reply")


def _warm_catalogue() -> tuple:
    """The price line, built exactly as a price answer builds it."""
    line = _price_list_sentence()
    return (bool(line), "chars=%d" % len(str(line or "")))


def _warm_page() -> tuple:
    """One product page through the real renderer, then thrown away."""
    html = _product_page_html("guard")
    return (bool(html), "chars=%d" % len(str(html or "")))


def _boot_warm() -> None:
    """Run the warm-up once. Safe to call twice: the second call returns immediately."""
    with _WARM_LOCK:
        if _WARM["done"]:
            return
        _WARM["done"] = True
    started = _time.time()
    for _name, _fn in (("db", _warm_db), ("catalogue", _warm_catalogue), ("page", _warm_page)):
        _warm_step(_name, _fn, started)
    _WARM["at"] = int(started)
    logging.getLogger("omega.warm").info(
        "warm-up finished in %d ms: %s", int((_time.time() - started) * 1000),
        " ".join("%s=%s/%dms" % (k, "ok" if v["ok"] else "FAIL", v["ms"])
                 for k, v in _WARM["steps"].items()))

'''

ANCHOR = '@app.on_event("shutdown")\nasync def shutdown() -> None:'
assert s.count(ANCHOR) == 1, "the shutdown anchor: %d" % s.count(ANCHOR)
s = s.replace(ANCHOR, WARM + "\n" + ANCHOR, 1)

# Start it from the startup hook, after the other threads, so it never delays binding.
OLD = ('    # 3.4.294: the knowledge store loads in the background, never on a client\'s request.\n'
       '    threading.Thread(target=_kb_boot, daemon=True).start()')
NEW = (OLD + '\n'
       '    # 3.5.517 (Main 19:54): the cheap warm-up, in its own thread after the rest. It touches\n'
       '    # no provider and no tool, so it costs nothing but a few milliseconds of this process.\n'
       '    threading.Thread(target=_boot_warm, daemon=True).start()')
assert s.count(OLD) == 1, "the startup anchor: %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

# A read-only way to see the numbers, so the report is evidence rather than a log grep.
OLD_EP = '@app.get("/selftest/attr")'
NEW_EP = '''@app.get("/selftest/warm")
def selftest_warm(request: Request):
    """3.5.517: what the boot warm-up did, in milliseconds. Read-only, probe gated."""
    if not _probe_ok(request):
        return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
    return JSONResponse({"ok": True, "version": VERSION, "done": bool(_WARM["done"]),
                         "at": _WARM["at"], "budget_s": _WARM["budget_s"],
                         "steps": dict(_WARM["steps"])},
                        headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/selftest/attr")'''
assert s.count(OLD_EP) == 1, "the attr endpoint anchor: %d" % s.count(OLD_EP)
s = s.replace(OLD_EP, NEW_EP, 1)

assert s.count('VERSION = "3.5.516"') == 1
s = s.replace('VERSION = "3.5.516"', 'VERSION = "3.5.517"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
