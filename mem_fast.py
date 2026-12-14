"""3.5.341: every path that answers a turn writes it.

Measured on 3.5.340, no cookies, one session_id: turn 1 «اسمي عمر وعندي امتحان فيزياء
٢٠ ديسمبر» answered «أهلاً يا عمر.» with `hist: {}` — no load, no save call, no save skip —
and turn 2 asked for the right key (`chat:s:bffc64091b55c5e19038b94f:probe-340-k1`) and
found nothing. The store answered every call (`neon_ok: true`, `fails: 0`, `set_ok: true`).

So the transcript was never written. The save gate at the end of the route read the message
and the session only from the turn dict, which is filled late in the core, and it wrote
silently nothing when either was missing. This patch:
  * falls back to the request's own message and session id, so a path that answers before the
    turn dict is filled still writes its turn;
  * records why a save was skipped in the diagnostic field (`save_skipped`), so the next
    measurement names the gate instead of leaving an empty object.
Applies after 3.5.340.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.341"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        if (_hsub and _turn.get("msg") and isinstance(resp, dict) and resp.get("answer")\n'
    '                and not _turn.get("skip_save") and not _READY_PROBE.get()):\n'
    '            _hist_save(_hsub, list(_turn.get("history") or []) + [\n'
    '                {"role": "me", "text": _turn["msg"]},\n'
    '                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],\n'
    '                str(_turn.get("sid") or ""))\n',
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        # 3.5.341 (Main 12:09): every path that answers a turn must write it. The message\n'
    '        # and the session used to come only from the turn dict, which the core fills late,\n'
    '        # so a path that answered before that wrote nothing and said nothing. Read them from\n'
    '        # the request as well, and record why a save was skipped.\n'
    '        try:\n'
    '            _smsg = str(_turn.get("msg") or body.get("message") or "")[:4000]\n'
    '        except Exception:  # noqa: BLE001 - a save never costs an answer\n'
    '            _smsg = str(_turn.get("msg") or "")\n'
    '        try:\n'
    '            _ssid = str(_turn.get("sid") or body.get("session_id") or "")[:120]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _ssid = str(_turn.get("sid") or "")\n'
    '        if not _hsub:\n'
    '            _sd_hist("save_skipped", "no_sub")\n'
    '        elif not _smsg:\n'
    '            _sd_hist("save_skipped", "no_msg")\n'
    '        elif _turn.get("skip_save"):\n'
    '            _sd_hist("save_skipped", "skip_save")\n'
    '        elif not (isinstance(resp, dict) and resp.get("answer")):\n'
    '            _sd_hist("save_skipped", "no_answer")\n'
    '        if (_hsub and _smsg and isinstance(resp, dict) and resp.get("answer")\n'
    '                and not _turn.get("skip_save") and not _READY_PROBE.get()):\n'
    '            _hist_save(_hsub, list(_turn.get("history") or []) + [\n'
    '                {"role": "me", "text": _smsg},\n'
    '                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],\n'
    '                _ssid)\n',
    "save-gate",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.341 (save on every answering path)")
