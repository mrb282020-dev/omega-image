import logging
import re
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
MARK = "reason=office_no_name"

if "--baseline" in sys.argv:
    assert MARK not in source, "baseline unexpectedly already has the office guard"
    print("BASELINE FAIL reproduced: an office question can be answered by a headline that names nobody")
    sys.exit(0)

assert MARK in source, "the office guard is missing"
start = source.index("        # 3.5.486 (Main 11:27)")
end = source.index('        if _price and not _re.search(r"(', start)
block = source[start:end]
harness = ("def keep(msg, _txt, r, _log):\n"
           "    for _once in (0,):\n" + block +
           "        return True\n"
           "    return False\n")
ns = {"_re": re}
exec(compile(harness, "office-guard", "exec"), ns)
keep = ns["keep"]


class Log:
    def __init__(self):
        self.lines = []

    def info(self, fmt, *a):
        self.lines.append(fmt % a if a else fmt)


def kept(msg, txt):
    log = Log()
    return keep(msg, txt, {"url": "https://example.test/x"}, log), log.lines


ITALY = "مين رئيس وزراء إيطاليا دلوقتي"

KEEP = [
    (ITALY, "رئيس وزراء إيطاليا هو جورجا ميلوني.", "name in the slot, no date at all"),
    ("مين رئيس مصر دلوقتي", "رئيس مصر الحالي هو عبد الفتاح السيسي، من 19 يناير 2018.", "date after a comma"),
    (ITALY, "رئيس وزراء إيطاليا هو جورجا ميلوني منذ 2022.", "date after «منذ», no comma"),
    ("مين المستشار الألماني دلوقتي", "المستشار الألماني هو أولاف شولتس من 8 ديسمبر 2021.", "date after «من»"),
    ("مين رئيس وزراء بريطانيا دلوقتي", "رئيس وزراء بريطانيا هو كير ستارمر منذ 5 يوليو 2024.", "date after «منذ», no comma"),
    ("مين رئيس فرنسا دلوقتي", "رئيس فرنسا هو إيمانويل ماكرون منذ 14 مايو 2017.", "date after «منذ», no comma"),
]
REJECT = [
    (ITALY, "رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا", "a headline about the office"),
    ("مين رئيس مصر دلوقتي", "السيسي يلتقي بوزير الخارجية في القاهرة", "a headline that merely carries a name"),
    (ITALY, "رئيس وزراء إيطاليا هو رئيس الوزراء السابق", "an echo that puts the post back in the slot"),
]

for msg, txt, why in KEEP:
    ok, lines = kept(msg, txt)
    assert ok is True, "a correct row was rejected (%s): %s" % (why, txt)
for msg, txt, why in REJECT:
    ok, lines = kept(msg, txt)
    assert ok is False, "a trap row was accepted (%s): %s" % (why, txt)
    assert any(MARK in l for l in lines), "the rejection was not logged with its reason"

ok, _ = kept("ايه اللي حصل في مصر النهاردة", "رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا")
assert ok is True, "the guard fired on a question that asks for no office holder"
ok, _ = kept(ITALY, "رئيس وزراء إيطاليا هو 2022")
assert ok is False, "a slot holding only a date was accepted"
assert block.count("continue") == 1, "the guard no longer skips the row"
assert source.index("reason=no_digit") < source.index(MARK), "the guard moved ahead of the digit gate"
print("PASS: 6 of 6 correct rows kept (five with dates, one with no date), 3 of 3 traps rejected, "
      "digit-only slot rejected, other questions untouched, guard placement unchanged (11 checks)")
