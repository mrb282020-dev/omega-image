"""3.5.509: two numbers, two jobs - restore the WhatsApp number to the contact paths."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

W = "01023861841"   # wallet: payments
C = "01032861841"   # whatsapp: contact and the header link

EDITS = [
    ("wa.me/20" + W[1:], "wa.me/20" + C[1:]),
    ('("تليفون", "%s", "tel:+20%s")' % (W, W[1:]), '("تليفون", "%s", "tel:+20%s")' % (C, C[1:])),
    ('<a href="tel:+20%s">%s</a>' % (W[1:], W), '<a href="tel:+20%s">%s</a>' % (C[1:], C)),
    ('"[%s](https://wa.me/...)"' % W, '"[%s](https://wa.me/...)"' % C),
    ("wa.me/" + W, "wa.me/" + C),
]
for old, new in EDITS:
    n = s.count(old)
    assert n == 1, "expected one occurrence of %r, found %d" % (old[:40], n)
    s = s.replace(old, new)

# The payment paths keep the wallet number; the contact paths now carry the WhatsApp one.
assert s.count(W) == 4, "wallet occurrences: %d" % s.count(W)
assert s.count(C) == 7, "whatsapp occurrences: %d" % s.count(C)

assert s.count('VERSION = "3.5.508"') == 1
s = s.replace('VERSION = "3.5.508"', 'VERSION = "3.5.509"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
