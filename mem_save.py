"""3.5.351: the save reads the request's own body, and every turn reports its own save.

Measured on 3.5.350: conversation A's intro turn reported the right identity and sid, and A's
next turn asked for exactly A's key and found nothing. The save block at the end of the route
reads `body.get("message")` and `body.get("session_id")`, and there is no `body` in that scope:
the route's body is `_body0`, parsed at the door. So the message fell back to the turn dict,
which the canned intro path never fills, and the turn was skipped as "no message".

This patch reads `_body0`, and attaches the diagnostic again after the skip decision, so a
response says why its own turn was not written instead of leaving an empty object.
Applies after 3.5.350.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.351"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        try:\n'
    '            _smsg = str(_turn.get("msg") or body.get("message") or "")[:4000]\n'
    '        except Exception:  # noqa: BLE001 - a save never costs an answer\n'
    '            _smsg = str(_turn.get("msg") or "")\n',
    '        # 3.5.351: the body of THIS request. There is no `body` in this scope; it is\n'
    '        # `_body0`, parsed at the door, and reading the wrong name silently skipped\n'
    '        # every turn the turn dict had not filled yet.\n'
    '        try:\n'
    '            _smsg = str(_turn.get("msg") or _body0.get("message") or "")[:4000]\n'
    '        except Exception:  # noqa: BLE001 - a save never costs an answer\n'
    '            _smsg = str(_turn.get("msg") or "")\n',
    "smsg",
)

s = swap(
    '                _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n',
    '                _ssid = str(_turn.get("sid") or _body0.get("session_id") or "")[:120]\n',
    "ssid",
)

s = swap(
    '        if (_hsub and _smsg and isinstance(resp, dict) and resp.get("answer")\n'
    '                and not _turn.get("skip_save") and not _READY_PROBE.get()):\n',
    '        # 3.5.351: the response says why its own turn was or was not written.\n'
    '        try:\n'
    '            if isinstance(resp, dict):\n'
    '                resp["store"] = _store_diag()\n'
    '        except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '            pass\n'
    '        if (_hsub and _smsg and isinstance(resp, dict) and resp.get("answer")\n'
    '                and not _turn.get("skip_save") and not _READY_PROBE.get()):\n',
    "diag-after-decision",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.351 (save reads the request body)")
