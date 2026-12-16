"""3.5.512: the guest's own free allowance has its own sentence and its own log code."""
import ast
import io
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
fails = []


def need(label, needle):
    if needle not in src:
        fails.append("missing: %s" % label)


def forbid(label, needle):
    if needle in src:
        fails.append("unexpected: %s" % label)


# The constant's real value, read from the source rather than by substring matching.
_tree = ast.parse(src)
QUOTA = None
for _node in _tree.body:
    if isinstance(_node, ast.Assign) and getattr(_node.targets[0], "id", "") == "_ANON_QUOTA_MSG":
        QUOTA = ast.literal_eval(_node.value)
if not QUOTA:
    fails.append("missing: the _ANON_QUOTA_MSG constant")

# The approved wording: «خلصت حصتك المجانية النهاردة. بترجع بكرة، أو سجّل دخول مجاني وكمّل من غير
# انتظار.» plus the sign-in link. Main approved this text at 19:05, with «النهاردة» and «بترجع»
# as the two edits from the first draft.
if QUOTA:
    if "خلصت حصتك المجانية النهاردة." not in QUOTA:
        fails.append("the line does not use the approved opening")
    if "بترجع بكرة" not in QUOTA:
        fails.append("the line does not say when the allowance returns")
    if "[سجّل بجوجل](/auth/google)" not in QUOTA:
        fails.append("the line lost the sign-in link")
    if "للنهاردة" in QUOTA:
        fails.append("the rejected «للنهاردة» is back")

# It is mapped from the visitor's own cap, and that mapping comes before the shared-pool branch.
need("the anon_visitor branch in _refuse_line_for", 'if _k == "anon_visitor":')
_i_branch = src.index('if _k == "anon_visitor":')
_i_pool = src.index('if _k in _ANON_REFUSE_KINDS:')
if _i_branch > _i_pool:
    fails.append("the anon_visitor branch sits after the pool branch, so the pool wins")
need("the branch returns the quota line", "return _register_self_line(_ANON_QUOTA_MSG)")

# The cap that produces it is still the visitor's own, above the pool check.
need("the anon_visitor refusal reason", '"reason": "anon_visitor"')

# The line is registered as the product speaking about itself.
need("_ANON_QUOTA_MSG registered in _SELF_LINE_NAMES",
     '_SELF_LINE_NAMES = ("_ANON_SIGNIN_LINE", "_ANON_QUOTA_MSG"')

# The read-only check covers it, so the mapping cannot drift from what it describes.
need("the selftest loop covers anon_visitor", '"anon", "anon_visitor", "anon_pool"')
need("the selftest asserts the line", 'out["anon_visitor_is_quota"] = (_al == _ANON_QUOTA_MSG)')
need("the selftest asserts it is not the busy line",
     'out["anon_visitor_is_busy"] = (_al == _TOOL_BUSY_MSG)')
need("the selftest asserts it is not the pool line",
     'out["anon_visitor_is_pool"] = (_al == _ANON_SIGNIN_LINE)')
need("the selftest asserts it says when", 'out["anon_visitor_says_when"] = ("بكرة" in _al)')

# The quota day is Cairo's day, not UTC's.
need("the day function takes a timestamp so it can be tested", "def _tool_day(ts=None) -> str:")
need("the day function delegates to Cairo", "return _cairo_day(ts)")
need("a zoneinfo path", 'ZoneInfo("Africa/Cairo")')
need("a computed fallback for a runtime without tzdata", "def _cairo_offset_hours(ts: float) -> int:")
need("the summer-time start (last Friday of April)",
     "_last_weekday_utc(_yr, 4, 4, 0, 2)")
need("the summer-time end (last Thursday of October at 24:00)",
     "_last_weekday_utc(_yr, 10, 3, 24, 3)")
if 'return _time.strftime("%Y-%m-%d", _time.gmtime())' in src:
    fails.append("a bare UTC day is still being returned somewhere")

# Version moved on.
need('VERSION = "3.5.512"', 'VERSION = "3.5.512"')
forbid("the old version string", 'VERSION = "3.5.511"')

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: approved line, own code, and the quota day is Cairo's")
