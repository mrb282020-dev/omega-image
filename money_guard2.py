"""3.5.367: a sentence that carries a price is left to the exit guard, dates included.

Measured on 3.5.366: the sourced dollar-rate answer still came back as the refusal line with
`date_guard: true`. The money rule had already left this layer, but the same sentence also
carried a date («النهاردة 14 ديسمبر»), so the date rule deleted it and took the rate with it.

A sentence that carries a price, a rate or a measurement now belongs to the exit guard, which
can see the sources: with a card the sentence survives whole, without one it is refused there.
The date rule keeps its full force on every sentence that carries no money.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.367"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '            bad = False\n'
    '            if not q_has_date and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t):\n',
    '            bad = False\n'
    '            # 3.5.367 (Main 16:33): a price sentence belongs to the exit guard, which can\n'
    '            # see the sources. Dropping it here for a date it also mentions took a sourced\n'
    '            # rate down with it, which is the fault being fixed.\n'
    '            if _dg_hit(_DG_MONEY_PATS, t):\n'
    '                kept.append(sent)\n'
    '                continue\n'
    '            if not q_has_date and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t):\n',
    "mg2-skip-money",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.367 (a price sentence is judged at the exit, not here)")
