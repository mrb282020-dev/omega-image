"""3.5.364: the date guard stops eating sourced answers.

Main (14 Dec 16:12): a visitor asked «ابحث لي عن سعر الدولار النهاردة» and got the guard's
refusal line while a source card «[1] أسعار السوق بالجنيه المصري — البنك المركزي» sat right
underneath it. The answer had a correct, sourced price; the guard deleted the sentence that
carried it, because a money amount with no link in the same sentence was exactly what it
stripped. A working answer became a refusal.

The rule now: a number is suspect only when nothing in the reply backs it.
  - a date, a day count or a weekday-as-future the visitor never gave: still removed, source
    or no source, because a citation cannot make the visitor's own exam date exist;
  - a price, a rate or a measurement: removed only when the reply carries no source at all;
    when the turn has a citation, the number stays and the source stays under it.

Applies on top of date_guard.py (3.5.361), so it anchors on the guard it is changing.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.364"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    'def _dg_guard(question, answer):\n'
    '    """Drop every sentence that states a date, a countdown or a price nobody supplied."""\n',
    'def _dg_guard(question, answer, has_source=False):\n'
    '    """Drop a date or countdown nobody supplied; drop a number only when nothing backs it.\n'
    '\n'
    '    3.5.364 (Main 16:12): a sourced price was deleted while its citation stayed, which\n'
    '    turned a working answer into a refusal. A citation is what makes a number legitimate,\n'
    '    so money and measurements are left alone whenever the turn carries a source.\n'
    '    """\n',
    "dg2-sig",
)

s = swap(
    '            if not bad and not q_has_money and _dg_hit(_DG_MONEY_PATS, t):\n'
    '                bad = True\n',
    '            if not bad and not has_source and not q_has_money and _dg_hit(_DG_MONEY_PATS, t):\n'
    '                bad = True\n',
    "dg2-money",
)

s = swap(
    '            _dg = _dg_guard(_msg, res["answer"])\n',
    '            _dg = _dg_guard(_msg, res["answer"], bool(res.get("sources")))\n',
    "dg2-call",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.364 (a sourced number survives the date guard)")
