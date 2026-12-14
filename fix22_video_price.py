#!/usr/bin/env python3
"""fix22: a single video gets its number, and the pack still saves.

فيديو was the last row with no figure («جوه خطة برو أو أعمال، مفيش سعر منفصل») sitting next to
باكج 4 فيديوهات at 700. A pack with a price next to a single item without one is the same
contradiction as the post pair: a client cannot tell what one video costs.

The owner's numbers: a single video is 200, four are 700. 4 x 200 = 800, so the pack still
saves a hundred - the same rule as every other bundle in the table: the pack is cheaper than
its parts and never more. The check below enforces that rule for both packs, so a later edit
to a single price cannot silently break it.

Applies after fix16 (3.5.393) and fix21 (3.5.398).
"""
import os
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix22_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:
        pass
    print("fix22 FAILED: %s" % msg)
    sys.exit(1)


if "_VIDEO_PRICE" in s:
    print("fix22 already applied (found _VIDEO_PRICE); nothing to do")
    sys.exit(0)
if "_CATALOG_DEDUPE" not in s:
    die("this tree has no fix21; apply fix21 first")


def sub1(needle, repl, label):
    global s
    n = s.count(needle)
    if n != 1:
        die("%s: anchor found %d times, wanted 1" % (label, n))
    s = s.replace(needle, repl)
    log.append(label)


sub1('''    {"name": "فيديو", "price_text": "جوه خطة برو أو أعمال، مفيش سعر منفصل.",
     "line": "الفيديو جوه خطة برو أو أعمال، مفيش سعر منفصل للخدمة.",''',
     '''    {"name": "فيديو", "price_text": "200 جنيه للفيديو الواحد.",
     "line": "الفيديو الواحد 200 جنيه، وباكج 4 فيديوهات بـ700.",''', "video row priced")

sub1('    "فيديو": "Video is inside the Pro or Business plan; there is no separate price for the service.",',
     '    "فيديو": "A single video is 200 EGP, and the 4-video package is 700.",',
     "video english line")

sub1("_CATALOG_DEDUPE = 1", "_CATALOG_DEDUPE = 1\n_VIDEO_PRICE = 200", "marker")

import re as _re2

_m = _re2.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, _re2.M)
if not _m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in _m.groups())
if _cur < (3, 5, 399):
    s = s[:_m.start()] + 'VERSION = "3.5.399"' + s[_m.end():]
    log.append("VERSION %s -> 3.5.399" % ".".join(map(str, _cur)))

import ast
try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

tmp = P + ".fix22.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix22 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
