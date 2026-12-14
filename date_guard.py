"""3.5.361: a reply never states a date, a day count or a price nobody gave it.

Main (14 Dec 15:46): two different visitors, two cookies, two sessions, both asked
«امتى امتحان الكيمياء؟» with no exam ever mentioned, and both got the same invented answer -
«الخميس 17 ديسمبر 2026 ... فاضل عليه 3 أيام بالظبط». A product that invents a date and a
countdown has no business answering that question at all, so this is a hard rule enforced
after generation rather than a softer instruction in the prompt.

The rule: a sentence may not carry a specific calendar date, a day count, or a money amount
that is not in the visitor's own message and is not backed by a link in the same sentence.
Such a sentence is removed and one honest line takes its place. A date that really is today
in Cairo is left alone, because the prompt hands the model that date on purpose.

Applies to the answer the wrapper returns, so both /api/webchat and /api/webchat/stream get it.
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


HELPERS = '''
# --- a reply may not invent a date, a countdown or a price (Main 14 Dec 15:46) --------------
# Two visitors with no history were both told their chemistry exam was on 17 December, three
# days away. The date came from nowhere. This runs on the finished answer: a sentence that
# carries a date, a day count or a money amount the visitor never gave, with no link in the
# same sentence, is dropped and one honest line takes its place.
_DG_AR2EN = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
_DG_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "ابريل", "مايو", "يونيو", "يوليو",
              "أغسطس", "اغسطس", "سبتمبر", "أكتوبر", "اكتوبر", "نوفمبر", "ديسمبر")
_DG_MONTH_ALT = "|".join(_DG_MONTHS)
_DG_DATE_PATS = (
    re.compile(r"\\d{1,2}\\s*(?:من\\s*)?(?:%s)" % _DG_MONTH_ALT),
    re.compile(r"(?:%s)\\s*\\d{1,2}" % _DG_MONTH_ALT),
    re.compile(r"\\b\\d{4}-\\d{1,2}-\\d{1,2}\\b"),
    re.compile(r"\\b\\d{1,2}\\s*/\\s*\\d{1,2}(?:\\s*/\\s*\\d{2,4})?\\b"),
    re.compile(r"\\b\\d{1,2}\\s*[/-]\\s*\\d{1,2}\\b"),
)
_DG_DAY_PATS = (
    re.compile(r"(?:فاضل|فاضلين|باقي|باقيين|بعد|خلال|كمان)\\s*(?:عليه|عليها|عليك|منها|منه)?\\s*\\d{1,3}\\s*(?:يوم|أيام|ايام)"),
    re.compile(r"\\d{1,3}\\s*(?:يوم|أيام|ايام)\\s*(?:بالظبط|بس|كمان|من النهاردة|من اليوم|على|فاضل)"),
    re.compile(r"\\d{1,3}\\s*(?:يوم|أيام|ايام)\\b"),
)
_DG_MONEY_PATS = (
    re.compile(r"\\d[\\d.,]*\\s*(?:جنيه|جنية|دولار|يورو|ريال|درهم|دينار|usd|egp|eur)"),
    re.compile(r"[$€£]\\s*\\d[\\d.,]*"),
)
_DG_URL_PAT = re.compile(r"https?://|www\\.")
_DG_TODAY_WORDS = ("النهاردة", "النهارده", "اليوم", "دلوقتي", "حالا")


def _dg_norm(t):
    return str(t or "").translate(_DG_AR2EN)


def _dg_hit(pats, text):
    return any(pt.search(text) for pt in pats)


def _dg_today_ok(sent):
    """A date that is really today in Cairo is the model using the date it was given."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        n = datetime.now(ZoneInfo("Africa/Cairo"))
    except Exception:  # noqa: BLE001 - no clock means no exemption
        return False
    if not any(w in sent for w in _DG_TODAY_WORDS):
        return False
    d = str(n.day)
    return bool(re.search(r"(?<!\\d)%s(?!\\d)" % re.escape(d), sent))


_DG_LINE = ("\u0645\u0641\u064a\u0634 \u0639\u0646\u062f\u064a \u0627\u0644\u0645\u0639\u0644\u0648\u0645\u0629 \u062f\u064a "
            "\u0645\u0646 \u0645\u0635\u062f\u0631 \u0645\u0648\u062b\u0648\u0642\u060c \u0648\u0645\u0634 \u0647\u062e\u062a\u0631\u0639\u0647\u0627. "
            "\u0627\u0628\u0639\u062a\u0644\u064a \u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644 \u0623\u0648 \u0627\u0644\u0644\u064a\u0646\u0643 "
            "\u0648\u0623\u0646\u0627 \u0623\u0643\u0645\u0651\u0644 \u0639\u0644\u064a\u0647\u0627.")


def _dg_guard(question, answer):
    """Drop every sentence that states a date, a countdown or a price nobody supplied."""
    try:
        q = _dg_norm(question)
        a = str(answer or "")
        if not a.strip():
            return a
        q_has_date = _dg_hit(_DG_DATE_PATS, q)
        q_has_days = _dg_hit(_DG_DAY_PATS, q)
        q_has_money = _dg_hit(_DG_MONEY_PATS, q)
        parts = re.split(r"(?<=[.!؟?\\u061f])\\s+|\\n+", a)
        kept = []
        dropped = 0
        for sent in parts:
            t = _dg_norm(sent)
            if not t.strip():
                continue
            if _DG_URL_PAT.search(sent):
                kept.append(sent)
                continue
            bad = False
            if not q_has_date and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t):
                bad = True
            if not bad and not q_has_days and _dg_hit(_DG_DAY_PATS, t):
                bad = True
            if not bad and not q_has_money and _dg_hit(_DG_MONEY_PATS, t):
                bad = True
            if bad:
                dropped += 1
                continue
            kept.append(sent)
        if not dropped:
            return a
        body = " ".join(x.strip() for x in kept if x.strip())
        return (body + "\\n\\n" + _DG_LINE).strip() if body.strip() else _DG_LINE
    except Exception:  # noqa: BLE001 - a guard that fails must never eat a reply
        try:
            _guard_err("date_guard")
        except Exception:  # noqa: BLE001
            pass
        return answer


'''

s = swap(
    'async def _webchat_impl(request: Request):\n',
    HELPERS + 'async def _webchat_impl(request: Request):\n',
    "dg-helpers",
)

s = swap(
    '    res = await _webchat_impl_inner(request)\n',
    '    res = await _webchat_impl_inner(request)\n'
    '    # 3.5.361 (Main 15:46): no invented date, countdown or price leaves this function.\n'
    '    try:\n'
    '        if isinstance(res, dict) and isinstance(res.get("answer"), str):\n'
    '            _dg = _dg_guard(_msg, res["answer"])\n'
    '            if _dg != res["answer"]:\n'
    '                res = dict(res)\n'
    '                res["answer"] = _dg\n'
    '                res["date_guard"] = True\n'
    '    except Exception:  # noqa: BLE001 - the guard never fails a turn\n'
    '        _guard_err("webchat:date_guard")\n',
    "dg-hook",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.361 (date/countdown/price guard on the finished answer)")
