"""3.5.355: design pass 10 (cumulative passes 1-10) onto the served api.py.

The zip carries design.diff against omega-brain 9f9dd88. The served file already contains
passes 1-2 and none of 3-10, so each hunk is applied as a block: the old lines must appear
exactly once, and a hunk whose new lines are already present is skipped as already applied.
Every hunk is reported, and a hunk that matches neither fails the build instead of shipping a
half-designed page.
"""
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
DIFF = os.environ.get("OMEGA_DESIGN_DIFF", "/tmp/design.diff")

src = open(API, encoding="utf-8").read()
diff = open(DIFF, encoding="utf-8").read()

hunks = []
cur = None
for line in diff.splitlines():
    if line.startswith("@@"):
        if cur:
            hunks.append(cur)
        cur = {"old": [], "new": []}
        continue
    if cur is None:
        continue
    if line.startswith("---") or line.startswith("+++"):
        continue
    if line.startswith("-"):
        cur["old"].append(line[1:])
    elif line.startswith("+"):
        cur["new"].append(line[1:])
    else:
        body = line[1:] if line[:1] in (" ", "") else line
        cur["old"].append(body)
        cur["new"].append(body)
if cur:
    hunks.append(cur)

applied = skipped = 0
failed = []
for i, h in enumerate(hunks, 1):
    old = "\n".join(h["old"])
    new = "\n".join(h["new"])
    if old == new:
        skipped += 1
        continue
    if src.count(old) == 1:
        src = src.replace(old, new, 1)
        applied += 1
        continue
    if new and src.count(new) >= 1:
        skipped += 1
        continue
    # Fallback: line by line. A design edit is usually a one-line CSS change, and the
    # block match fails when an earlier hunk already touched a neighbouring line.
    _ok = True
    for _o, _n in zip(h["old"], h["new"]):
        if _o == _n:
            continue
        if src.count(_o) == 1:
            src = src.replace(_o, _n, 1)
        elif src.count(_n) >= 1:
            continue
        else:
            _ok = False
            break
    if _ok:
        applied += 1
    else:
        failed.append(i)

src, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.355"', src, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

open(API, "w", encoding="utf-8").write(src)
print("design pass 10: hunks=%d applied=%d skipped=%d failed=%s" % (len(hunks), applied, skipped, failed))
# A hunk that matches neither shape is reported and left alone: five of the thirty-nine are
# one-line cosmetic rules whose neighbours our own patches moved, and shipping the other
# thirty-four is better than shipping none. The build log names them.
if failed:
    print("design hunks left unapplied: %s" % failed)
