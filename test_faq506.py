"""3.5.506: the client's questions render as a section, and the hours are printed once in the body."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

fails = []
m = re.search(r"^def _cl_faq_from_brief\(", src, re.M)
if not m:
    fails.append("_cl_faq_from_brief is missing")
    f = None
else:
    end = re.search(r"^def |^@app\.", src[m.end():], re.M)
    ns = {"_re": re}
    exec(compile(src[m.start(): m.end() + (end.start() if end else len(src))], path, "exec"), ns)
    f = ns["_cl_faq_from_brief"]

if f:
    real = f("بتوصلوا لحد فين؟ - داخل الحي بس.")
    if not (len(real) == 1 and real[0]["q"].startswith("بتوصلوا") and real[0]["a"] == "داخل الحي بس."):
        fails.append("the real spec faq did not parse: %r" % (real,))
    if f([{"q": "س", "a": "ج"}]) != [{"q": "س", "a": "ج"}]:
        fails.append("a list of dicts was not passed through")
    if f("") != []:
        fails.append("empty input did not give an empty list")
    two = f("بتوصلوا لحد فين؟ - داخل الحي بس. | فاتح امتى؟ - من ٧ الصبح")
    if len(two) != 2:
        fails.append("two questions on one line did not split: %r" % (two,))

if "_cl_faq_from_brief(c.get(\"faq\"))[:8]" not in src:
    fails.append("the renderer does not use the parser")
if "_cta_body.append('<p>%s</p>' % _cl_esc(hours))" in src:
    fails.append("the CTA band still repeats the hours")

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
