"""3.5.518: the model probe is paid by the first real request, not by every boot.

Main 20:00. `omega/llm.py`'s warmup() makes a real completion call per candidate until one
answers (llm.py:189, `llm._call(model, "You are a health check. Answer with one word.", "ping")`),
and api.py started it from the startup hook - so every wake-up of a sleeping free instance spent
at least one provider call on a reply nobody reads. The chain already falls through on a dead model
at request time, so the probe was never buying availability, only a head start. It is now spent by
a request that was going to spend a call anyway, in a thread that request never waits for, once
per process, cached whether it worked or not.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()


def one(old, new, what):
    global s
    n = s.count(old)
    assert n == 1, "%s: expected 1, found %d" % (what, n)
    s = s.replace(old, new, 1)


# 1. The probe state and the trigger, defined beside the middleware that uses it.
PROBE = '''# --- 3.5.518 (Main 20:00): the model probe, paid by the first real request -------------------
# It buys a head start on picking a model that answers, and the request chain already falls through
# on a dead model, so it was never buying availability. Paid at boot it was spent on every wake-up
# of a sleeping instance, including the ones nobody touched; paid here it is spent by a request
# that was going to spend a model call anyway, and a quiet instance costs nothing at all.
_PROBE = {"started": False, "done": False, "ok": None, "at": None, "why": ""}
_PROBE_LOCK = threading.Lock()
_PROBE_SKIP = ("/health", "/ready", "/selftest", "/favicon", "/static", "/omega-logo", "/robots.txt")
import time as _time
_PROCESS_STARTED = _time.time()
_PROCESS_STARTED_ISO = _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(_PROCESS_STARTED))


def _probe_once() -> None:
    """Start the model probe once per process, and never make a request wait for it.

    One attempt per candidate inside warmup(), cached whether it succeeded or failed: a failed
    probe that re-ran on every request would turn an optimisation into a tax.
    """
    with _PROBE_LOCK:
        if _PROBE["started"]:
            return
        _PROBE["started"] = True

    def _run() -> None:
        try:
            warmup()
            _PROBE["ok"] = True
            _PROBE["why"] = "warmup ok"
        except Exception as exc:  # noqa: BLE001 - a failed probe is reported, never retried
            _PROBE["ok"] = False
            _PROBE["why"] = "%s: %s" % (type(exc).__name__, str(exc)[:120])
            logging.getLogger("omega.warm").warning("model probe failed: %s", _PROBE["why"])
        finally:
            _PROBE["done"] = True
            _PROBE["at"] = int(_time.time())

    threading.Thread(target=_run, daemon=True).start()


@app.middleware("http")'''

one('@app.middleware("http")\nasync def _security_middleware(request: Request, call_next):',
    PROBE + '\nasync def _security_middleware(request: Request, call_next):',
    "the security middleware anchor")

# 2. The trigger: the first real request, never a health or probe path.
one('''    if str(request.url.path or "") in ("/api/codelab/actions/callback",
                                     "/api/animation/deliver"):
        return await call_next(request)''',
    '''    if str(request.url.path or "") in ("/api/codelab/actions/callback",
                                     "/api/animation/deliver"):
        return await call_next(request)
    # 3.5.518: the first real request starts the model probe, in a thread it never waits for.
    try:
        if not str(request.url.path or "").startswith(_PROBE_SKIP):
            _probe_once()
    except Exception as exc:  # noqa: BLE001 - a probe must never break a request
        logging.getLogger("omega.warm").warning("probe trigger failed: %r", exc)''',
    "the callback bypass anchor")

# 3. The boot thread goes.
one('    threading.Thread(target=warmup, daemon=True).start()',
    '    # 3.5.518 (Main 20:00): the model probe used to start here, on every boot, and every\n'
    '    # wake-up of a sleeping instance paid for it. It is now started by the first real request\n'
    '    # (see _probe_once), where it is paid by a request that was going to spend a call anyway.',
    "the boot warmup thread")

# 4. /health says when this process started.
one('''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,
            "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N,''',
    '''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,
            # 3.5.518 (Main 20:00): when this process started. Not a boot counter - one field, so
            # "how often does this thing boot" is one curl instead of a log-reading exercise.
            "started_at": _PROCESS_STARTED_ISO,
            "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N,''',
    "the health body")

# 5. The probe's state is readable with the warm-up numbers.
one('''    return JSONResponse({"ok": True, "version": VERSION, "done": bool(_WARM["done"]),
                         "at": _WARM["at"], "budget_s": _WARM["budget_s"],
                         "steps": dict(_WARM["steps"])},''',
    '''    return JSONResponse({"ok": True, "version": VERSION, "done": bool(_WARM["done"]),
                         "at": _WARM["at"], "budget_s": _WARM["budget_s"],
                         "steps": dict(_WARM["steps"]), "probe": dict(_PROBE),
                         "started_at": _PROCESS_STARTED_ISO},''',
    "the warm selftest body")

assert s.count('VERSION = "3.5.517"') == 1
s = s.replace('VERSION = "3.5.517"', 'VERSION = "3.5.518"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
