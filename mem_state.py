"""3.5.345: the identity rides on the request, not on a context variable.

Measured on 3.5.344: turn 2's own load key is right (`chat:s:8863c57c415cc2e93a9b80ad:probe-344-p1`)
and the writer still reports `me_sub ""`, so the context variable set inside the answer core does
not reach the writer: the core runs in its own task, and a task copies the context at creation,
so a value set inside it never comes back. The request object is shared by both, so it is the
carrier that cannot lose the value.

This patch writes the resolved identity and sid onto `request.state` in the core and reads them
in the writer, and keeps the per-turn diagnostic reset for every handler that starts a turn.
Applies after 3.5.344.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.345"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '_HIST_CTX = _ctxvars.ContextVar("omega_hist_ctx", default=("", ""))\n',
    '_HIST_CTX = _ctxvars.ContextVar("omega_hist_ctx", default=("", ""))\n'
    '\n'
    '\n'
    'def _sd_begin_turn(request, sess=None):\n'
    '    """3.5.345: one turn reports one turn, and its identity lives on the request."""\n'
    '    try:\n'
    '        _STORE_DIAG.clear()\n'
    '        _STORE_DIAG.update({"ops": 0, "fails": 0, "last_key": "", "last_err": "",\n'
    '                            "set_ok": None, "get_rows": -1, "hist_key": "", "hist": {}})\n'
    '    except Exception:  # noqa: BLE001\n'
    '        pass\n'
    '    try:\n'
    '        _sv = sess if isinstance(sess, dict) else {}\n'
    '        request.state.omega_sub = str(_sv.get("sub") or _sv.get("email") or "")[:80]\n'
    '    except Exception:  # noqa: BLE001 - no identity is simply no memory\n'
    '        pass\n',
    "begin-turn",
)

s = swap(
    '        _HIST_CTX.set((str(_me_sub or ""), _hist_sid))\n',
    '        _HIST_CTX.set((str(_me_sub or ""), _hist_sid))\n'
    '        request.state.omega_sub = str(_me_sub or "")[:80]\n'
    '        request.state.omega_sid = str(_hist_sid or "")[:120]\n',
    "state-set",
)

# every handler that starts a turn resets the diagnostic and seeds the request state.
# The anchor is a line of its own at four spaces: the same text appears indented deeper
# inside other blocks, and inserting there breaks the file.
_anchor = re.compile(r"(?m)^    _sess = _read_session\(request\) or \{\}$")
_hits = len(_anchor.findall(s))
if _hits < 1:
    raise SystemExit("no handler anchor")
s = _anchor.sub(
    "    _sess = _read_session(request) or {}\n"
    "    try:\n"
    "        _sd_begin_turn(request, _sess)\n"
    "    except Exception:  # noqa: BLE001\n"
    "        pass",
    s,
)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        _ctx_sub, _ctx_sid = ("", "")\n',
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        _ctx_sub, _ctx_sid = ("", "")\n'
    '        if not _hsub:\n'
    '            # 3.5.345: the core resolved it on this request; the request is shared.\n'
    '            try:\n'
    '                _hsub = str(getattr(request.state, "omega_sub", "") or "")\n'
    '            except Exception:  # noqa: BLE001\n'
    '                pass\n',
    "state-read",
)

s = swap(
    '        if not _ssid:\n'
    '            _ssid = str(_ctx_sid or "")[:120]\n',
    '        if not _ssid:\n'
    '            _ssid = str(_ctx_sid or "")[:120]\n'
    '        if not _ssid:\n'
    '            try:\n'
    '                _ssid = str(getattr(request.state, "omega_sid", "") or "")[:120]\n'
    '            except Exception:  # noqa: BLE001\n'
    '                pass\n',
    "state-sid",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.345 (identity on request.state)")
