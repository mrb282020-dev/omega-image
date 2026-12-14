"""3.5.349: the request's own identity, computed at the door.

Main 13:26: a fresh conversation (m347) reported hist.load_key of an earlier session (leak-A),
so the identity and the session id used by the save path are not this request's. And the
per-turn diagnostic is still not fresh, which is the same fault seen from the other side.

Both are fixed at the one place every answer path passes through: the top of the route. Before
any branch can answer, the turn's diagnostic is replaced and this request's own identity and
session id are computed from the session, the visitor cookie, or a hash of the session id, and
written on the request scope. The writer reads that scope, so an instant answer and a model
answer write under the same key.
Applies after 3.5.348.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.349"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '    _t0 = _time.time()\n'
    '    try:\n'
    '        _MODEL_REFUSE["kind"] = ""   # 3.4.939: this turn\'s refusal only, never the last one\'s\n',
    '    _t0 = _time.time()\n'
    '    # 3.5.349 (Main 13:26): this turn\'s own identity, computed before any branch can\n'
    '    # answer, so an instant answer and a model answer write under the same key, and no\n'
    '    # response can ever report another request\'s key.\n'
    '    try:\n'
    '        _body0 = await request.json()\n'
    '    except Exception:  # noqa: BLE001\n'
    '        _body0 = {}\n'
    '    if not isinstance(_body0, dict):\n'
    '        _body0 = {}\n'
    '    try:\n'
    '        _sd_begin_turn(request, _read_session(request) or {})\n'
    '        _sid0 = str(_body0.get("session_id") or "").strip()[:120]\n'
    '        _sub0 = str(getattr(request.state, "omega_sub", "") or "")\n'
    '        if not _sub0:\n'
    '            _vid0b = ""\n'
    '            try:\n'
    '                _vid0b = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]\n'
    '            except Exception:  # noqa: BLE001\n'
    '                _vid0b = ""\n'
    '            if _vid0b:\n'
    '                _sub0 = "v:" + _vid0b\n'
    '            elif _sid0:\n'
    '                _sub0 = "s:" + hashlib.sha256(_sid0.encode("utf-8")).hexdigest()[:24]\n'
    '        request.scope["omega_sub"] = str(_sub0 or "")[:80]\n'
    '        request.scope["omega_sid"] = str(_sid0 or "")[:120]\n'
    '        _STORE_DIAG["me_sub"] = str(_sub0 or "")[:80]\n'
    '        _STORE_DIAG["sid"] = str(_sid0 or "")[:120]\n'
    '    except Exception:  # noqa: BLE001 - identity never blocks an answer\n'
    '        pass\n'
    '    try:\n'
    '        _MODEL_REFUSE["kind"] = ""   # 3.4.939: this turn\'s refusal only, never the last one\'s\n',
    "route-door",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.349 (identity at the door)")
