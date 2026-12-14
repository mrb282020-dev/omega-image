p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]'''
new = '''    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]
    # 3.5.304 (Main 02:56): a visitor with no account keeps their memory too. The chat already
    # mints a first-party visitor id and stores 40 turns against it; memory was keyed on the
    # signed-in subject only, so «افتكر إن…» from the app was answered with «لسه معنديش» and
    # nothing was saved. The same id now owns the facts, and one device's facts never load into
    # another's, because the id travels in that browser's own cookie.
    if not _me_sub:
        try:
            _vid = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            if _vid:
                _me_sub = "v:" + _vid
        except Exception:  # noqa: BLE001 - no id is still a usable turn
            _me_sub = ""'''
assert s.count(old) == 1, 'anchor me_sub'
s = s.replace(old, new, 1)

old = '''    cid = ""
    try:
        cid = str((_read_session(request) or {}).get("sub") or "")[:120]
    except Exception:  # noqa: BLE001
        cid = ""
    if not cid:
        return None'''
new = '''    cid = ""
    try:
        cid = str((_read_session(request) or {}).get("sub") or "")[:120]
    except Exception:  # noqa: BLE001
        cid = ""
    if not cid:
        # 3.5.304: the visitor's own id is an identity for memory, the same one history uses.
        try:
            _vid2 = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            if _vid2:
                cid = "v:" + _vid2
        except Exception:  # noqa: BLE001
            cid = ""
    if not cid:
        return None'''
assert s.count(old) == 1, 'anchor remember cid'
s = s.replace(old, new, 1)

n = s.count('3.5.303')
if n:
    s = s.replace('3.5.303', '3.5.304')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('visitor memory added, version bumped:', n)
