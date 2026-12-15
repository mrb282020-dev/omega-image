"""3.5.410: OMEGA accepts a trusted service caller (the OMEGA LIFE backend).

Two small changes, both keyed on OMEGA_LIFE_SHARED_KEY, which is set in Render's
environment. With no value set the build behaves exactly as it did before.

1. The spend-door gate: /api/webchat is refused unless the Origin is the site's own.
   A service calls server-side and sends no Origin, so a keyed caller passes the gate
   on the key instead. The key is checked with compare_digest, same as the TTS one.
2. The turn identity: a keyed caller is "service:life", its own quota bucket, so its
   turns are never counted against an anonymous visitor's per-address ceiling.
"""
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
src = open(API, encoding="utf-8").read()
orig = src

_ALREADY = "_life_key_ok" in src

HELPER = '''

def _life_key_ok(request) -> bool:
    """3.5.410/3.5.416: is this the OMEGA LIFE backend, presenting the shared service key?

    Two shapes are accepted because the client already existed: the explicit
    x-omega-life-key header, and an ordinary "Authorization: Bearer <key>", which is what
    the OMEGA LIFE backend sends. Both are compared in constant time against the value in
    OMEGA_LIFE_SHARED_KEY; with no value set neither shape is accepted.
    """
    try:
        _env = str(os.environ.get("OMEGA_LIFE_SHARED_KEY") or "").strip()
        if not _env:
            return False
        _cands = []
        _hdr = str(request.headers.get("x-omega-life-key") or "").strip()
        if _hdr:
            _cands.append(_hdr)
        _auth = str(request.headers.get("authorization") or "").strip()
        if _auth[:7].lower() == "bearer ":
            _cands.append(_auth[7:].strip())
        for _c in _cands:
            if _c and _hmac.compare_digest(_env, _c):
                return True
        return False
    except Exception:  # noqa: BLE001 - a broken check is simply not a keyed caller
        return False
'''

if _ALREADY:
    print("functional part already applied; stamping the version only")

# 1. helper, filed just above the spend-door gate
if not _ALREADY:
    anchor = "def _door_origin_ok(request):"
    assert src.count(anchor) == 1, "door origin anchor moved"
    src = src.replace(anchor, HELPER.strip("\n") + "\n\n\n" + anchor, 1)

# 2. the gate itself: a keyed caller passes without an Origin
gate = """    if _pth not in _DOOR_PATHS:
        return await call_next(request)
    _ok, _why = _door_origin_ok(request)"""
if not _ALREADY:
    assert src.count(gate) == 1, "gate anchor moved"
    src = src.replace(gate, """    if _pth not in _DOOR_PATHS:
        return await call_next(request)
    if _life_key_ok(request):
        # 3.5.410: a trusted service sends no Origin; the key is what it presents.
        return await call_next(request)
    _ok, _why = _door_origin_ok(request)""", 1)

# 3. the turn identity
ident = """    _me_sub = str((_read_session(request) or {}).get("sub") or "")
    if not _me_sub:
        try:
            _vid0 = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            if _vid0:
                _me_sub = "v:" + _vid0
        except Exception:  # noqa: BLE001 - no id is still a usable turn
            _me_sub = \"\""""
if not _ALREADY:
    assert src.count(ident) == 1, "identity anchor moved"
    src = src.replace(ident, ident + """
    if _life_key_ok(request):
        # 3.5.410: the trusted service is its own identity and its own quota bucket.
        _me_sub = "service:life\"""", 1)

ver = os.environ.get("OMEGA_PATCH_VERSION", "").strip()
if ver:
    src, n = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "%s"' % ver, src, count=1, flags=re.M)
    if not n:
        raise SystemExit("VERSION line not found; refusing to build an unstamped image")

open(API, "w", encoding="utf-8").write(src)
print("patched", len(src) - len(orig), "bytes; version", ver or "(unchanged)")
