"""3.5.508: one transfer number - the chat quotes the number the pages carry."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

OLD = "01032861841"
NEW = "01023861841"

n = s.count(OLD)
assert n == 10, "expected 10 occurrences of the old number, found %d" % n
s = s.replace(OLD, NEW)

assert s.count('VERSION = "3.5.507"') == 1
s = s.replace('VERSION = "3.5.507"', 'VERSION = "3.5.508"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p, "replaced", n)
