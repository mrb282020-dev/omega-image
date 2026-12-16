"""3.5.512 runtime: the quota day is Cairo's day, at the boundary and through summer time.

Runs the patched day functions out of the file (no app import) and compares them against
Python's own Africa/Cairo zone, so the computed fallback cannot drift from the real rule.
"""
import ast
import io
import sys

try:
    from zoneinfo import ZoneInfo
    CAIRO = ZoneInfo("Africa/Cairo")
except Exception:  # noqa: BLE001 - a build image may ship no tz database
    ZoneInfo = None
    CAIRO = None

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
tree = ast.parse(src)

WANT = {"_last_weekday_utc", "_cairo_offset_hours", "_cairo_zone", "_cairo_day", "_tool_day"}
WANT_CONST = {"_CAIRO_TZ"}
parts = []
for n in tree.body:
    if isinstance(n, ast.FunctionDef) and n.name in WANT:
        parts.append(ast.get_source_segment(src, n))
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in WANT_CONST:
        parts.append(ast.get_source_segment(src, n))

ns = {"_time": __import__("time"), "_calendar": __import__("calendar"),
      "_datetime": __import__("datetime")}
exec("\n".join(parts), ns)

fails = []

# Boundary instants as epoch seconds, worked out once against Africa/Cairo and written down, so
# the boundary check still runs on a build image with no tz database. Winter: Cairo is UTC+2.
LATE = 1797458340        # 2026-12-16 23:59 Cairo
EARLY = 1797458460       # 2026-12-17 00:01 Cairo
ONE_AM = 1797462000      # 2026-12-17 01:00 Cairo (still 2026-12-16 in UTC)
EVENING = 1797451140     # 2026-12-16 21:59 Cairo


# 1. The boundary the bug was about: 23:59 and 00:01 Cairo are different days, and 01:00 Cairo
#    (still yesterday in UTC) is the new day.
late = ns["_tool_day"](LATE)
early = ns["_tool_day"](EARLY)
one_am = ns["_tool_day"](ONE_AM)
if late != "2026-12-16":
    fails.append("23:59 Cairo should be the 16th, got %s" % late)
if early != "2026-12-17":
    fails.append("00:01 Cairo should be the 17th, got %s" % early)
if one_am != "2026-12-17":
    fails.append("01:00 Cairo should be the 17th (it was still the 16th in UTC), got %s" % one_am)
if ns["_tool_day"](EVENING) != "2026-12-16":
    fails.append("21:59 Cairo should still be the 16th")

# 2. The computed offset must match the real zone all year, including both switch days and the
#    years around it. This is what makes the fallback safe on a runtime with no tzdata.
if ZoneInfo is None:
    print("ok: boundary checks passed (tz database absent, so the zone comparison was skipped)")
    if fails:
        for f in fails:
            print(" -", f)
        sys.exit(1)
    sys.exit(0)

from datetime import datetime

probes = []
for y in (2024, 2025, 2026, 2027):
    for mo, d in ((1, 15), (3, 1), (4, 24), (4, 25), (4, 26), (5, 1), (7, 1),
                  (10, 24), (10, 29), (10, 30), (10, 31), (11, 1), (12, 16)):
        for h in (0, 1, 12, 23):
            probes.append(datetime(y, mo, d, h, 30, tzinfo=CAIRO).timestamp())
bad = 0
for ts in probes:
    want = int(datetime.fromtimestamp(ts, CAIRO).utcoffset().total_seconds() // 3600)
    got = ns["_cairo_offset_hours"](ts)
    if want != got:
        bad += 1
        if bad <= 5:
            fails.append("offset at %s: computed %s, real %s"
                         % (datetime.fromtimestamp(ts, CAIRO).isoformat(), got, want))

# 3. The two paths must agree: with zoneinfo available, the day string is identical to the
#    computed one at every probe.
for ts in probes:
    real = datetime.fromtimestamp(ts, CAIRO).strftime("%Y-%m-%d")
    computed = __import__("time").strftime(
        "%Y-%m-%d", __import__("time").gmtime(ts + ns["_cairo_offset_hours"](ts) * 3600))
    if real != computed:
        fails.append("paths disagree at %s" % datetime.fromtimestamp(ts, CAIRO).isoformat())
        break

# 4. The zoneinfo path is the one that runs when a database exists.
if not ns["_cairo_zone"]():
    fails.append("zoneinfo path did not resolve Africa/Cairo in this runtime")

if fails:
    print("FAIL")
    for f in fails[:12]:
        print(" -", f)
    sys.exit(1)
print("ok: %d probes, boundary and both switch days agree with Africa/Cairo" % len(probes))
