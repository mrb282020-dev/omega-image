"""3.5.503: the brief is never printed as the line under the h1.

The observed bad tagline is the one the live page 0906ed77270cb035 carries; the good one is the
spec's own description for the same brief. The guard must call the helper, not merely define it.
"""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

BAD = ("اعمل مطعم، وتوصيل داخل الحي، المنتجات والأسعار زي ما هي بالظبط، ومفيش حاجة مجمدة، "
       "أسئلة شائعة: بتوصلوا لحد فين؟ - داخل الحي بس، أي")
GOOD = ("مطعم صغير للفطار المصري: فول وطعمية وبيض. فاتح من 7 الصبح لـ 12 بالليل، "
        "وتوصيل داخل الحي.")

fails = []
m = re.search(r"^def _cl_tag_is_instruction\(", src, re.M)
if not m:
    fails.append("_cl_tag_is_instruction is missing")
else:
    end = re.search(r"^def ", src[m.end():], re.M)
    block = src[m.start(): m.end() + (end.start() if end else len(src))]
    ns = {}
    exec(compile(block, path, "exec"), ns)
    f = ns["_cl_tag_is_instruction"]
    if not f(BAD):
        fails.append("the live page's brief tagline was not caught")
    if f(GOOD):
        fails.append("a real description was treated as an instruction")
    if f(""):
        fails.append("an empty tagline was treated as an instruction")
    if not re.search(r"if _tn == _ds or _cl_tag_is_instruction\(_tn\):", src):
        fails.append("the guard does not call the helper")

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
