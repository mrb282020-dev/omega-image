"""3.5.343: the turn reports its own identity, its own sid, and its own save.

Main 12:21: on one conversation turn 1's load key read chat:v:<visitor>:s341 while the request
sent session id dbg341, and turn 2's visitor id differed again. Either the diagnostic object is
global or stale rather than per-turn, or the identity and the sid come from somewhere other than
this request. Both are settled by three fields reported from the turn itself: the resolved
_me_sub, the resolved sid, and the save call's own result.

The diagnostic used to be attached before the save ran, so `save_ok` and `save_skipped` in a
response described the previous turn. It is attached again after the save now, so each response
carries its own turn. Applies after 3.5.342.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.343"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        "hist": dict(_STORE_DIAG.get("hist") or {}),\n',
    '        "hist": dict(_STORE_DIAG.get("hist") or {}),\n'
    '        "me_sub": str(_STORE_DIAG.get("me_sub") or "")[:80],\n'
    '        "sid": str(_STORE_DIAG.get("sid") or "")[:120],\n',
    "diag-fields",
)

s = swap(
    '            _hist_save(_hsub, list(_turn.get("history") or []) + [\n'
    '                {"role": "me", "text": _smsg},\n'
    '                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],\n'
    '                _ssid)\n',
    '            _hist_save(_hsub, list(_turn.get("history") or []) + [\n'
    '                {"role": "me", "text": _smsg},\n'
    '                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],\n'
    '                _ssid)\n'
    '            # 3.5.343: this turn\'s own identity, sid and save result, attached after the\n'
    '            # save so the response describes this turn and not the one before it.\n'
    '            try:\n'
    '                _STORE_DIAG["me_sub"] = str(_hsub or "")[:80]\n'
    '                _STORE_DIAG["sid"] = str(_ssid or "")[:120]\n'
    '                if isinstance(resp, dict):\n'
    '                    resp["store"] = _store_diag()\n'
    '            except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '                pass\n',
    "diag-after-save",
)

s = swap(
    '        elif not (isinstance(resp, dict) and resp.get("answer")):\n'
    '            _sd_hist("save_skipped", "", "no_answer")\n',
    '        elif not (isinstance(resp, dict) and resp.get("answer")):\n'
    '            _sd_hist("save_skipped", "", "no_answer")\n'
    '        # 3.5.343: the identity and the sid this turn actually resolved, recorded even when\n'
    '        # no save runs, so a key that does not match the request is visible immediately.\n'
    '        try:\n'
    '            _STORE_DIAG["me_sub"] = str(_hsub or "")[:80]\n'
    '            _STORE_DIAG["sid"] = str(_ssid or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n',
    "diag-ident",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.343 (per-turn identity, sid and save)")
