import re
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
MARK = "reason=office_no_name"
DEF_MARK = "reason=office_definition"

ITALY = "مين رئيس وزراء إيطاليا دلوقتي"

# the row that actually broke Italy: a Wikipedia definition of the word, not a holder
ITALY_ROW = {"title": "رئيس - ويكيبيديا", "url": "https://ar.wikipedia.org/wiki/رئيس",
             "snippet": "الرئيس هو لقب يستخدم ليدل على منصب القيادة لمنظمة ، أو شركة ، أو جماعة ، "
                        "أو نادي ، أو نقابة ، أو جامعة ، أو بلد أو أي قسم/جزء من تلك المنظمة."}

KEEP = [
    (ITALY, {"title": "جورجا ميلوني", "snippet": "رئيس وزراء إيطاليا هو جورجا ميلوني."},
     "name in the slot, no date at all"),
    ("مين رئيس مصر دلوقتي",
     {"title": "رئيس مصر", "snippet": "رئيس مصر الحالي هو عبد الفتاح السيسي، من 19 يناير 2018."},
     "Wikidata answer for Egypt"),
    (ITALY, {"title": "جورجا ميلوني", "snippet": "رئيس وزراء إيطاليا هو جورجا ميلوني منذ 2022."},
     "date after «منذ», no comma"),
    ("مين المستشار الألماني دلوقتي",
     {"title": "أولاف شولتس",
      "snippet": "المستشار الألماني الحالي هو أولاف شولتس. الأخبار المذكورة بتشير لمنصبه في سياق "
                 "تصريحاته السياسية الأخيرة بخصوص روسيا والصين والاقتصاد [1] [2] [3]."},
     "the Germany answer this build fixed"),
    ("مين رئيس وزراء بريطانيا دلوقتي",
     {"title": "رئيس وزراء المملكة المتحدة",
      "snippet": "رئيس وزراء المملكة المتحدة الحالي هو أندي بيرنهام، من 20 يوليو 2026."},
     "Wikidata answer for Britain"),
]
REJECT = [
    (ITALY, ITALY_ROW, "a definition of the post"),
    (ITALY, {"title": "إيطاليا", "snippet": "رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا"},
     "a headline about the office"),
    ("مين رئيس مصر دلوقتي", {"title": "لقاء", "snippet": "السيسي يلتقي بوزير الخارجية في القاهرة"},
     "a headline that merely carries a name"),
    (ITALY, {"title": "إيطاليا", "snippet": "رئيس وزراء إيطاليا هو رئيس الوزراء السابق"},
     "an echo that puts the post back in the slot"),
]


def guard(patched):
    start = source.index("        # 3.5.486 (Main 11:27)")
    end = source.index('        if _price and not _re.search(r"(', start)
    block = source[start:end]
    harness = ("def keep(msg, _txt, r, _log):\n"
               "    for _once in (0,):\n" + block +
               "        return True\n"
               "    return False\n")
    ns = {"_re": re}
    exec(compile(harness, "office-guard", "exec"), ns)
    return ns["keep"], block


class Log:
    def __init__(self):
        self.lines = []

    def info(self, fmt, *a):
        self.lines.append(fmt % a if a else fmt)


keep, block = guard(True)


def run(msg, row):
    log = Log()
    txt = str(row.get("snippet") or "").strip() or str(row.get("title") or "")
    return keep(msg, txt, row, log), log.lines


if "--baseline" in sys.argv:
    assert DEF_MARK not in source, "baseline unexpectedly already rejects definitions"
    ok, _ = run(ITALY, ITALY_ROW)
    assert ok is True, "baseline unexpectedly rejects the definition row"
    print("BASELINE FAIL reproduced: the Wikipedia definition of «رئيس» is accepted as the holder")
    sys.exit(0)

assert DEF_MARK in source, "the definition guard is missing"
for msg, row, why in KEEP:
    ok, lines = run(msg, row)
    assert ok is True, "a row that works was eaten (%s): %s" % (why, row.get("snippet")[:60])
for msg, row, why in REJECT:
    ok, lines = run(msg, row)
    assert ok is False, "a bad row was accepted (%s): %s" % (why, row.get("snippet")[:60])
    assert any(MARK in l or DEF_MARK in l for l in lines), "the rejection was not logged with its reason"
ok, _ = run("نتيجة مباراة الزمالك امبارح",
            {"title": "الزمالك", "snippet": "آخر ماتش مسجل للزمالك بتاريخ 2026-12-09، والنتيجة 1-1."})
assert ok is True, "the Zamalek control was touched"
assert block.count("continue") == 2, "the guard no longer skips the row on both conditions"
print("PASS: the definition row is rejected, the four other traps are rejected, five working rows "
      "and the control are untouched (11 checks)")
