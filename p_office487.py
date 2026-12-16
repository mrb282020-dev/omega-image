import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3582346
BASE_MD5 = "129c438378798d803d8c5b291d19e101"
FINAL_MD5 = "__FINAL__"

OLD = '                               str(msg or ""))):\n            _nm = _re.search(r"(?:هو|هي)\\s+([^،.؛:\\n]{3,40}?)(?=\\s+(?:من|منذ)\\s|[،.؛:\\n]|$)", _txt)\n'
NEW = '                               str(msg or ""))):\n            # 3.5.487 (Main 11:38): a row that defines the post is not a holder. The Italy row\n            # was «رئيس - ويكيبيديا — الرئيس هو لقب يستخدم ليدل على منصب القيادة...»: the title is\n            # the bare post word and the snippet defines it, so «لقب يستخدم...» filled the name\n            # slot and passed a name check that only looks for a digit or the post again.\n            _row_title = str(r.get("title") or "").strip()\n            if (_re.match(r"^(?:رئيس|رئيسة|وزير|وزيرة|ملك|أمير|محافظ|سفير|مستشار|حاكم|قائد|منصب)"\n                          r"\\s*(?:[-–—].*)?$", _row_title)\n                    or _re.search(r"(?:^|\\s)(?:لقب|منصب|يُستخدم|يستخدم|تعريف|يُطلق|يطلق)(?:\\s|$)", _txt)):\n                _log.info("answer row rejected reason=office_definition url=%s",\n                          str(r.get("url") or "")[:80])\n                continue\n            _nm = _re.search(r"(?:هو|هي)\\s+([^،.؛:\\n]{3,40}?)(?=\\s+(?:من|منذ)\\s|[،.؛:\\n]|$)", _txt)\n'


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), hashlib.md5(base).hexdigest()) == (BASE_LEN, BASE_MD5), (
        "wrong release base: %s" % hashlib.md5(base).hexdigest())
    src = base.decode("utf-8")
    assert src.count(OLD) == 1, "anchor count %d" % src.count(OLD)
    out = src.replace(OLD, NEW, 1)
    assert out.count('VERSION = "3.5.486"') == 1
    out = out.replace('VERSION = "3.5.486"', 'VERSION = "3.5.487"', 1)
    ast.parse(out)
    data = out.encode("utf-8")
    if FINAL_MD5 != "__FINAL__":
        assert hashlib.md5(data).hexdigest() == FINAL_MD5, "final md5 %s" % hashlib.md5(data).hexdigest()
    p.write_bytes(data)
    print("release api.py", len(data), hashlib.md5(data).hexdigest())


main()
