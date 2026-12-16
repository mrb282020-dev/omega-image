#!/usr/bin/env python3
"""3.5.499: the style build, plus the code-level strip that makes it hold.

Main's style hunk adds three rules to the prompt: no torn ending (with short refusals explicitly
told to stay short), no bracketed numbers in prose, and the no-source sentence banned on advice
questions in every position. Measured on 3.5.498, the rule alone does not hold: the same advice
question came back «معلش، مش لاقي مصادر لحظية دلوقتي. جرب تختار مهارة بتحبها...» - the hedge is
still there in the first position. A prompt rule is a request; the answer is produced by a model
and the sentence survives it.

So this build does both: the prompt rules, and a code guard that removes a no-source sentence
from an answer to a question that never needed a live source. The guard leaves live-only
questions alone, leaves refusals that are the whole answer alone, and never empties an answer.
"""
import hashlib
import sys

BASE_MD5 = "fe3caf26aae1e25f61003a2d9fb245d7"  # served 3.5.498

BULLET_ANCHOR = """- السؤال: اسأل سؤال واحد بس لو جوابه هيغيّر النتيجة. لو الطلب واضح، نفّذ من غير سؤال.
"""
BULLET_NEW = BULLET_ANCHOR + """- ممنوع تسيب الرد واقف على كلمة أو نص جملة: لو الرد مقطوع، كمّله. ولو الرد قصير بطبيعته زي «مش عندي حاجة محدّثة عن ده دلوقتي» أو «مش عارف»، سيبه قصير زي ما هو ونقّطه، وممنوع تطوّله عشان يبقى جملة كاملة.
- أرقام المصادر بتظهر تحت الرد لوحدها: ممنوع [1] ولا أي رقم بين أقواس جوه الكلام.
"""

HEDGE_OLD = '''    "- الأسعار والأخبار والنتايج والطقس بتتغير كل لحظة: لو معاك نتايج بحث حقيقية استخدمها واذكر تاريخها، ولو مفيش نتايج قول إنك مش لاقي مصدر لحظي. متخترعش رقم ولا حدث خالص.\\n"'''
HEDGE_NEW = '''    "- الأسعار والأخبار والنتايج والطقس بتتغير كل لحظة: لو معاك نتايج بحث حقيقية استخدمها واذكر تاريخها. لو السؤال عن حاجة بتتغير ومالكش نتايج، قول في سطر واحد بس: «مش عندي حاجة محدّثة عن ده دلوقتي»، ومتخترعش رقم ولا حدث خالص.\\n"
    "- القاعدة اللي فوق دي للحاجة اللي بتتغير بس. أي سؤال نصيحة أو شرح أو بداية مالكش فيه مصدر لحظي أصلاً، والجملة دي ممنوعة في أي مكان في الرد: لا في أول سطر، ولا في نص قايمة، ولا في آخر سطر. ممنوع «مش لاقي مصادر»، «معرفش المصادر اللحظية»، «مفيش مصدر لحظي»، وأي جملة قريبة منهم. جاوب من معرفتك واقف.\\n"'''

GUARD = '''_ADVICE_HEDGE = _re.compile(
    r"(?:^|[.،\\n])\\s*(?:معلش[،,]?\\s*)?(?:مش لاقي مصادر[^.؟!\\n]*|مش لاقي مصدر لحظي[^.؟!\\n]*"
    r"|معرفش المصادر اللحظية[^.؟!\\n]*|مفيش مصدر لحظي[^.؟!\\n]*)[.؟!]?")


def _strip_advice_hedge(ans, msg=""):
    """3.5.499 (Main 14:24, 14:32): a no-source sentence on an advice question is noise.

    The prompt bans it in every position and the model still writes it - measured on 3.5.498,
    «معلش، مش لاقي مصادر لحظية دلوقتي. جرب تختار مهارة بتحبها...». A question that never needed a
    live source cannot honestly be answered with a line about missing live sources, so the line
    goes and the advice stays. A live-only question keeps its answer untouched, and a guard never
    empties an answer: if what is left is too short to be useful, the original comes back.
    """
    a = str(ans or "")
    m = str(msg or "")
    if not a.strip() or not m.strip():
        return a
    if _live_only_q(m):
        return a
    out = _ADVICE_HEDGE.sub(" ", a)
    out = _re.sub(r"[ \\t]{2,}", " ", out).strip()
    out = _re.sub(r"^[،,.\\s]+", "", out)
    if _visible_len(out) < 20:
        return a
    return out


'''

CALL_OLD = """        a = _fst('_strip_markers', _strip_markers(str(ans or "")))"""
CALL_NEW = """        a = _fst('_advice_hedge', _strip_advice_hedge(str(ans or ""), msg))
        a = _fst('_strip_markers', _strip_markers(str(ans or "")))"""

PAIRS = [
    (BULLET_ANCHOR, BULLET_NEW),
    (HEDGE_OLD, HEDGE_NEW),
    (CALL_OLD, CALL_NEW),
    ("def _final_clean(ans, msg=\"\", srcs=None):", GUARD + "def _final_clean(ans, msg=\"\", srcs=None):"),
    ('VERSION = "3.5.498"', 'VERSION = "3.5.499"'),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.498 bytes (%s)" % (path, md5))
        return 2
    for anchor, _new in PAIRS:
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR appears %d times (expected 1): %r" % (n, anchor[:70]))
            return 3
    out = src
    for anchor, new in PAIRS:
        out = out.replace(anchor, new, 1)
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: %d anchors, version 3.5.499, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
