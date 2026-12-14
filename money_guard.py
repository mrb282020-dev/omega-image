"""3.5.366: the money rule moves to the layer that can see the sources.

Main (14 Dec 16:33): do both halves. The wrapper guard cannot see a sources list, so it has no
business judging prices - a sourced dollar rate was deleted while its card stayed underneath.
The wrapper now keeps only the defect it was written for: a date, a day count, or a
weekday-as-future the visitor never gave.

The price check moves to the exit guard at the end of the turn, where the answer and the final
sources list are both in hand: a price, rate or measurement with no card behind it is replaced
with the no-source line; a price with a card is left exactly as the model wrote it.

Applies on top of date_guard.py and date_guard3.py.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.366"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '            if not bad and not has_source and not q_has_money and _dg_hit(_DG_MONEY_PATS, t):\n'
    '                bad = True\n',
    '            # 3.5.366 (Main 16:33): money is judged at the exit, where the sources are.\n'
    '            # This layer cannot see them, so it no longer touches prices at all.\n',
    "mg-drop-money",
)

s = swap(
    '            resp["answer"] = _NO_SOURCE_LINE\n'
    '            resp["sources"] = []\n'
    '        # 3.4.681 (Main 15:37): the ones the guard did not touch. Logged and counted, never\n',
    '            resp["answer"] = _NO_SOURCE_LINE\n'
    '            resp["sources"] = []\n'
    '        # 3.5.366 (Main 16:33): a price, a rate or a measurement with no card behind it is\n'
    '        # refused here, where the answer and the final sources are both in hand. With a\n'
    '        # card it is left exactly as written, which is the case that was broken before.\n'
    '        try:\n'
    '            if (isinstance(resp, dict) and resp.get("answer")\n'
    '                    and not (resp.get("sources") or [])\n'
    '                    and _dg_hit(_DG_MONEY_PATS, _dg_norm(resp.get("answer")))):\n'
    '                logging.getLogger("omega.webchat").warning(\n'
    '                    "unsourced price replaced at the exit %s",\n'
    '                    _evt("unsourced_price", "WC037"))\n'
    '                resp["answer"] = _NO_SOURCE_LINE\n'
    '        except Exception:  # noqa: BLE001 - a guard never fails a reply\n'
    '            _guard_err("webchat:price_exit")\n'
    '        # 3.4.681 (Main 15:37): the ones the guard did not touch. Logged and counted, never\n',
    "mg-exit-price",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.366 (money judged where the sources are)")
