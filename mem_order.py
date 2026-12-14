"""3.5.350: the writer prefers this request's own identity over the turn dict.

Measured on 3.5.349 with the door fix: conversation A's first turn reported the right identity
and sid, conversation B reported its own key, and A's second turn asked for
chat:s:1a44aa3f6113ac24fed30d62:convA-... and found nothing. So A's first turn was written
under a key that is not A's.

The writer took the identity and the sid from `_turn` first and only fell back to the request.
`_turn` is a context variable that can still hold the previous request's values, which is the
cross-write Main described at 13:26. The request scope is built at the door for this request
only, so it goes first, and the turn dict is the fallback.
Applies after 3.5.349.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.350"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        _ctx_sub, _ctx_sid = ("", "")\n',
    '        # 3.5.350 (Main 13:26): this request\'s own identity first. The turn dict can\n'
    '        # still carry the previous request\'s values, and that is how a turn was written\n'
    '        # under another conversation\'s key.\n'
    '        _hsub = str((request.scope or {}).get("omega_sub") or "")\n'
    '        _ctx_sub, _ctx_sid = ("", "")\n'
    '        if not _hsub:\n'
    '            _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n',
    "sub-order",
)

s = swap(
    '        try:\n'
    '            _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _ssid = str(_turn.get("sid") or "")\n',
    '        try:\n'
    '            _ssid = str((request.scope or {}).get("omega_sid") or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _ssid = ""\n'
    '        if not _ssid:\n'
    '            try:\n'
    '                _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n'
    '            except Exception:  # noqa: BLE001\n'
    '                _ssid = ""\n',
    "sid-order",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.350 (request identity first)")
