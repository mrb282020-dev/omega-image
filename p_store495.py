#!/usr/bin/env python3
"""3.5.495: recognise the product's own approved refusal (Main 13:56).

_LIVE_REFUSAL starts «محتاج أشوف المصدر، مش هخمّن» and matched no stem, so _is_refusal_text said
"not a refusal" and every guard keyed on it treated a refusal as an answer - including 3.5.051's
rule that a refusal never carries a source card. On 3.5.494 «كام سعر البنزين في مصر دلوقتي»
shipped that refusal with two cards under it.
"""
import hashlib
import sys

BASE_MD5 = "79df49f54738c71269f86851315a7313"
OLD = '                  "مش قادر أعمل ده من هنا", "مش معايا أسعار الخدمات دي")'
NEW = ('                  "مش قادر أعمل ده من هنا", "مش معايا أسعار الخدمات دي",\n'
       '                  # 3.5.495 (Main 13:56): the refusal the product writes itself was not in\n'
       '                  # this list, so the guards that read it treated a refusal as an answer.\n'
       '                  "محتاج أشوف المصدر", "مش هخمّن")')


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.494 bytes (%s)" % (path, md5))
        return 2
    if src.count(OLD) != 1:
        print("ANCHOR appears %d times (expected 1)" % src.count(OLD))
        return 3
    out = src.replace(OLD, NEW).replace('VERSION = "3.5.494"', 'VERSION = "3.5.495"')
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: version 3.5.495, md5 %s" % (path, hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
