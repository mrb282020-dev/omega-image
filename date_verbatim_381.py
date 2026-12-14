"""3.5.381 (Main 19:39): a date about the conversation is carried, never derived.

Measured on live 3.5.380, three runs of the same three-turn shape in fresh conversations. The
name came back 3/3, but turn 3 answered «امتحان الفيزياء يوم 27 ديسمبر.» twice and
«امتحان الفيزياء يوم 27.» once, when the visitor had said 27 November. A confident wrong month
is worse than the refusal it replaced: Main's rule is that the date is carried verbatim from the
conversation, and if it cannot be carried the reply refuses.

Nothing here derives a date. The month that replaces a wrong one is the month the visitor wrote,
and a bare day only gets a month the conversation already gave for that same day. When the day is
not in the conversation at all, this guard leaves the text alone and the date guard above it
decides, because it can see the sources.
"""
import io
import os
import re

p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new, 1)


HELPER = '''# 3.5.381 (Main 19:39): the date about a conversation is copied from what the visitor said.
# A wrong month is the one answer that must never leave the building: it reads as fact and it
# is not. The month used here is always one the visitor wrote; nothing is computed or stamped.
_DV_MONTH_ALT = "|".join(_AR_MONTHS_ALL)
_DV_RE = _re.compile(r"(\\d{1,2})\\s*(?:\\u0645\\u0646\\s*)?(%s)" % _DV_MONTH_ALT)


def _dv_pairs(text):
    """(day, month) pairs as written in the text. No inference, no year handling."""
    out = []
    try:
        for m in _DV_RE.finditer(str(text or "")):
            try:
                out.append((int(m.group(1)), m.group(2)))
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return []
    return out


def _dv_hist_pairs(history):
    bits = []
    try:
        for h in list(history or [])[-12:]:
            bits.append(str(h.get("text") or "") if isinstance(h, dict) else str(h or ""))
    except Exception:  # noqa: BLE001
        return []
    return _dv_pairs(" ".join(bits))


def _dv_guard(answer, history, has_source=False):
    """Carry the visitor's own month onto a date in the reply, and never invent one."""
    try:
        a = str(answer or "")
        if not a.strip() or has_source:
            return a
        hist = _dv_hist_pairs(history)
        if not hist:
            return a
        day_month = {}
        for d, m in hist:
            day_month.setdefault(d, m)
        out = a
        # 1. a date in the reply whose day the visitor gave, with a different month
        for d, m in _dv_pairs(a):
            hd = day_month.get(d)
            if not hd or hd == m:
                continue
            out2 = _re.sub(r"(\\b%d\\s*(?:\\u0645\\u0646\\s*)?)%s" % (d, _re.escape(m)),
                           lambda mm: mm.group(1) + hd, out, count=1)
            if out2 == out:
                out2 = _re.sub(r"%s(\\s*%d\\b)" % (_re.escape(m), d),
                               lambda mm: hd + mm.group(1), out, count=1)
            out = out2
        # 2. a bare day the visitor gave with a month, with no month in the reply
        for d, hd in day_month.items():
            if _re.search(r"\\b%d\\s*(?:\\u0645\\u0646\\s*)?(?:%s)" % (d, _DV_MONTH_ALT), out):
                continue
            out2 = _re.sub(r"(\\u064a\\u0648\\u0645\\s*)%d\\b(?!\\s*(?:%s))" % (d, _DV_MONTH_ALT),
                           lambda mm: mm.group(1) + str(d) + " " + hd, out, count=1)
            out = out2
        if out != a:
            try:
                logging.getLogger("omega.webchat").warning(
                    "history date carried verbatim %s", _evt("hist_date_carry", "WC031"))
            except Exception:  # noqa: BLE001
                pass
        return out
    except Exception:  # noqa: BLE001 - a guard never fails a turn
        return answer


'''

s = swap('_DG_LINE = ("', HELPER + '_DG_LINE = ("', "dg line")

OLD = '''            _dg = _dg_guard(_msg, res["answer"], _dg_src, _hist)'''
NEW = '''            _dg = _dg_guard(_msg, res["answer"], _dg_src, _hist)
            # 3.5.381 (Main 19:39): and no date about the conversation comes back with a month
            # the visitor never said. Carried from their words, or not stated at all.
            try:
                _dv = _dv_guard(_dg, _hist, _dg_src)
                if _dv != _dg:
                    _dg = _dv
            except Exception:  # noqa: BLE001
                _guard_err("webchat:date_verbatim")'''
s = swap(OLD, NEW, "dg call")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.381"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched %d times" % nv)
io.open(p, "w", encoding="utf-8").write(s)
print("date 3.5.381: the month comes from the visitor, never from the clock")
