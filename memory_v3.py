"""3.5.371: no identity at all means no shared memory key.

3.5.370 keyed memory per visitor. Its fallback for a request that carries neither a visitor
cookie nor a session id was the fixed string "anon", which is a key every such request would
share - the exact leak the key change was supposed to avoid. A request with no identity now
gets a key nobody else can guess, so it writes and reads only its own turns and never another
visitor's.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.371"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '    if not _s:\n'
    '        # No identity at all is still no memory: never fall back to a shared key.\n'
    '        _d = _re.sub(r"[^A-Za-z0-9_-]", "", str(sid or ""))[:40]\n'
    '        return _HIST_KEY + (("anon:" + _d) if _d else "anon")\n',
    '    if not _s:\n'
    '        # 3.5.371: a request with no identity must never share a key with another one.\n'
    '        # The session id is used when it is there; otherwise a fresh random token, so the\n'
    '        # turn is written somewhere only it can read, which is the same as no memory.\n'
    '        _d = _re.sub(r"[^A-Za-z0-9_-]", "", str(sid or ""))[:40]\n'
    '        if not _d:\n'
    '            try:\n'
    '                _d = "r" + hashlib.sha256(os.urandom(16)).hexdigest()[:24]\n'
    '            except Exception:  # noqa: BLE001\n'
    '                _d = "r" + str(_time.time()).replace(".", "")[:16]\n'
    '        return _HIST_KEY + "anon:" + _d\n',
    "no-shared-anon",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.371 (no shared anonymous memory key)")
