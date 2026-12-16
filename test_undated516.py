"""3.5.516: 5د is in the template, in the right place, naming nobody."""
import ast
import io
import sys

src = io.open(sys.argv[1], encoding="utf-8").read()
fails = []

# The template's real value, read from the source.
tree = ast.parse(src)
TPL = None
for node in tree.body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "_WEB_SYSTEM_TPL":
        TPL = ast.literal_eval(node.value)
if not TPL:
    print("FAIL\n - _WEB_SYSTEM_TPL not found")
    sys.exit(1)

# 1. The line is there, once, and it is 5د.
if TPL.count("5د.") != 1:
    fails.append("5د appears %d times in the template" % TPL.count("5د."))

# 2. It sits after 5ج and before 5ب, which is where the spec puts it.
i_g = TPL.find("5ج.")
i_d = TPL.find("5د.")
i_b = TPL.find("5ب.")
if not (i_g < i_d < i_b):
    fails.append("order is wrong: 5ج at %d, 5د at %d, 5ب at %d" % (i_g, i_d, i_b))

# 3. It carries the approved refusal sentence, reusing the live one, and forbids a promise.
_d = TPL[TPL.find("5د."):TPL.find("5ب.")]
if "محتاج أشوف المصدر، مش هخمّن." not in _d:
    fails.append("the approved refusal sentence is not in 5د")
if "متوعدش" not in _d:
    fails.append("5د does not forbid promising future work")
if "تاريخ" not in _d:
    fails.append("5د does not name the date requirement")

# 4. It keys on the shape, not on a person, an office or a country.
for banned in ("ألمانيا", "شولتس", "المستشار", "رئيس وزراء", "إيطاليا", "مصر"):
    if banned in _d:
        fails.append("5د names %r - the rule must key on the shape" % banned)

# 5. The other rules are still there and untouched in order.
for tag in ("5أ.", "5ج.", "5د.", "5ب."):
    if TPL.count(tag) != 1:
        fails.append("%s appears %d times" % (tag, TPL.count(tag)))

if 'VERSION = "3.5.516"' not in src:
    fails.append("version is not 3.5.516")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: 5د sits between 5ج and 5ب, names nobody, and reuses the live refusal")
