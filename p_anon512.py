"""3.5.512: the guest's own free allowance gets its own sentence, and the quota day becomes Cairo's."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

# ---------------------------------------------------------------- 1. the sentence
ANCHOR = '_ANON_REFUSE_KINDS = ("anon_pool", "anon_stretch")'
NEW_CONST = '''# 3.5.512 (Main 15:24, copy approved 19:05): a guest who had spent their own free allowance was
# answered with the busy line - the same sentence a capacity failure gets - so the product read
# as broken to the one person who had simply used what we gave them. This line names the
# allowance, says when it returns, and keeps the sign-in offer because signing in really does
# lift this one: the guest allowance a day, the client allowance once signed in.
_ANON_QUOTA_MSG = ("خلصت حصتك المجانية النهاردة. بترجع بكرة، أو سجّل دخول مجاني وكمّل "
                   "من غير انتظار.\\n\\n[سجّل بجوجل](/auth/google)")
''' + ANCHOR
assert s.count(ANCHOR) == 1, "anchor for the constant: %d" % s.count(ANCHOR)
s = s.replace(ANCHOR, NEW_CONST, 1)

# ---------------------------------------------------------------- 2. self-line registration
OLD_NAMES = '_SELF_LINE_NAMES = ("_ANON_SIGNIN_LINE", "_MODEL_LIMIT_MSG", "_TOOL_BUSY_MSG",'
NEW_NAMES = ('_SELF_LINE_NAMES = ("_ANON_SIGNIN_LINE", "_ANON_QUOTA_MSG", "_MODEL_LIMIT_MSG",\n'
             '                    "_TOOL_BUSY_MSG",')
assert s.count(OLD_NAMES) == 1, "anchor for _SELF_LINE_NAMES: %d" % s.count(OLD_NAMES)
s = s.replace(OLD_NAMES, NEW_NAMES, 1)

# ---------------------------------------------------------------- 3. the mapping
OLD_MAP = '''    _k = str(kind)
    if _k in _ANON_REFUSE_KINDS:'''
NEW_MAP = '''    _k = str(kind)
    if _k == "anon_visitor":
        # 3.5.512: the visitor's own allowance ran out. Not the busy line - the service is
        # fine, this visitor used their share - and not the pool line, which blames others.
        return _register_self_line(_ANON_QUOTA_MSG)
    if _k in _ANON_REFUSE_KINDS:'''
assert s.count(OLD_MAP) == 1, "anchor for _refuse_line_for: %d" % s.count(OLD_MAP)
s = s.replace(OLD_MAP, NEW_MAP, 1)

# ---------------------------------------------------------------- 4. the read-only check
OLD_LOOP = '    for _k in ("client", "anon", "anon_pool", "anon_stretch", "global", "global_stretch", "kill"):'
NEW_LOOP = ('    for _k in ("client", "anon", "anon_visitor", "anon_pool", "anon_stretch",\n'
            '                "global", "global_stretch", "kill"):')
assert s.count(OLD_LOOP) == 1, "anchor for the selftest loop: %d" % s.count(OLD_LOOP)
s = s.replace(OLD_LOOP, NEW_LOOP, 1)

OLD_TAIL = '''    out["signin_line_is_busy"] = (_ANON_SIGNIN_LINE == _TOOL_BUSY_MSG)
    out["busy"] = _TOOL_BUSY_MSG'''
NEW_TAIL = '''    out["signin_line_is_busy"] = (_ANON_SIGNIN_LINE == _TOOL_BUSY_MSG)
    out["busy"] = _TOOL_BUSY_MSG
    # 3.5.512: the guest's own allowance has its own sentence - not the busy line, not the
    # shared-pool line - and it says when the allowance returns.
    _al = _refuse_line_for("anon_visitor", _low)
    out["anon_visitor_line"] = _al
    out["anon_visitor_is_quota"] = (_al == _ANON_QUOTA_MSG)
    out["anon_visitor_is_busy"] = (_al == _TOOL_BUSY_MSG)
    out["anon_visitor_is_pool"] = (_al == _ANON_SIGNIN_LINE)
    out["anon_visitor_says_when"] = ("بكرة" in _al)
    out["ok"] = bool(out["anon_visitor_is_quota"] and not out["anon_visitor_is_busy"]
                     and not out["anon_visitor_is_pool"] and out["anon_visitor_says_when"])'''
assert s.count(OLD_TAIL) == 1, "anchor for the selftest tail: %d" % s.count(OLD_TAIL)
s = s.replace(OLD_TAIL, NEW_TAIL, 1)

# ---------------------------------------------------------------- 5. the quota day is Cairo's
OLD_DAY = '''def _tool_day() -> str:
    return _time.strftime("%Y-%m-%d", _time.gmtime())'''
NEW_DAY = '''def _last_weekday_utc(year: int, month: int, weekday: int, hour: int, offset_hours: int) -> float:
    """The UTC instant of the last `weekday` of a month at `hour` local, where local is
    `offset_hours` ahead of UTC. weekday: Monday is 0, Friday is 4. Used only when the runtime
    has no timezone database."""
    _cal = _calendar
    last = _cal.monthrange(year, month)[1]
    for day in range(last, last - 7, -1):
        if _cal.weekday(year, month, day) == weekday:
            return float(_cal.timegm((year, month, day, hour, 0, 0)) - offset_hours * 3600)
    return float(_cal.timegm((year, month, last, hour, 0, 0)) - offset_hours * 3600)


def _cairo_offset_hours(ts: float) -> int:
    """Egypt is UTC+2, and UTC+3 while summer time is in force. Summer time runs from the last
    Friday of April at 00:00 to the last Thursday of October at 24:00 (which is the Friday
    after it, at 00:00). Computed rather than read, so a runtime with no timezone database
    still gives the customer the right day instead of silently using UTC."""
    _y = _time.gmtime(ts).tm_year
    for _yr in (_y - 1, _y, _y + 1):
        _start = _last_weekday_utc(_yr, 4, 4, 0, 2)     # last Friday of April, 00:00 local (+2)
        _end = _last_weekday_utc(_yr, 10, 3, 24, 3)    # last Thursday of October, 24:00 local (+3)
        if _start <= ts < _end:
            return 3
    return 2


_CAIRO_TZ = {"tz": None, "why": ""}


def _cairo_zone():
    """Africa/Cairo if the runtime ships a timezone database, else False and we compute it."""
    if _CAIRO_TZ.get("tz") is not None:
        return _CAIRO_TZ["tz"]
    try:
        from zoneinfo import ZoneInfo
        _CAIRO_TZ["tz"] = ZoneInfo("Africa/Cairo")
        _CAIRO_TZ["why"] = "zoneinfo"
    except Exception:  # noqa: BLE001 - a runtime without tzdata is not an outage
        _CAIRO_TZ["tz"] = False
        _CAIRO_TZ["why"] = "computed"
    return _CAIRO_TZ["tz"]


def _cairo_day(ts=None) -> str:
    """The calendar day in Cairo at `ts` (now when omitted), as YYYY-MM-DD."""
    _t = _time.time() if ts is None else float(ts)
    _z = _cairo_zone()
    if _z:
        return _datetime.datetime.fromtimestamp(_t, _z).strftime("%Y-%m-%d")
    return _time.strftime("%Y-%m-%d", _time.gmtime(_t + _cairo_offset_hours(_t) * 3600))


def _tool_day(ts=None) -> str:
    """3.5.512 (Main 19:05): the quota day, in the customer's timezone.

    This used to be the UTC day, so the free allowance turned over at 02:00 Cairo: a visitor at
    01:00 was still charged to yesterday's bucket, and a line promising «بترجع بكرة» was wrong
    for two hours out of every day. The product is Egyptian and so are the customers; "today"
    is Cairo's today. Same function name and same string shape, so every caller and every
    `day::date` comparison keeps working.
    """
    return _cairo_day(ts)'''
assert s.count(OLD_DAY) == 1, "anchor for _tool_day: %d" % s.count(OLD_DAY)
s = s.replace(OLD_DAY, NEW_DAY, 1)

# the two modules the day function needs, bound here so nothing else in the file changes
if "_calendar = " not in s:
    s = s.replace("def _last_weekday_utc(",
                  "_calendar = __import__(\"calendar\")\n_datetime = __import__(\"datetime\")\n"
                  "\n\ndef _last_weekday_utc(", 1)

# ---------------------------------------------------------------- 6. version
assert s.count('VERSION = "3.5.511"') == 1
s = s.replace('VERSION = "3.5.511"', 'VERSION = "3.5.512"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
