"""3.5.513: the sign-in offer becomes a funnel - the tag rides on the link and the sign-in is counted.

Recut after the first cut failed the CI guard: three `except Exception: pass` blocks around the
counters were new swallows. The counters now log or report their failure instead of hiding it.
This file supersedes p_funnel513.py, which stays in the repo only because the web upload cannot
overwrite an existing name; the Dockerfile uses this one.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()


def one(old, new, what):
    global s
    n = s.count(old)
    assert n == 1, "%s: expected 1 occurrence, found %d" % (what, n)
    s = s.replace(old, new, 1)


# ---------------------------------------------------------------- 1. the cookie name
one('STATE_COOKIE = "omega_oauth_state"',
    'STATE_COOKIE = "omega_oauth_state"\n'
    '# 3.5.513 (Main 19:11): which of our lines sent a visitor to sign in. Short-lived, and the\n'
    '# only thing it carries is one of two known words.\n'
    '_SIGNIN_FROM_COOKIE = "omega_signin_from"',
    "the state cookie anchor")

# ---------------------------------------------------------------- 2. constants and counters
one('_ANON_REFUSE_KINDS = ("anon_pool", "anon_stretch")',
    '_ANON_REFUSE_KINDS = ("anon_pool", "anon_stretch")\n'
    '\n'
    '# 3.5.513 (Main 19:11): the funnel, not just the sentence. A guest refused for their own\n'
    '# allowance is offered the free sign-in, and until now nothing recorded whether they took\n'
    '# it, so the offer could not be judged. The tag rides on the link, the route keeps it in a\n'
    '# short cookie, and the callback counts the sign-in against it. The counts live in the\n'
    '# key-value store that already exists, so this needs no new table: one row per kind per day.\n'
    '_SIGNIN_TAGS = ("quota", "pool")\n'
    '_FUNNEL_KINDS = ("serve_quota", "serve_pool", "signin_quota", "signin_pool")\n'
    '\n'
    '\n'
    'def _funnel_note(kind: str, day=None) -> None:\n'
    '    """One count, atomically, in the store. Never raises: a counter must not break a turn."""\n'
    '    try:\n'
    '        _k = str(kind or "")\n'
    '        if _k not in _FUNNEL_KINDS:\n'
    '            return\n'
    '        _d = str(day or _tool_day())[:10]\n'
    '        _neon_sql("INSERT INTO omega_kv (k, v) VALUES ($1, \'1\') "\n'
    '                  "ON CONFLICT (k) DO UPDATE SET v = "\n'
    '                  "(COALESCE(NULLIF(omega_kv.v,\'\'),\'0\')::int + 1)::text, updated = now()",\n'
    '                  ["funnel:%s:%s" % (_k, _d)])\n'
    '    except Exception as exc:  # noqa: BLE001 - a counter never costs an answer\n'
    '        logging.getLogger("omega.funnel").debug("funnel note failed: %r", exc)\n'
    '\n'
    '\n'
    'def _funnel_read(day=None) -> dict:\n'
    '    """The four numbers for one day: line serves, and sign-ins that carried the tag."""\n'
    '    _d = str(day or _tool_day())[:10]\n'
    '    out = {"day": _d}\n'
    '    for _k in _FUNNEL_KINDS:\n'
    '        out[_k] = None\n'
    '    try:\n'
    '        r = _neon_sql("SELECT k, v FROM omega_kv WHERE k LIKE $1", ["funnel:%:" + _d])\n'
    '        for row in (r or {}).get("rows") or []:\n'
    '            _parts = str(row.get("k") or "").split(":")\n'
    '            if len(_parts) == 3 and _parts[1] in out:\n'
    '                out[_parts[1]] = int(row.get("v") or 0)\n'
    '    except Exception as exc:  # noqa: BLE001 - the block says it could not read\n'
    '        out["error"] = str(exc)[:80]\n'
    '    return out',
    "the refuse-kinds anchor")

# ---------------------------------------------------------------- 3. the two links carry the tag
for name, tag in (("_ANON_QUOTA_MSG", "quota"), ("_ANON_SIGNIN_LINE", "pool")):
    _at = s.index(name + " = (")
    _link = "[سجّل بجوجل](/auth/google)"
    _i = s.index(_link, _at)
    assert _i - _at < 400, "%s: the link is not inside this constant" % name
    s = s[: _i] + "[سجّل بجوجل](/auth/google?from=%s)" % tag + s[_i + len(_link):]

# ---------------------------------------------------------------- 4. count the serve
one('''    try:
        k = str(_MODEL_REFUSE.get("kind") or "client")
    except Exception:  # noqa: BLE001
        k = "client"
    return _refuse_line_for(k)''',
    '''    try:
        k = str(_MODEL_REFUSE.get("kind") or "client")
    except Exception:  # noqa: BLE001
        k = "client"
    _line = _refuse_line_for(k)
    # 3.5.513: count the serve, so the funnel has a denominator. Only here - the read-only
    # check calls _refuse_line_for directly and must never move these numbers. No guard is
    # needed here: _funnel_note handles its own failures and never raises.
    if k == "anon_visitor":
        _funnel_note("serve_quota")
    elif k in _ANON_REFUSE_KINDS and _line == _ANON_SIGNIN_LINE:
        _funnel_note("serve_pool")
    return _line''',
    "the model refuse line")

# ---------------------------------------------------------------- 5. the route keeps the tag
one('    state = secrets.token_urlsafe(24)',
    '    # 3.5.513: which line sent them here. Anything that is not one of our two words is\n'
    '    # ignored and never stored, so a crafted link cannot invent a funnel source.\n'
    '    _from = str(request.query_params.get("from") or "").strip().lower()[:16]\n'
    '    state = secrets.token_urlsafe(24)',
    "the state token anchor")

one('    resp.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, samesite="lax", secure=True)',
    '    resp.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, samesite="lax", secure=True)\n'
    '    if _from in _SIGNIN_TAGS:\n'
    '        resp.set_cookie(_SIGNIN_FROM_COOKIE, _from, max_age=600, httponly=True,\n'
    '                        samesite="lax", secure=True)',
    "the state cookie write")

# ---------------------------------------------------------------- 6. the callback counts it
one('''    user = {"sub": sub, "email": email, "name": str(info.get("name") or ""),
            "picture": str(info.get("picture") or "")}''',
    '''    user = {"sub": sub, "email": email, "name": str(info.get("name") or ""),
            "picture": str(info.get("picture") or "")}
    # 3.5.513: the offer that brought them here, if any. Counted once, on the sign-in itself.
    _tag = str(request.cookies.get(_SIGNIN_FROM_COOKIE) or "").strip().lower()
    if _tag not in _SIGNIN_TAGS:
        _tag = ""''',
    "the user dict in the callback")

one('''        logging.getLogger("omega.auth").info(
            "app sign-in code issued for %s*** (ttl %ds)", user["email"][:2], _API_CODE_TTL)''',
    '''        logging.getLogger("omega.auth").info(
            "app sign-in code issued for %s*** (ttl %ds)", user["email"][:2], _API_CODE_TTL)
        if _tag:
            _funnel_note("signin_" + _tag)
            logging.getLogger("omega.auth").info("signin ok from=%s", _tag)''',
    "the app sign-in log line")

one('''        resp.delete_cookie(STATE_COOKIE)
        resp.delete_cookie(APP_COOKIE)
        resp.delete_cookie(NEXT_COOKIE)
        return resp''',
    '''        resp.delete_cookie(STATE_COOKIE)
        resp.delete_cookie(APP_COOKIE)
        resp.delete_cookie(NEXT_COOKIE)
        resp.delete_cookie(_SIGNIN_FROM_COOKIE)
        return resp''',
    "the app-path cookie cleanup")

one('''    resp = RedirectResponse(_next, status_code=302)
    resp.set_cookie(SESSION_COOKIE, _make_session(cfg, user), max_age=SESSION_SECONDS,
                    httponly=True, samesite="lax", secure=True)
    resp.delete_cookie(STATE_COOKIE)
    resp.delete_cookie(NEXT_COOKIE)
    return resp''',
    '''    resp = RedirectResponse(_next, status_code=302)
    resp.set_cookie(SESSION_COOKIE, _make_session(cfg, user), max_age=SESSION_SECONDS,
                    httponly=True, samesite="lax", secure=True)
    resp.delete_cookie(STATE_COOKIE)
    resp.delete_cookie(NEXT_COOKIE)
    resp.delete_cookie(_SIGNIN_FROM_COOKIE)
    if _tag:
        _funnel_note("signin_" + _tag)
        logging.getLogger("omega.auth").info("signin ok from=%s", _tag)
    return resp''',
    "the web-path session write")

# ---------------------------------------------------------------- 7. a way to read it
one('@app.get("/selftest/attr")',
    '''@app.get("/selftest/funnel")
def selftest_funnel(request: Request):
    """3.5.513 (Main 19:11): the funnel for the two sign-in offers, one day at a time.

    serve_quota is how many times the guest's own-allowance line was served, signin_quota how
    many sign-ins followed a link that carried that tag. Same pair for the shared-pool line.
    Counts only: no identity, no message text, no address.
    """
    if not _probe_ok(request):
        return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
    _day = str(request.query_params.get("day") or "")[:10]
    out = _funnel_read(_day or None)
    out["ok"] = True
    out["version"] = VERSION
    return JSONResponse(out, headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/selftest/attr")''',
    "the attr endpoint anchor")

# ---------------------------------------------------------------- 8. version
assert s.count('VERSION = "3.5.512"') == 1
s = s.replace('VERSION = "3.5.512"', 'VERSION = "3.5.513"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
