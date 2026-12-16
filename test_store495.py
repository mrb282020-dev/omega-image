#!/usr/bin/env python3
"""3.5.495 test: the product recognises its own approved refusal, and only refusals.

On 3.5.494 «كام سعر البنزين في مصر دلوقتي» shipped the approved refusal with two source cards
under it, because `_REFUSAL_STEMS` did not contain the words that refusal is made of. The guards
keyed on `_is_refusal_text` therefore treated it as an answer. The risk of this fix is the other
direction: a stem that matches real answers would strip cards from good ones, which looks like
"the site stopped showing sources".

Usage:
  python test_store495.py omega/api.py --baseline   # must FAIL
  python test_store495.py omega/api.py              # must PASS
"""
import hashlib
import re
import sys

BASE_MD5 = "79df49f54738c71269f86851315a7313"
VERSION = 'VERSION = "3.5.495"'
REFUSAL = "محتاج أشوف المصدر، مش هخمّن. سعر البنزين بيتغير كل شوية، فالأضمن تشوف المحطة أو موقع الوزارة."
ANSWERS = [
    "الفيديو الواحد 200 جنيه، وباكج 4 فيديوهات بـ700.",
    "دولار النهاردة 48.25 جنيه في البنك المركزي.",
    "نتيجة مباراة ريال مدريد امبارح كانت 2-1.",
]


def grab(src, name):
    m = re.search(r"^def %s\(.*?(?=^def |\Z)" % re.escape(name), src, re.S | re.M)
    return m.group(0) if m else ""


def load(src):
    """Exec the shipped stems, head regex and _is_refusal_text exactly as they sit in the file."""
    start = src.index("_REFUSAL_STEMS = (")
    fn_at = src.index("def _is_refusal_text")
    nxt = src.index("\ndef ", fn_at + 10)
    chunk = src[start:nxt]
    ns = {"re": re, "_re": re, "logging": __import__("logging")}
    exec(compile(chunk, "<shipped>", "exec"), ns)  # noqa: S102 - the file under test
    return ns


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    src = open(path, encoding="utf-8").read()
    if baseline:
        ns = load(src)
        if ns["_is_refusal_text"](REFUSAL):
            print("BASELINE DID NOT FAIL: 494 already recognises the refusal")
            return 1
        print("BASELINE FAIL reproduced: on 494 _is_refusal_text says the approved refusal is not "
              "a refusal, so every guard keyed on it treats it as an answer")
        return 0
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    assert VERSION in src, "version is not 3.5.495"
    assert md5 != BASE_MD5, "this is still the 3.5.494 bytes"
    ns = load(src)
    assert ns["_is_refusal_text"](REFUSAL), "the approved refusal is still not recognised"
    for a in ANSWERS:
        assert not ns["_is_refusal_text"](a), "a real answer was called a refusal: %r" % a[:40]
    print("PASS: the approved refusal is recognised, three real answers are not, so cards stay "
          "on answers and come off refusals (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
