"""3.5.508: one transfer number everywhere - the chat and the pages agree."""
import io
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

OLD = "01032861841"
NEW = "01023861841"
fails = []

if OLD in src:
    fails.append("the old number is still in the source: %d occurrences" % src.count(OLD))
if src.count(NEW) < 10:
    fails.append("the new number appears only %d times, expected at least 10" % src.count(NEW))

# Every place a customer can read it, named rather than counted.
checks = [
    ("_TRANSFER_NUM", '_TRANSFER_NUM = "%s"' % NEW),
    ("the system prompt's transfer line", "- رقم التحويل %s بيتقال" % NEW),
    ("the contact row", '("تليفون", "%s", "tel:+20%s")' % (NEW, NEW[1:])),
    ("the contact page link", '<a href="tel:+20%s">%s</a>' % (NEW[1:], NEW)),
    ("the whatsapp link", "wa.me/20%s" % NEW[1:]),
]
for label, needle in checks:
    if needle not in src:
        fails.append("missing the new number in %s" % label)

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
