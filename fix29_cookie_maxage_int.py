#!/usr/bin/env python3
"""fix29: the visitor cookie survives the turn on any conformant client.

Live 3.5.399 sends:

    set-cookie: omega_visitor=...; HttpOnly; Max-Age=21600.0; Path=/; SameSite=lax; Secure

RFC 6265 allows digits only in Max-Age, so a strict client drops the cookie outright and the
visitor's memory dies between turns. libcurl drops it, which is every non-browser client; some
webviews and in-app browsers behave the same way. `ANON_TURN_WINDOW` is a float and Starlette
renders max_age as-is, so the header carried a decimal point.

The fix is `int()` at the call site and an int constant. The rest of the header is audited in the
README: HttpOnly, SameSite=lax, Secure, Path=/ and no Domain are all correct, and every other
cookie in the tree already passes an int.
"""
import os
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix29_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:
        pass
    print("fix29 FAILED: %s" % msg)
    sys.exit(1)


if "_COOKIE_MAXAGE_INT" in s:
    print("fix29 already applied (found _COOKIE_MAXAGE_INT); nothing to do")
    sys.exit(0)


def sub1(needle, repl, label):
    global s
    n = s.count(needle)
    if n != 1:
        die("%s: anchor found %d times, wanted 1" % (label, n))
    s = s.replace(needle, repl)
    log.append(label)


# 3.5.407 (Main 22:43, corrected): ANON_TURN_WINDOW stays exactly as it is. It is the
# anonymous model-turn quota window as well as everything else that reads it, so raising it
# would turn forty turns per six hours into forty per 180 days. The cookie gets its own
# constant, and the quota's meaning is written down next to it so nobody has to work it out
# from two call sites again.
sub1("ANON_TURN_WINDOW = 21600.0",
     "ANON_TURN_WINDOW = 21600.0        # the anonymous model-turn quota window, unchanged\n"
     "VISITOR_COOKIE_MAXAGE = 180 * 24 * 3600   # 3.5.407: 15552000, the cookie only",
     "a separate cookie lifetime")

sub1('''            resp.set_cookie(_ANON_COOKIE, _vid, max_age=ANON_TURN_WINDOW,
                            httponly=True, samesite="lax", secure=True)''',
     '''            # 3.5.407 (Main 22:42, corrected 22:43): Max-Age takes digits only, so a float
            # renders as «Max-Age=21600.0» and a conformant client drops the cookie - libcurl
            # and some webviews - and the visitor's memory dies between turns. The cookie also
            # had no lifetime of its own: it borrowed the quota window, which is a different
            # question, so it gets VISITOR_COOKIE_MAXAGE and the quota keeps ANON_TURN_WINDOW.
            _COOKIE_MAXAGE_INT = 1
            resp.set_cookie(_ANON_COOKIE, _vid, max_age=int(VISITOR_COOKIE_MAXAGE),
                            httponly=True, samesite="lax", secure=True)''', "max_age is an int")

import re as _re2

_m = _re2.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, _re2.M)
if not _m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in _m.groups())
_want = str(os.environ.get("OMEGA_PATCH_VERSION") or "3.5.407").strip()
_wt = tuple(int(x) for x in (_want.split(".") + ["0", "0", "0"])[:3])
if _cur < _wt:
    s = s[:_m.start()] + 'VERSION = "%s"' % _want + s[_m.end():]
    log.append("VERSION %s -> %s" % (".".join(map(str, _cur)), _want))

import ast
try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

tmp = P + ".fix29.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix29 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
