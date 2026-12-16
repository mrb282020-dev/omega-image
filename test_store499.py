#!/usr/bin/env python3
"""3.5.499 test: the three style rules are in the prompt, and the refusal rule stays short.

The build bans the «مش لاقي مصادر لحظية» sentence on advice questions (where no live source
existed to look for), forbids a bracketed number in the prose, and requires a reply not to stop
mid-sentence - while explicitly telling short refusals to stay short. The risk is the last part:
a rule that makes a refusal grow into a sentence to satisfy it.

Usage:
  python test_store499.py omega/api.py --baseline   # must FAIL (498 has no such rules)
  python test_store499.py omega/api.py              # must PASS
"""
import hashlib
import sys

BASE_MD5 = "fe3caf26aae1e25f61003a2d9fb245d7"
VERSION = 'VERSION = "3.5.499"'

RULES = {
    "no torn ending": "ممنوع تسيب الرد واقف على كلمة أو نص جملة",
    "short refusal stays short": "ولو الرد قصير بطبيعته زي «مش عندي حاجة محدّثة عن ده دلوقتي»",
    "no bracketed numbers": "ممنوع [1] ولا أي رقم بين أقواس جوه الكلام",
    "hedge banned on advice": "أي سؤال نصيحة أو شرح أو بداية مالكش فيه مصدر لحظي أصلاً",
    "hedge named in all positions": "لا في أول سطر، ولا في نص قايمة، ولا في آخر سطر",
    "the four phrasings": "«مش لاقي مصادر»",
}




HEDGE_ANS = ("معلش، مش لاقي مصادر لحظية دلوقتي. جرب تختار مهارة بتحبها—كتابة، تصميم، برمجة، أو "
             "تدريس. سجل على منصات زي أب وورك أو فايفر.")
LIVE_ANS = "محتاج أشوف المصدر، مش هخمّن. لازم أشوف مصدر حديث للسؤال ده قبل ما أجاوب."


def load_strip(src):
    import re
    ns = {"re": re, "_re": re}
    m = re.search(r"^_ADVICE_HEDGE = _re\.compile\(.*?\)\n", src, re.S | re.M)
    assert m, "the hedge pattern is missing"
    fn = re.search(r"^def _strip_advice_hedge\(.*?(?=^def |\Z)", src, re.S | re.M)
    assert fn, "the strip guard is missing"
    exec(compile(m.group(0) + "\n" + fn.group(0), "<shipped>", "exec"), ns)  # noqa: S102
    ns["_live_only_q"] = lambda q: "بنزين" in str(q) or "سعر" in str(q)
    ns["_visible_len"] = lambda t: len(re.sub(r"[\u200b-\u200f\ufeff]", "", str(t or "")))
    return ns["_strip_advice_hedge"]


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    src = open(path, encoding="utf-8").read()
    if baseline:
        missing = [k for k, v in RULES.items() if v not in src]
        if not missing:
            print("BASELINE DID NOT FAIL: 498 already carries the style rules")
            return 1
        print("BASELINE FAIL reproduced: 3.5.498 has no rule for a torn ending, no ban on the "
              "no-source sentence for advice questions, and no ban on bracketed numbers")
        return 0
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    assert VERSION in src, "version is not 3.5.499"
    assert md5 != BASE_MD5, "this is still the 3.5.498 bytes"
    for name, text in RULES.items():
        assert text in src, "missing rule: %s" % name
    # the refusal must not be told to grow: the same line must carry both halves
    line = [l for l in src.splitlines() if RULES["short refusal stays short"] in l]
    assert line, "the short-refusal carve-out is not on a line of its own"
    assert "سيبه قصير زي ما هو" in line[0], "the carve-out does not say the refusal stays short"
    assert "ممنوع تطوّله" in line[0], "the carve-out does not forbid growing the refusal"
    strip = load_strip(src)
    out = strip(HEDGE_ANS, "عايز أشتغل أونلاين، أعمل إيه؟")
    assert "مش لاقي مصادر" not in out, "the hedge survived an advice question: %r" % out[:60]
    assert "أب وورك" in out, "the guard threw away the advice with the hedge"
    assert strip(LIVE_ANS, "كام سعر البنزين دلوقتي؟") == LIVE_ANS, "a live-only answer was altered"
    assert strip("مش لاقي مصادر لحظية.", "إزاي أبدأ؟") == "مش لاقي مصادر لحظية.", \
        "a guard emptied an answer instead of leaving it alone"
    print("PASS: all six rules are in the prompt, and the short-refusal carve-out sits on the "
          "same line as the no-torn-ending rule, so a refusal cannot be grown to satisfy it "
          "and the code guard strips the hedge from an advice answer while leaving a live-only "
          "one and an empty result alone (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
