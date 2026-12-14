"""3.5.338: a store that is down must say so.

Main 11:34: add the diagnostic field to the chat JSON, name the store failure, and never
swallow a failed write again. Measured on 3.5.337, no cookies, same session_id: the guest
identity is filled now, and the answer still has neither the name nor the date, which is
what a store that holds nothing looks like from outside.

The store is Neon Postgres over HTTPS (`_neon_sql`, env DATABASE_URL) and `_kv_set` returns
False on any failure while `_hist_save` swallows it, so "memory does not work" and "the
store is dead" were the same symptom. This patch makes the second one visible: every read
and write is counted, the last key is kept, a failed write logs a warning, and the chat JSON
carries a `store` object with the store's own verdict. The page ignores unknown fields.

Applies after 3.5.337 (fix7_front_half.py).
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.338"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '_KV = {"ok": None, "err": "", "mode": ""}\n',
    '_KV = {"ok": None, "err": "", "mode": ""}\n'
    '# 3.5.338 (Main 11:34): the store keeps its own verdict for the turn, so a broken store\n'
    '# is visible in the chat JSON instead of looking like "memory does not work".\n'
    '_STORE_DIAG = {"ops": 0, "fails": 0, "last_key": "", "last_err": "", "set_ok": None,\n'
    '               "get_rows": -1, "hist_key": ""}\n'
    '\n'
    '\n'
    'def _sd_note(kind, key, ok, rows=-1):\n'
    '    """Count one store operation. Never raises: diagnostics must not break a turn."""\n'
    '    try:\n'
    '        _STORE_DIAG["ops"] = int(_STORE_DIAG.get("ops") or 0) + 1\n'
    '        _STORE_DIAG["last_key"] = str(key or "")[:120]\n'
    '        if kind == "set":\n'
    '            _STORE_DIAG["set_ok"] = bool(ok)\n'
    '            _STORE_DIAG["hist_key"] = str(key or "")[:120]\n'
    '        if not ok:\n'
    '            _STORE_DIAG["fails"] = int(_STORE_DIAG.get("fails") or 0) + 1\n'
    '            _STORE_DIAG["last_err"] = str(_KV.get("err") or "")[:160]\n'
    '        if rows is not None and int(rows) >= 0:\n'
    '            _STORE_DIAG["get_rows"] = int(rows)\n'
    '    except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '        pass\n'
    '\n'
    '\n'
    'def _store_diag():\n'
    '    """The store state for this turn, as a field the page ignores."""\n'
    '    try:\n'
    '        _dsn = bool((os.environ.get("DATABASE_URL") or "").strip())\n'
    '    except Exception:  # noqa: BLE001\n'
    '        _dsn = None\n'
    '    return {\n'
    '        "dsn": _dsn,\n'
    '        "neon_ok": _KV.get("ok"),\n'
    '        "neon_err": str(_KV.get("err") or "")[:160],\n'
    '        "mode": str(_KV.get("mode") or ""),\n'
    '        "ops": _STORE_DIAG.get("ops"),\n'
    '        "fails": _STORE_DIAG.get("fails"),\n'
    '        "set_ok": _STORE_DIAG.get("set_ok"),\n'
    '        "get_rows": _STORE_DIAG.get("get_rows"),\n'
    '        "hist_key": _STORE_DIAG.get("hist_key"),\n'
    '        "last_key": _STORE_DIAG.get("last_key"),\n'
    '        "last_err": _STORE_DIAG.get("last_err"),\n'
    '        "cap_live": bool(_CAP_LIVE),\n'
    '        "cap_failed": _CAP.get("failed"),\n'
    '        "cap_saved": _CAP.get("saved"),\n'
    '    }\n',
    "store-diag-block",
)

s = swap(
    '    reply = _neon_sql("INSERT INTO omega_kv (k, v) VALUES ($1, $2) "\n'
    '                      "ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v",\n'
    '                      [key, value])\n'
    '    return reply is not None\n',
    '    reply = _neon_sql("INSERT INTO omega_kv (k, v) VALUES ($1, $2) "\n'
    '                      "ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v",\n'
    '                      [key, value])\n'
    '    _ok = reply is not None\n'
    '    if not _ok:\n'
    '        # 3.5.338: this failure used to be swallowed here, so a dead store and a memory\n'
    '        # that does not work produced the same answer. Say it at warning level now.\n'
    '        logging.getLogger("omega.mem").warning(\n'
    '            "store write FAILED key=%s err=%s",\n'
    '            str(key or "")[:120], str(_KV.get("err") or "")[:160])\n'
    '    _sd_note("set", key, _ok)\n'
    '    return _ok\n',
    "kv-set",
)

s = swap(
    '    reply = _neon_sql("SELECT v FROM omega_kv WHERE k = $1", [key])\n'
    '    if not reply:\n'
    '        return ""\n'
    '    rows = reply.get("rows") or []\n'
    '    if not rows:\n'
    '        return ""\n'
    '    return str(rows[0].get("v") or "")\n',
    '    reply = _neon_sql("SELECT v FROM omega_kv WHERE k = $1", [key])\n'
    '    if not reply:\n'
    '        _sd_note("get", key, False)\n'
    '        return ""\n'
    '    rows = reply.get("rows") or []\n'
    '    _sd_note("get", key, True, len(rows))\n'
    '    if not rows:\n'
    '        return ""\n'
    '    return str(rows[0].get("v") or "")\n',
    "kv-get",
)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n',
    '        # 3.5.338: the store\'s verdict rides with the answer, so a failing store is\n'
    '        # measurable from outside without a session and without a probe key.\n'
    '        try:\n'
    '            if isinstance(resp, dict):\n'
    '                resp["store"] = _store_diag()\n'
    '        except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '            pass\n'
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n',
    "response-field",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.338 (store diagnostic)")
