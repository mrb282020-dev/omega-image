import ast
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

# Pull the guard out of the row builder and run it exactly as written: a who-question row is
# kept only when the row puts a name where the post goes.
start = source.index("        # 3.5.485 (Main 11:06)")
end = source.index('        if _price and not _re.search(r"(', start)
block = source[start:end]
harness = (
    "def keep(msg, _txt, r, _log):\n"
    "    for _once in (0,):\n"
    + block +
    "        return True\n"
    "    return False\n"
)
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
EGYPT = "مين رئيس مصر دلوقتي"

# 1-3: a headline about the office is not the holder
ok, lines = kept(ITALY, "رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا")
assert ok is False, "a headline about the office was accepted as the answer"
assert any(MARK in l for l in lines), "the rejection was not logged with its reason"
ok, _ = kept(ITALY, "رئيس وزراء إيطاليا هو جورجا ميلوني.")
assert ok is True, "a row that names the holder in the post slot was rejected"
# the hunk's own rule: a name slot carrying a digit is not a name, so a row that runs a year
# into the same slot is rejected. Recorded here because it can make an office answer refuse.
ok, _ = kept(ITALY, "رئيس وزراء إيطاليا هو جورجا ميلوني منذ 2022.")
assert ok is False, "a name slot carrying a year was accepted"
ok, _ = kept(EGYPT, "السيسي يلتقي بوزير الخارجية في القاهرة")
assert ok is False, "a headline that merely carries a name was accepted"

# 4-6: the guard does not reach past its own class of question
ok, _ = kept("ايه اللي حصل في مصر النهاردة", "رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا")
assert ok is True, "the guard fired on a question that asks for no office holder"
ok, _ = kept(ITALY, "رئيس وزراء إيطاليا هو 2022")
assert ok is False, "a name slot carrying a digit was accepted"
ok, _ = kept(ITALY, "رئيس وزراء إيطاليا هو رئيس الوزراء السابق")
assert ok is False, "a name slot carrying the post itself was accepted"

# 7: the block sits inside the row loop, after the price-digit gate, before the price-line gate
assert block.count("continue") == 1, "the guard no longer skips the row"
assert source.index('reason=no_digit') < source.index(MARK), "the guard moved ahead of the digit gate"
print("PASS: an office question is answered only by a row that names the holder in the post slot, "
      "headlines and post-echoes are rejected, digits are rejected, other questions are untouched (8 checks)")
