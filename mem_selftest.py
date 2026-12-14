"""3.5.353: the write path answers for itself, in one unauthenticated request.

Main 14:11: stop inferring the write from the next turn's load. Two self-tests, no identity, no
session, no chat turn:
  /selftest/store  generates a random key, writes it with the same `_kv_set` the save uses,
                   reads it straight back, and returns {key, write_result, read_result, rows, ms}.
  /selftest/hist   calls `_hist_save` and then `_hist_load` with a random identity and session
                   id, so the exact functions the turn uses are exercised with the exact key
                   builder the turn uses.
If /selftest/store fails, the store write path is broken and the chat route is innocent. If it
passes and /selftest/hist fails, the fault is in the history layer, not in Neon.
Applies after 3.5.352.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.353"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    'def _turn_save_finally(request, resp):\n',
    '@app.get("/selftest/store")\n'
    'def selftest_store():\n'
    '    """3.5.353: the store write and read, measured in one request, with no identity."""\n'
    '    import time as _t\n'
    '    out = {"ok": False, "key": "", "write_result": None, "read_result": "", "rows": -1, "ms": 0}\n'
    '    try:\n'
    '        _k = "selftest:" + hashlib.sha256(os.urandom(16)).hexdigest()[:24]\n'
    '        _v = "v-" + _k[-8:]\n'
    '        out["key"] = _k\n'
    '        _t0 = _t.time()\n'
    '        out["write_result"] = bool(_kv_set(_k, _v))\n'
    '        out["read_result"] = str(_kv_get(_k) or "")\n'
    '        out["rows"] = 1 if out["read_result"] else 0\n'
    '        out["ms"] = int((_t.time() - _t0) * 1000)\n'
    '        out["ok"] = bool(out["write_result"] and out["read_result"] == _v)\n'
    '        out["neon_ok"] = _KV.get("ok")\n'
    '        out["neon_err"] = str(_KV.get("err") or "")[:160]\n'
    '        out["mode"] = str(_KV.get("mode") or "")\n'
    '    except Exception as exc:  # noqa: BLE001 - the test reports, it never raises\n'
    '        out["error"] = repr(exc)[:200]\n'
    '    return JSONResponse(out)\n'
    '\n'
    '\n'
    '@app.get("/selftest/hist")\n'
    'def selftest_hist():\n'
    '    """3.5.353: the exact save and load the chat turn uses, with a random conversation."""\n'
    '    import time as _t\n'
    '    out = {"ok": False, "rows": -1}\n'
    '    try:\n'
    '        _h = hashlib.sha256(os.urandom(16)).hexdigest()[:24]\n'
    '        _sub = "s:" + _h\n'
    '        _sid = "st-" + _h\n'
    '        out["sub"] = _sub\n'
    '        out["sid"] = _sid\n'
    '        out["key"] = _hist_key(_sub, _sid)\n'
    '        _t0 = _t.time()\n'
    '        _hist_save(_sub, [{"role": "me", "text": "probe"}, {"role": "ai", "text": "ok"}], _sid)\n'
    '        _got = _hist_load(_sub, _sid)\n'
    '        out["rows"] = len(_got or [])\n'
    '        out["got"] = (list(_got or []))[:2]\n'
    '        out["ms"] = int((_t.time() - _t0) * 1000)\n'
    '        out["ok"] = bool(out["rows"] >= 2)\n'
    '        out["diag"] = dict(_STORE_DIAG.get("hist") or {})\n'
    '    except Exception as exc:  # noqa: BLE001\n'
    '        out["error"] = repr(exc)[:200]\n'
    '    return JSONResponse(out)\n'
    '\n'
    '\n'
    'def _turn_save_finally(request, resp):\n',
    "selftests",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.353 (store self-tests)")
