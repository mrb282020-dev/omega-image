"""3.5.347: fail closed on memory.

Main 13:13: four probes with header x-omega-test and session_id test-markers got Omar's own
memory back («يا عمر، ربنا يوفقك في امتحان الفيزياء»), where 3.5.322 was impersonal. A memory
that leaks is worse than no memory, so this build closes every path that can put one person's
turns or facts into another person's reply:

  * the transcript is restored only when this request has BOTH an identity and its own session
    id, so a turn can never load a bucket that is not this conversation;
  * the stored facts are read only under the same condition;
  * a request that carries the probe header or a test session id gets no personal memory at
    all, so the test identity is impersonal by construction.

Nothing here makes memory work; it makes it stop leaking. Applies after 3.5.346.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.347"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '    if not history and _me_sub:\n'
    '        try:\n'
    '            history = _hist_load(_me_sub, _hist_sid)\n',
    '    # 3.5.347: a conversation, not a person. No session id means no conversation, so\n'
    '    # nothing is restored: one visitor\'s turns can never arrive in another\'s reply.\n'
    '    try:\n'
    '        _mem_test_req = bool(str(request.headers.get("x-omega-test") or "").strip())\n'
    '    except Exception:  # noqa: BLE001\n'
    '        _mem_test_req = False\n'
    '    if _mem_test_req or str(_hist_sid or "").startswith(ANON_TEST_PREFIX):\n'
    '        history = []\n'
    '        _me_sub = ""\n'
    '        try:\n'
    '            _sd_hist("save_skipped", "", "test_identity")\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n'
    '    if not history and _me_sub and _hist_sid:\n'
    '        try:\n'
    '            history = _hist_load(_me_sub, _hist_sid)\n',
    "restore-lock",
)

s = swap(
    '        _facts0 = _mem_load(_me_sub) if _me_sub else []\n',
    '        _facts0 = _mem_load(_me_sub) if (_me_sub and _hist_sid) else []\n',
    "facts-lock",
)

s = swap(
    '    if not sub:\n'
    '        _sd_hist("save_skipped", "", "no_sub")\n'
    '        return\n'
    '    _sd_hist("save_called")\n',
    '    if not sub:\n'
    '        _sd_hist("save_skipped", "", "no_sub")\n'
    '        return\n'
    '    if not str(sid or "").strip():\n'
    '        # 3.5.347: a turn with no conversation id is not written anywhere.\n'
    '        _sd_hist("save_skipped", "", "no_sid")\n'
    '        return\n'
    '    _sd_hist("save_called")\n',
    "save-lock",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.347 (memory fails closed)")
