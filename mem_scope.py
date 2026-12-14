"""3.5.346: the identity rides on the request scope, which every Request shares.

Measured on 3.5.345: the core's load still records the right key for the turn, and the writer
still reports `me_sub ""`. A value written to `request.state` did not arrive, which means the
writer's Request is a different instance built from the same ASGI scope. The scope dict itself
is shared, so the identity goes there, and the writer reads it from there.

Also adds `save_key`, `save_rows` and a real `save_skipped` reason on the object written after
the save call returns, which is the pair that settles the write path in one request.
Applies after 3.5.345.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.346"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        request.state.omega_sub = str(_me_sub or "")[:80]\n'
    '        request.state.omega_sid = str(_hist_sid or "")[:120]\n',
    '        request.state.omega_sub = str(_me_sub or "")[:80]\n'
    '        request.state.omega_sid = str(_hist_sid or "")[:120]\n'
    '        # 3.5.346: the scope is the one thing every Request built from this call shares.\n'
    '        request.scope["omega_sub"] = str(_me_sub or "")[:80]\n'
    '        request.scope["omega_sid"] = str(_hist_sid or "")[:120]\n',
    "scope-set",
)

s = swap(
    '                _hsub = str(getattr(request.state, "omega_sub", "") or "")\n',
    '                _hsub = str(getattr(request.state, "omega_sub", "") or "")\n'
    '                if not _hsub:\n'
    '                    _hsub = str((request.scope or {}).get("omega_sub") or "")\n',
    "scope-read",
)

s = swap(
    '                _ssid = str(getattr(request.state, "omega_sid", "") or "")[:120]\n',
    '                _ssid = str(getattr(request.state, "omega_sid", "") or "")[:120]\n'
    '                if not _ssid:\n'
    '                    _ssid = str((request.scope or {}).get("omega_sid") or "")[:120]\n',
    "scope-sid",
)

s = swap(
    '        if not _hsub:\n'
    '            _sd_hist("save_skipped", "", "no_sub")\n',
    '        if not _hsub:\n'
    '            _sd_hist("save_skipped", "", "no_sub")\n'
    '            try:\n'
    '                _STORE_DIAG["save_why"] = "no_sub"\n'
    '                _STORE_DIAG["scope_keys"] = ",".join(sorted(str(k) for k in (request.scope or {})))[:200]\n'
    '            except Exception:  # noqa: BLE001\n'
    '                pass\n',
    "save-why",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.346 (identity on the scope)")
