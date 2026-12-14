"""3.5.376: the refusal line a visitor reads is the one Main approved.

Main approved this sentence at 15:48: «معنديش المعلومة دي من مصدر أثق فيه، ومش هخترعها. ابعتلي
التفاصيل أو اللينك وأنا أكمّل.» The live build still answers with the earlier wording
(«مفيش عندي المعلومة دي من مصدر موثوق...»), which I confirmed two ways: a live refusal on
3.5.365 returned that older sentence, and the api.py inside the 3.5.375 image contains it.

So this replaces the constant itself, anchored on the exact text in the image, and nothing else.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.376"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

OLD = (
    '_DG_LINE = ("مفيش عندي المعلومة دي "\n'
    '            "من مصدر موثوق، ومش هخترعها. "\n'
    '            "ابعتلي التفاصيل أو اللينك "\n'
    '            "وأنا أكمّل عليها.")\n'
)

NEW = (
    '# 3.5.376 (Main 15:48, approved wording): the sentence a visitor actually reads.\n'
    '_DG_LINE = ("معنديش المعلومة دي من مصدر أثق فيه، ومش هخترعها. "\n'
    '            "ابعتلي التفاصيل أو اللينك وأنا أكمّل.")\n'
)

s = swap(OLD, NEW, "dg-line")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.376 (approved refusal wording live)")
