#!/usr/bin/env python3
"""fix21: one row per service, and a service line that is only about the service.

Two defects in SERVICE_CATALOG, both of the same kind: a sentence a client will eventually be
told that is not true of the thing it is attached to.

1. Four rows read «مجاني على أي خطة — المجاني بياخد 500 رسالة في اليوم، وبرو 1000.» That is a
   design service being free on any plan, stapled to a message quota that has nothing to do
   with design. A service line says what the service costs and which plan includes it, and
   stops. The quota belongs to the plan line, which already carries it.
2. «تصميم بوست» (free on any plan) and «بوست» (65) are the same service with two contradicting
   prices, and «بوست»'s own line already says «تصميم البوست 65 جنيه». A client reading both
   learns only that we do not know our own offer. The two are folded into one row: the free
   claim goes, the 65 stays (the owner's settled single-post price), and the free row's words
   move onto the surviving row so every phrasing still finds it.

Applies after fix16 (3.5.393), which is what gives بوست its figure.
"""
import os
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix21_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:
        pass
    print("fix21 FAILED: %s" % msg)
    sys.exit(1)


if "_CATALOG_DEDUPE" in s:
    print("fix21 already applied (found _CATALOG_DEDUPE); nothing to do")
    sys.exit(0)
if "65 جنيه للبوست" not in s:
    die("this tree has no fix16 post price; apply fix16 first")


def subn(needle, repl, label, expect):
    global s
    n = s.count(needle)
    if n != expect:
        die("%s: anchor found %d times, wanted %d" % (label, n, expect))
    s = s.replace(needle, repl)
    log.append("%s (x%d)" % (label, n))


# 1. the duplicate row goes, and its words move onto the row that survives
subn('''    {"name": "تصميم بوست", "price_text": "مجاني على أي خطة — المجاني بياخد 500 رسالة في اليوم، وبرو 1000.",
     "line": "تصميم البوست مجاني على أي خطة: المجاني بياخد 500 رسالة في اليوم، وبرو 1000.",
     "words": ("تصميم بوست", "صمم بوست", "بوست مصمم", "تصميم البوست"), "order": "عايز تصميم بوست",
     "kind": "free"},
''', "", "duplicate post row removed", 1)

subn('''    {"name": "بوست", "price_text": "65 جنيه للبوست.",
     "line": "تصميم البوست 65 جنيه.",
     "words": ("بوست", "post"), "order": "عايز بوست", "kind": "priced"},''',
     '''    {"name": "بوست", "price_text": "65 جنيه للبوست.",
     "line": "تصميم البوست 65 جنيه.",
     "words": ("بوست", "post", "تصميم بوست", "صمم بوست", "بوست مصمم", "تصميم البوست"),
     "order": "عايز بوست", "kind": "priced"},''', "post row absorbs the duplicate's words", 1)

# 2. the stapled quota comes off the service lines
subn("مجاني على أي خطة — المجاني بياخد 500 رسالة في اليوم، وبرو 1000.",
     "مجاني على أي خطة.", "price_text quota removed", 3)
subn("مجاني على أي خطة: المجاني بياخد 500 رسالة في اليوم، وبرو 1000.",
     "مجاني على أي خطة.", "line quota removed", 3)

# a marker so a second run is a no-op and a reviewer can see what this was
subn("SERVICE_CATALOG = (",
     "# 3.5.398 (Main 22:10): one row per service, and no quota stapled to a service line.\n"
     "_CATALOG_DEDUPE = 1\nSERVICE_CATALOG = (", "marker", 1)

import re as _re2

_m = _re2.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, _re2.M)
if not _m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in _m.groups())
if _cur < (3, 5, 398):
    s = s[:_m.start()] + 'VERSION = "3.5.398"' + s[_m.end():]
    log.append("VERSION %s -> 3.5.398" % ".".join(map(str, _cur)))

import ast
try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

tmp = P + ".fix21.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix21 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
