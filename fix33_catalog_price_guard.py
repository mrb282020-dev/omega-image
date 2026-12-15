#!/usr/bin/env python3
"""fix33: the project-quote guard stops eating the owner's own catalogue prices.

3.4.594 built `_project_price_guard` when every figure for a project service was a model
invention: a message naming a project service and asking a price, whose answer carried any
two-digit number, was replaced by `_PROJECT_QUOTE_LINE`. Since then SERVICE_CATALOG became the
mouth of the product and the chat quotes real prices from it. The guard cannot tell the two
apart, so it deletes correct answers:

    «عندي محل ملابس وعايز لوجو وبوستات، بكام؟»
    «اللوجو 300 جنيه لوحده، ومجاني جوه أي باكج.»   ->  «شغل المشاريع ... بعرض سعر لكل مشروع»

Measured on 3.5.409 at 04:16. That is the composition defect: the same question answered with
the catalogue line, with the quote line, or with the capability line, depending on whether this
guard ran on the answer.

What changes: a figure passes when it matches a price in SERVICE_CATALOG for a service this
message names. Every other figure is still replaced. An invented 450 still becomes the quote
line, and a service with no catalogue row (هوية بصرية) still gets the quote line.
"""
import ast
import os
import re
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix33_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:  # noqa: BLE001
        pass
    print("fix33 FAILED: %s" % msg)
    sys.exit(1)


if "_catalog_price_ok" in s:
    print("fix33 already applied (found _catalog_price_ok); nothing to do")
    sys.exit(0)
if "def _project_price_guard(" not in s:
    die("this tree has no _project_price_guard; nothing to fix")

HELPER = '''def _catalog_price_ok(msg, ans) -> bool:
    """True when the answer's figure is a price the owner's catalogue states.

    3.5.414: the project-quote guard replaced any answer carrying a two-digit figure for a
    project service. That was right when every such figure was invented; it is wrong now that
    the chat quotes SERVICE_CATALOG. A figure that matches a catalogue row for a service this
    message names is the owner's price and must survive; anything else is still replaced.
    """
    try:
        import re as _re33
        _m = str(msg or "")
        _a = str(ans or "")
        _ar = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

        def _norm(_t):
            return str(_t or "").translate(_ar)

        _prices = set()
        for _row in SERVICE_CATALOG:
            if not any(str(_w) in _m for _w in (_row.get("words") or ())):
                continue
            for _tok in _re33.findall(r"[0-9][0-9,.]*",
                                      _norm(_row.get("price_text")) + " " + _norm(_row.get("line"))):
                _v = _tok.replace(",", "").rstrip(".")
                if _v.isdigit():
                    _prices.add(_v)
        if not _prices:
            return False
        for _tok in _re33.findall(r"[0-9][0-9,.]*", _norm(_a)):
            _v = _tok.replace(",", "").rstrip(".")
            if _v in _prices:
                return True
        return False
    except Exception:  # noqa: BLE001 - a guard that cannot decide keeps its old behaviour
        return False


'''

anchor_def = "def _project_price_guard(msg, ans) -> str:"
if s.count(anchor_def) != 1:
    die("the guard definition appears %d times, wanted 1" % s.count(anchor_def))
s = s.replace(anchor_def, HELPER + anchor_def)
log.append("_catalog_price_ok added")

anchor_q = """        if not any(w in _m for w in _PROJECT_PRICE_Q):
            return ans"""
if s.count(anchor_q) != 1:
    die("the price-question check appears %d times, wanted 1" % s.count(anchor_q))
s = s.replace(anchor_q, anchor_q + """
        # 3.5.414: the owner's own catalogue price is not an invention. The guard only replaces
        # figures the catalogue does not state for a service this message names.
        if _catalog_price_ok(_m, _a):
            return ans""")
log.append("the catalogue price passes the guard")

m = re.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, re.M)
if not m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in m.groups())
_want = str(os.environ.get("OMEGA_PATCH_VERSION") or "3.5.414").strip()
_wt = tuple(int(x) for x in (_want.split(".") + ["0", "0", "0"])[:3])
if _cur < _wt:
    s = s[:m.start()] + 'VERSION = "%s"' % _want + s[m.end():]
    log.append("VERSION %s -> %s" % (".".join(map(str, _cur)), _want))

try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

tmp = P + ".fix33.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix33 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
