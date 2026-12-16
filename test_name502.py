"""3.5.502: a build spec that carries the client's name must put that name in title and h1.

The object under test is the real one the site stored for the restaurant brief, read from the
KV store (clspec-2a79cf679555585a.txt), not a hand-written approximation.
"""
import io
import json
import re
import sys

path = sys.argv[1]
# The real spec the site stored for the restaurant brief, read from the KV store
# (clspec-2a79cf679555585a.txt). Embedded so the test carries its own evidence.
SPEC_JSON = '{"kind": "restaurant", "name": "مطعم فول وطعمية النيل", "desc": "مطعم صغير للفطار المصري: فول وطعمية وبيض. فاتح من ٧ الصبح لـ ١٢ بالليل، وتوصيل داخل الحي.", "products": "فول بزيت - 15 جنيه\\nطعمية سندوتش - 10 جنيه\\nبيض بالبسطرمة - 35 جنيه", "about": "بنعمل فطار مصري كل يوم من الصبح، ومفيش حاجة مجمدة.", "faq": "بتوصلوا لحد فين؟ - داخل الحي بس."}'
spec_path = None
src = io.open(path, encoding="utf-8").read()

def block(sym):
    m = re.search(r"^(def %s\(|%s\s*=)" % (re.escape(sym), re.escape(sym)), src, re.M)
    if not m:
        raise SystemExit("missing symbol " + sym)
    m2 = re.search(r"^(def |[A-Z_][A-Z_0-9]*\s*=)", src[m.end():], re.M)
    return src[m.start(): m.end() + (m2.start() if m2 else len(src))]

syms = ["_CL_GENERIC_NAME", "_CL_NAME_MAKE", "_cl_norm_ar", "_cl_name_words",
        "_cl_name_is_category", "_cl_name_from_brief_phrase", "_cl_name_stripped",
        "_cl_cut_words", "_cl_title_whole", "_cl_name_in_prompt", "_cl_kind", "_cl_name_guarded"]
ns = {"re": re, "_re": re}
for s in syms:
    try:
        exec(compile(block(s), path, "exec"), ns)
    except SystemExit as e:
        print("EXTRACT FAIL", e, s)
        sys.exit(2)

spec = json.loads(SPEC_JSON)
name = ns["_cl_name_guarded"](spec)
want = "مطعم فول وطعمية النيل"
fails = []
if name != want:
    fails.append("real restaurant spec: got %r want %r" % (name, want))
if name and len(name.split()) > 5:
    fails.append("the whole clause leaked into the name: %r" % name)
# a spec that names nothing still falls back honestly
if ns["_cl_name_guarded"]({"kind": "restaurant", "desc": "فول وطعمية"}) != "صفحتك":
    fails.append("a nameless restaurant spec did not fall back to صفحتك")
if fails:
    print("FAIL", path)
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("PASS", path, "->", name)
