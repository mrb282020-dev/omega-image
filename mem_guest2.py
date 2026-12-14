"""3.5.336: a guest has a conversation too. (v2: local hashlib import)

Measured on 3.5.335, same session_id and no cookies: «اسمي عمر» then «اسمي إيه؟» answered
«لسه معنديش اسمك محفوظ». The cause is in the route, not the store: this line took the
identity from the session only, and both the restore (if not history and _me_sub) and the
save return early without one. The inner function already falls back to the visitor cookie;
this one never did.

Order of identity here: the session, then the visitor cookie the page already carries, then
the browser's own session id hashed. The last one is what makes Main's probe work with no
cookies at all: the same session_id is the same conversation, and a different one starts
clean. The stored key still carries the session id, so turns never cross conversations.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.336"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]\n',
    '    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]\n'
    '    # 3.5.336 (Main 11:22): a guest has a conversation too. Without this, both the\n'
    '    # restore and the save below return early for every signed-out visitor, which is\n'
    '    # exactly the visitor Main tested. Order: session, visitor cookie, hashed session id.\n'
    '    if not _me_sub:\n'
    '        try:\n'
    '            import hashlib as _hl336\n'
    '            _vid_g = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]\n'
    '            if _vid_g:\n'
    '                _me_sub = "v:" + _vid_g\n'
    '            else:\n'
    '                _sid_g = str(body.get("session_id") or "").strip()[:120]\n'
    '                if _sid_g:\n'
    '                    _me_sub = "s:" + _hl336.sha256(_sid_g.encode("utf-8")).hexdigest()[:24]\n'
    '        except Exception:  # noqa: BLE001 - no identity is simply no memory\n'
    '            pass\n',
    "guest-identity",
)

if s.count("_hl336.sha256") != 1:
    raise SystemExit("v2: local hashlib import missing")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.336")
