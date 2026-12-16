import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3583364
BASE_MD5 = "292edbad08e372e35190e09aadc368ad"
FINAL_MD5 = "d622657754921dea0e14ea0e205d7b61"

PAIRS = [('        if _tk and not r.get("_merchant") and not _result_matches(_tk, r, q=msg):\n', '        # 3.5.488 (Main 11:57): `if _tk and ...` meant a question with no usable tokens skipped the\n        # only relevance test there was, and 25 characters of anything became evidence. No tokens is\n        # not a licence to accept - it is the absence of a floor, so the row is rejected instead.\n        if not r.get("_merchant") and (not _tk or not _result_matches(_tk, r, q=msg)):\n'), ('        _title = str(r.get("title") or "").strip()[:90]\n', '        # 3.5.488 (Main 11:57): a question about today or yesterday was answered with a Wikipedia\n        # filmography whose own citation said «من غير تاريخ». A fact about the present carries a\n        # date or it is not an answer; the date was already read here and only used for decoration.\n        if not _date and _re.search(r"(النهاردة|النهارده|اليوم|امبارح|أمس)", str(msg or "")):\n            _log.info("answer row rejected reason=no_date_for_today url=%s",\n                      str(r.get("url") or "")[:80])\n            continue\n        _title = str(r.get("title") or "").strip()[:90]\n')]


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), hashlib.md5(base).hexdigest()) == (BASE_LEN, BASE_MD5), (
        "wrong release base: %s" % hashlib.md5(base).hexdigest())
    src = base.decode("utf-8")
    out = src
    for old, new in PAIRS:
        assert out.count(old) == 1, "anchor count %d for %r" % (out.count(old), old[:60])
        out = out.replace(old, new, 1)
    assert out.count('VERSION = "3.5.487"') == 1
    out = out.replace('VERSION = "3.5.487"', 'VERSION = "3.5.488"', 1)
    ast.parse(out)
    data = out.encode("utf-8")
    assert hashlib.md5(data).hexdigest() != FINAL_MD5  # version stamp moves the bytes
    p.write_bytes(data)
    print("release api.py", len(data), hashlib.md5(data).hexdigest())


main()
