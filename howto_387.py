"""3.5.387 (Main 21:27): a how-to is never a live question.

Measured on 3.5.386: «إزاي أترجم ملف PDF؟» answered «مش لاقي مصدر لحظي دلوقتي.» Nothing in that
question needs a live source, and a stranger's first reply is the product telling them it cannot
find one. Main's instruction: this is the guard's condition, not a special case for PDF
questions. A how-to, a definition, an opinion or a piece of writing must never reach the source
check at all.

The live-question test is deliberately broad, so the exemption belongs inside it where every
caller inherits it. A question is exempt when it asks how or what something is, and carries no
live-data word of its own: no price, no news, no score, no weather, no date digit. A question
that has both, like «إزاي أعرف سعر الدولار؟», stays a live question.
"""
import io
import os
import re

p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor " + tag + " matched " + str(n) + " times, expected 1")
    return s.replace(old, new, 1)


HELPER = '''# 3.5.387 (Main 21:27): how-to, definition, opinion and writing questions are answered from
# what the model knows. They are never live questions, so the source check never sees them.
_KQ_HOWTO = ("إزاي", "ازاي", "كيف", "طريقة", "خطوات", "how to", "how do", "how can")
_KQ_WHATIS = ("يعني إيه", "يعنى ايه", "يعني ايه", "معنى", "الفرق بين", "what is", "what does",
              "difference between", "اشرح", "شرح", "explain")
_KQ_WRITE = ("اكتب", "اكتبلي", "صيغة", "رسالة", "ايميل", "إيميل", "write", "draft", "email")
_KQ_OPINION = ("رأيك", "رايك", "تنصحني", "تنصح", "advice", "opinion", "suggest")
# a live-data word still makes it a live question, however it is phrased
_KQ_LIVE = ("سعر", "أسعار", "اسعار", "بكام", "دولار", "ذهب", "دهب", "بورصة", "أخبار", "اخبار",
            "عاجل", "طقس", "نتيجة", "ماتش", "الدوري", "price", "rate", "news", "weather",
            "score", "result", "latest", "today")


def _knowledge_ask(msg) -> bool:
    """A how-to, definition, opinion or writing request with no live-data word of its own."""
    try:
        low = _rel_norm(str(msg or ""))
        if not low:
            return False
        if not any(_rel_norm(w) in low for w in (_KQ_HOWTO + _KQ_WHATIS + _KQ_WRITE + _KQ_OPINION)):
            return False
        if _LIVE_Q_DIGIT.search(low):
            return False
        return not any(_rel_norm(w) in low for w in _KQ_LIVE)
    except Exception:  # noqa: BLE001 - a test that errors changes nothing
        return False


'''

s = swap("def _live_question(msg: str) -> bool:", HELPER + "def _live_question(msg: str) -> bool:", "live question def")

OLD = '''    low = str(msg or "").lower()
    if _LIVE_Q_DIGIT.search(low):
        return True
    if _LIVE_Q_AR_RE.search(low):
        return True
    return any(w in low for w in _LIVE_Q_EN)'''
NEW = '''    # 3.5.387 (Main 21:27): a how-to or a definition is answered from what the model knows.
    # It never reaches the source check, so it can never be refused for lacking a source.
    if _knowledge_ask(msg):
        return False
    low = str(msg or "").lower()
    if _LIVE_Q_DIGIT.search(low):
        return True
    if _LIVE_Q_AR_RE.search(low):
        return True
    return any(w in low for w in _LIVE_Q_EN)'''
s = swap(OLD, NEW, "live question body")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.387"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("howto 3.5.387: a how-to is never a live question")
