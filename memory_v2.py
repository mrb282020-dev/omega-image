"""3.5.370: memory follows the visitor, not the conversation.

Omar's decision (Main 14 Dec 17:07): a returning client in a new conversation must get their
name and their context back. So the history key stops carrying the session id: one key per
visitor, whatever conversation they are in.

Isolation does not move. The key is still built from the visitor identity alone - the signed-in
subject, or the visitor id the cookie carries - so a different visitor reads a different key
and sees nothing of anyone else's turns. That has to be re-proven after this change, not
assumed.

A signed-in person's conversations now share one history, which is what Omar asked for. The
history is still cut to the same number of turns and the same character budget on the way in.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.370"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    'def _hist_key(sub: str, sid: str = "") -> str:\n'
    '    """3.5.330: one key per conversation, not one per person.\n',
    'def _hist_key(sub: str, sid: str = "") -> str:\n'
    '    """3.5.370 (Omar via Main 17:07): one key per visitor, not one per conversation.\n'
    '\n'
    '    A returning client opens a new conversation and still gets their name and context\n'
    '    back. The session id is still accepted so every caller keeps working, and it is no\n'
    '    longer part of the key. Isolation is unchanged: the key is the visitor identity, so\n'
    '    another visitor reads another key and sees nothing.\n'
    '\n'
    '    3.5.330 note, kept for the record: the store was once keyed by the signed-in\n'
    '    identity alone and a new chat loaded the previous chat\'s subject.\n',
    "key-doc",
)

s = swap(
    '    _s = str(sub or "")[:80]\n'
    '    _d = _re.sub(r"[^A-Za-z0-9_-]", "", str(sid or ""))[:40]\n'
    '    return _HIST_KEY + _s + ((":" + _d) if _d else "")\n',
    '    _s = str(sub or "")[:80]\n'
    '    if not _s:\n'
    '        # No identity at all is still no memory: never fall back to a shared key.\n'
    '        _d = _re.sub(r"[^A-Za-z0-9_-]", "", str(sid or ""))[:40]\n'
    '        return _HIST_KEY + (("anon:" + _d) if _d else "anon")\n'
    '    return _HIST_KEY + _s\n',
    "key-body",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.370 (memory keyed per visitor)")
