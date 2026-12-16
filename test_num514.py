"""3.5.514: one number, 01032861841, on every transfer path in the product."""
import ast
import io
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
fails = []

WRONG = "01023861841"
RIGHT = "01032861841"

# The wrong number must not exist anywhere, not even in a comment, so it cannot creep back.
if WRONG in src:
    fails.append("the wrong number %s is still in the file (%d times)" % (WRONG, src.count(WRONG)))

tree = ast.parse(src)
consts = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", ""):
        try:
            consts[node.targets[0].id] = ast.literal_eval(node.value)
        except Exception:  # noqa: BLE001
            pass

if consts.get("_TRANSFER_NUM") != RIGHT:
    fails.append("_TRANSFER_NUM is %r" % consts.get("_TRANSFER_NUM"))
if RIGHT not in (consts.get("_PRODUCT_PAY_DETAILS") or ""):
    fails.append("_PRODUCT_PAY_DETAILS does not carry the right number")

# Every place a customer is told where to send money goes through these two constants, not a
# second literal - that is what made the split possible in the first place.
for needle, label in (
        ('"رقم التحويل: " + _TRANSFER_NUM', "the payment gate's line"),
        ('"حوّل على %s وابعت سكرين شوت التحويل." % _TRANSFER_NUM', "the transfer answer"),
        ('% (_PRODUCT_PAY_DETAILS, _PRODUCT_PAY_FLOW)', "the product page's pay block")):
    if needle not in src:
        fails.append("missing: %s" % label)

# The contact paths keep working on the same number.
for needle, label in (('("تليفون", "%s", "tel:+20%s")' % (RIGHT, RIGHT[1:]), "the contact row"),
                      ('wa.me/20%s' % RIGHT[1:], "the header WhatsApp link")):
    if needle not in src:
        fails.append("missing: %s" % label)

if 'VERSION = "3.5.514"' not in src:
    fails.append("version is not 3.5.514")
if 'VERSION = "3.5.513"' in src:
    fails.append("the old version string is still there")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: one number everywhere, and it is %s" % RIGHT)
