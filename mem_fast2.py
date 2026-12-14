"""3.5.342: the save gate names its reason, and never loses the identity.

Measured on 3.5.341: the skip note now records, but the reason landed in the key field, so
the object read `save_skipped: ""`. This fixes the argument order and adds the last piece:
when the turn dict never carried an identity, the gate builds the same guest identity the
route builds, so a fast path still writes under the key the next turn reads.
Applies after 3.5.341.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.342"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

for _why in ("no_sub", "no_msg", "skip_save", "no_answer"):
    _a = '_sd_hist("save_skipped", "%s")' % _why
    if s.count(_a) < 1:
        raise SystemExit("reason %s missing" % _why)
    s = s.replace(_a, '_sd_hist("save_skipped", "", "%s")' % _why)

s = swap(
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        # 3.5.341 (Main 12:09): every path that answers a turn must write it. The message\n',
    '        _hsub = str(_turn.get("sub") or _turn.get("me_sub") or "")\n'
    '        # 3.5.342: the identity the route would have built for this guest, so a path that\n'
    '        # answered before the turn dict was filled still writes under the key turn 2 reads.\n'
    '        if not _hsub:\n'
    '            try:\n'
    '                _sid_h = str(body.get("session_id") or "").strip()[:120]\n'
    '                if _sid_h:\n'
    '                    _hsub = "s:" + hashlib.sha256(_sid_h.encode("utf-8")).hexdigest()[:24]\n'
    '            except Exception:  # noqa: BLE001 - no identity is simply no memory\n'
    '                pass\n'
    '        # 3.5.341 (Main 12:09): every path that answers a turn must write it. The message\n',
    "sub-fallback",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.342 (save reason + identity fallback)")
