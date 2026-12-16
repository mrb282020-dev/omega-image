import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3579357
BASE_MD5 = "ed3ead55f6be6fe6725fe5815f72f40b"
LIVE_ONLY_MD5 = "b3a504b776df8f6fdd64bcf061e51ac3"      # base + 483-hunk-live.diff
PETROL_ONLY_MD5 = "1bbf24b5435fca46e5e40cc823373972"    # base + 483-hunk-petrol.diff
FINAL_MD5 = "b057c36234db9d77206a6228ca5416f7"

LIVE_OLD = '    return bool(_LIVE_ONLY_RE.search(m))\n'
LIVE_NEW = '    if _LIVE_ONLY_RE.search(m):\n        return True\n    # 3.5.484 (Main 10:57): «ايه اللي حصل في مصر النهاردة» was answered from general knowledge -\n    # «مفيش أحداث استثنائية أو تاريخية مسجلة في مصر» - a claim about the present with nothing\n    # behind it. A question about what happened today or yesterday is a live question whatever\n    # else it carries: it gets a probe, and a refusal in the news words when the probe is empty.\n    return bool(_re.search(r"(النهاردة|النهارده|اليوم|امبارح|أمس)", m)\n                and _re.search(r"(حصل|بيحصل|أحداث|احداث|أخبار|اخبار|جديد|جديدة|جديده)", m))\n'
PETROL_OLD = '    words = [w for w in _re.split(r"\\s+", _rel_norm(m)) if w and w not in _PRICE_FILLER]\n'
PETROL_NEW = '    # 3.5.445: «كام سعر البنزين في مصر دلوقتي» was answered «على جوميا مصر النهاردة: أقل سعر ظاهر\n    # لـ «البنزين» 1,061 جنيه» - a fuel price taken from a shop listing for something whose name\n    # happens to contain the word. Fuel, gas, water and power are set by the state or the utility,\n    # not sold on a marketplace, so a listing is never their price.\n    if _re.search(r"بنزين|سولار|مازوت|كيروسين|بوتاجاز|أنبوبة|انبوبة|غاز طبيعي|غاز طبيعى|"\n                  r"كهرباء|عداد مياه|تعريفة المياة|تعريفة المياه|تذكرة المترو", m):\n        logging.getLogger("omega.core").info(\n            "merchant price skipped: utility or fuel ask %s", _evt("merchant_price", "NS007"))\n        return {}\n    words = [w for w in _re.split(r"\\s+", _rel_norm(m)) if w and w not in _PRICE_FILLER]\n'


def md5(b):
    return hashlib.md5(b).hexdigest()


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), md5(base)) == (BASE_LEN, BASE_MD5), "wrong release base: %s" % md5(base)
    src = base.decode("utf-8")

    for name, old, new, want in (("live", LIVE_OLD, LIVE_NEW, LIVE_ONLY_MD5),
                                 ("petrol", PETROL_OLD, PETROL_NEW, PETROL_ONLY_MD5)):
        assert src.count(old) == 1, "%s hunk anchor count %d" % (name, src.count(old))
        alone = md5(src.replace(old, new, 1).encode("utf-8"))
        assert alone == want, "%s hunk alone gives %s, expected %s" % (name, alone, want)

    out = src.replace(LIVE_OLD, LIVE_NEW, 1).replace(PETROL_OLD, PETROL_NEW, 1)
    assert out.count('VERSION = "3.5.483"') == 1
    out = out.replace('VERSION = "3.5.483"', 'VERSION = "3.5.484"', 1)
    ast.parse(out)
    data = out.encode("utf-8")
    if FINAL_MD5 != "__FINAL__":
        assert md5(data) == FINAL_MD5, "final md5 %s, expected %s" % (md5(data), FINAL_MD5)
    p.write_bytes(data)
    print("release api.py", len(data), md5(data))


main()
