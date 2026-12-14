"""3.5.344: the save gate reads the identity the core actually resolved.

Measured on 3.5.343, no cookies, one session_id (probe-343-n1):
  turn 1 store: me_sub "", sid ""; turn 2 store: me_sub "", sid "probe-343-n1",
  load_key "chat:s:f672ee1f65b54c78a0b9bd26:probe-343-n1", save_skipped "no_sub".
So the core builds the guest identity correctly (the load key proves it) and the wrapper that
writes the turn still sees nothing: `_turn` in the wrapper is not the dict the core filled, and
`body` is not in scope there, so the 3.5.342 fallback raised and was swallowed.

This patch hands the identity from the core to the wrapper through a context variable, which
follows the request, and resets the per-turn diagnostic at the start of every turn so one turn
never reports another turn's store keys. Applies after 3.5.343.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.344"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '_STORE_DIAG = {"ops": 0, "fails": 0, "last_key": "", "last_err": "", "set_ok": None,\n'
    '               "get_rows": -1, "hist_key": "", "hist": {}}\n',
    '_STORE_DIAG = {"ops": 0, "fails": 0, "last_key": "", "last_err": "", "set_ok": None,\n'
    '               "get_rows": -1, "hist_key": "", "hist": {}}\n'
    '# 3.5.344: the identity and the sid this request resolved, carried from the core to the\n'
    '# writer. A plain dict would be shared by concurrent turns; a context variable follows the\n'
    '# request, which is exactly what the save gate needs.\n'
    '_HIST_CTX = _ctxvars.ContextVar("omega_hist_ctx", default=("", ""))\n',
    "ctx-var",
)

s = swap(
    '    _sess = _read_session(request) or {}\n'
    '    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]\n',
    '    _sess = _read_session(request) or {}\n'
    '    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]\n'
    '    # 3.5.344: one turn reports one turn. The diagnostic used to carry the previous\n'
    '    # request\'s keys, which is why a load key from a readiness probe appeared here.\n'
    '    try:\n'
    '        _STORE_DIAG.clear()\n'
    '        _STORE_DIAG.update({"ops": 0, "fails": 0, "last_key": "", "last_err": "",\n'
    '                            "set_ok": None, "get_rows": -1, "hist_key": "", "hist": {}})\n'
    '    except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '        pass\n',
    "diag-reset",
)

s = swap(
    '    _hist_sid = str(body.get("session_id") or "").strip()[:120]\n',
    '    _hist_sid = str(body.get("session_id") or "").strip()[:120]\n'
    '    # 3.5.344: the identity the restore and the write must both use, carried to the writer.\n'
    '    try:\n'
    '        _HIST_CTX.set((str(_me_sub or ""), _hist_sid))\n'
    '    except Exception:  # noqa: BLE001\n'
    '        pass\n',
    "ctx-set",
)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        # 3.5.342: the identity the route would have built for this guest, so a path that\n',
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        _ctx_sub, _ctx_sid = ("", "")\n'
    '        if not _hsub:\n'
    '            # 3.5.344: the core resolved it for this request; read it from there.\n'
    '            try:\n'
    '                _ctx_sub, _ctx_sid = _HIST_CTX.get()\n'
    '                _hsub = str(_ctx_sub or "")\n'
    '            except Exception:  # noqa: BLE001 - no identity is simply no memory\n'
    '                pass\n'
    '        # 3.5.342: the identity the route would have built for this guest, so a path that\n',
    "ctx-read",
)

s = swap(
    '        try:\n'
    '            _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _ssid = str(_turn.get("sid") or "")\n',
    '        try:\n'
    '            _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _ssid = str(_turn.get("sid") or "")\n'
    '        if not _ssid:\n'
    '            _ssid = str(_ctx_sid or "")[:120]\n',
    "sid-read",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.344 (identity carried to the writer)")
