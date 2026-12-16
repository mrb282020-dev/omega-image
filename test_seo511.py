"""3.5.511: a built page always has a description, once, and it is never the brief."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
fails = []

BRIEF = "مطعم صغير للفطار المصري في المعادي، فول وطعمية وفلافل."

# The helper exists and behaves: the tagline first, then the client's about line, then a plain
# line from the name and the trade - and the brief is never a description.
m = re.search(r"^def _cl_page_desc\(", src, re.M)
if not m:
    fails.append("_cl_page_desc is missing")
    f = None
else:
    end = re.search(r"^def |^@app\.", src[m.end():], re.M)
    ns = {"_CL_KIND_AR": {"restaurant": "مطعم"}}
    exec(compile(src[m.start(): m.end() + (end.start() if end else len(src))], path, "exec"), ns)
    f = ns["_cl_page_desc"]

if f:
    brief = BRIEF
    if f({"_prompt": brief, "kind": "restaurant"}, "مطعم النيل", "") != "مطعم النيل — مطعم":
        fails.append("no fallback line from name and trade: %r"
                     % (f({"_prompt": brief, "kind": "restaurant"}, "مطعم النيل", ""),))
    if f({"_prompt": brief, "about": "فول وطعمية على أصوله."}, "مطعم النيل", "") != "فول وطعمية على أصوله.":
        fails.append("the client's about line was not used")
    if f({"_prompt": brief, "about": brief}, "مطعم النيل", "") == brief:
        fails.append("the brief was used as the description")
    if f({"_prompt": brief}, "مطعم النيل", "فطار مصري كل يوم") != "فطار مصري كل يوم":
        fails.append("a real tagline was not kept")
    if f({"_prompt": brief}, "مطعم النيل", brief) == brief:
        fails.append("a tagline equal to the brief was kept")
    if len(f({"_prompt": brief}, "مطعم النيل", "س" * 400)) > 160:
        fails.append("the description is longer than 160 characters")

# The head writes all three description tags from that one value, and no longer from the tagline.
for label, needle in [
    ("the meta description", '<meta name="description" content="%s">\' % _cl_esc(_desc)'),
    ("og:description", '<meta property="og:description" content="%s">\' % _cl_esc(_desc)'),
    ("twitter:description", '<meta name="twitter:description" content="%s">\'\n                   % _cl_esc(_desc)'),
    ("the language and direction", '<!DOCTYPE html><html lang="ar" dir="rtl"><head>'),
    ("the canonical", '<link rel="canonical" href="__OMEGA_CANONICAL__">'),
]:
    if needle not in src:
        fails.append("missing: %s" % label)

# Nothing may still write a description from the tagline alone.
if re.search(r'name="description" content="%s">\' % _cl_esc\(tag\)', src):
    fails.append("the meta description still comes straight from the tagline")

# Each head tag exactly once, in the head builder itself.
head = src[src.index("out = ['<!DOCTYPE html>"): src.index("out = ['<!DOCTYPE html>") + 4000]
for tag_name in ('<meta name="description"', 'property="og:title"', 'property="og:description"',
                 'rel="canonical"', "<title>"):
    n = head.count(tag_name)
    if n != 1:
        fails.append("%s appears %d times in the head" % (tag_name, n))

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
