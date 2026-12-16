import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3580923
BASE_MD5 = "b057c36234db9d77206a6228ca5416f7"
FINAL_MD5 = "__FINAL__"

OLD = '        if _price and not _re.search(r"\\d", _txt):\n            _log.info("answer row rejected reason=no_digit url=%s", str(r.get("url") or "")[:80])\n            continue\n'
NEW = '        if _price and not _re.search(r"\\d", _txt):\n            _log.info("answer row rejected reason=no_digit url=%s", str(r.get("url") or "")[:80])\n            continue\n        # 3.5.486 (Main 11:27): «مين رئيس وزراء إيطاليا دلوقتي» was answered with a headline,\n        # «رئيسة وزراء إيطاليا: انعدام الأمن يتصدر أولوياتنا», and a card. The row carried the\n        # post and named nobody. A who-question about a post is answered from a row only when the\n        # row puts a name where the post goes. The name slot ends at a comma, «من», «منذ» or the\n        # end of the sentence, so a date that follows the name is not read as part of it, and a\n        # row that runs the post back into the slot is still rejected.\n        if (_re.search(r"(مين|من هو|من هي|who is|who\'s)", str(msg or ""), _re.I)\n                and _re.search(r"رئيس|رئيسة|وزير|وزيرة|ملك|أمير|أمين عام|محافظ|سفير|مستشار|حاكم|قائد",\n                               str(msg or ""))):\n            _nm = _re.search(r"(?:هو|هي)\\s+([^،.؛:\\n]{3,40}?)(?=\\s+(?:من|منذ)\\s|[،.؛:\\n]|$)", _txt)\n            if (not _nm or _re.search(r"\\d", _nm.group(1)) or _re.search(\n                    r"رئيس|رئيسة|وزير|وزيرة|ملك|أمير|محافظ|سفير|مستشار|حاكم|قائد", _nm.group(1))):\n                _log.info("answer row rejected reason=office_no_name url=%s",\n                          str(r.get("url") or "")[:80])\n                continue\n'


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), hashlib.md5(base).hexdigest()) == (BASE_LEN, BASE_MD5), (
        "wrong release base: %s" % hashlib.md5(base).hexdigest())
    src = base.decode("utf-8")
    assert src.count(OLD) == 1, "anchor count %d" % src.count(OLD)
    out = src.replace(OLD, NEW, 1)
    assert out.count('VERSION = "3.5.484"') == 1
    out = out.replace('VERSION = "3.5.484"', 'VERSION = "3.5.486"', 1)
    ast.parse(out)
    data = out.encode("utf-8")
    if FINAL_MD5 != "__FINAL__":
        assert hashlib.md5(data).hexdigest() == FINAL_MD5, "final md5 %s" % hashlib.md5(data).hexdigest()
    p.write_bytes(data)
    print("release api.py", len(data), hashlib.md5(data).hexdigest())


main()
