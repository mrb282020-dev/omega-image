#!/usr/bin/env python3
"""3.5.498: the chat says the prices the pages print (Main 14:29).

Measured live on 3.5.497 with the three questions a customer would ask:
  «بكام حارس الشركات؟»        -> «معرفش. أقدر أوصلك بصاحب الشغل...»   (page: 499 a month)
  «بكام خدمة الأوراق والحسابات؟» -> a 25-second search, then a refusal   (page: 1,200 a month)
  «بكام فحص فيديو؟»           -> «الفيديو الواحد 200 جنيه...»          (page: 250 a scan)
/services promises «السعر اللي مكتوب هنا هو نفس السعر اللي أوميجا بيقوله في المحادثة», so the
chat broke a promise the page makes to a paying customer.

Why it happened: the three products are not in SERVICE_CATALOG, so they never reach the prompt's
price list, and _self_price_answer only fires when the question carries a self word («أسعارك»,
«خدماتك»). «بكام حارس الشركات» carries neither, so it went to the model, which does not know.

Two changes:
  1. The three products enter SERVICE_CATALOG under the names customers use, with the page's own
     figures. The video production entry stays exactly as it is - the check is a different
     service that happens to share a word.
  2. A price question that names a catalog service is answered from the catalog, with no self
     word required. The ambiguous case («بكام فيديو؟») must name both or ask which, never pick.
"""
import hashlib
import sys

BASE_MD5 = "f47014558bfd1d1319f741101c2be383"  # served 3.5.497

CATALOG_ANCHOR = '''    {"name": "توليد الصور", "price_text": "جوه الخطط، مفيش سعر منفصل.",
     "line": _IMAGE_GEN_LINE,
     "words": ("توليد الصور", "توليد صور", "توليد صورة"), "order": "", "kind": "plan"},
)'''
CATALOG_NEW = '''    {"name": "توليد الصور", "price_text": "جوه الخطط، مفيش سعر منفصل.",
     "line": _IMAGE_GEN_LINE,
     "words": ("توليد الصور", "توليد صور", "توليد صورة"), "order": "", "kind": "plan"},
    # 3.5.498 (Main 14:29): the three products the pages sell, under the names a customer uses,
    # with the page's own figures. They were on /business/* and in /services and in no table the
    # chat could read, so «بكام حارس الشركات؟» was answered «معرفش» while the page printed 499.
    {"name": "حارس الشركات",
     "price_text": "499 جنيه في الشهر، بمراقبة كل ساعة وتنبيه واتساب وتقرير أسبوعي.",
     "line": "حارس الشركات 499 جنيه في الشهر: مراقبة كل ساعة، تنبيه على واتساب، وتقرير أسبوعي.",
     "words": ("حارس الشركات", "حارس الشركات الصغيرة", "مراقبة الموقع", "حارس الموقع"),
     "order": "عايز حارس الشركات", "kind": "priced"},
    {"name": "الأوراق والحسابات",
     "price_text": "1,200 جنيه في الشهر، لحد 100 ورقة.",
     "line": "الأوراق والحسابات 1,200 جنيه في الشهر، لحد 100 ورقة، وفاتورة نموذج جاهزة.",
     "words": ("الأوراق والحسابات", "الاوراق والحسابات", "خدمة الأوراق", "الحسابات والمستندات"),
     "order": "عايز خدمة الأوراق والحسابات", "kind": "priced"},
    {"name": "فاحص المحتوى",
     "price_text": "250 جنيه للفحص، أو 10 فحوصات بـ2,000 جنيه.",
     "line": "فحص الفيديو أو الصورة 250 جنيه، أو 10 فحوصات بـ2,000 جنيه. ده غير تصوير الفيديو، "
             "اللي هو 200 جنيه للفيديو الواحد.",
     "words": ("فاحص المحتوى", "فحص فيديو", "فحص الفيديو", "فحص صورة", "فحص المحتوى"),
     "order": "عايز فحص محتوى", "kind": "priced"},
)'''

SELF_ANCHOR = '''        if not (_price and _self):
            return None
        return _self_price_text()'''
SELF_NEW = '''        if not _price:
            return None
        # 3.5.498 (Main 14:29): a price question that names a service we sell is answered from
        # the table, with no self word needed. «بكام حارس الشركات؟» carries no «أسعارك», and it
        # went to the model, which answered «معرفش» while the page printed 499.
        if not _self:
            _hit = _catalog_hits(low)
            if _hit:
                return _catalog_price_answer(_hit, low)
            return None
        return _self_price_text()'''

HELPERS = '''def _catalog_hits(low: str):
    """The catalog rows a normalised message names, in catalog order."""
    _out = []
    for _row in SERVICE_CATALOG:
        for _w in (_row.get("words") or ()):
            try:
                _nw = _rel_norm(_w)
            except Exception:  # noqa: BLE001 - a word that will not normalise is skipped
                _nw = str(_w or "")
            if _nw and _nw in low:
                _out.append(_row)
                break
    return _out


def _catalog_price_answer(rows, low=""):
    """One service: its own line. Two or more: name both, or ask - never pick one silently.

    3.5.498 (Main 14:29): «بكام فيديو؟» could mean production or a content check, and guessing
    wrong costs a customer's trust in the first message. The answer names both with their
    prices, so the customer chooses.
    """
    if len(rows) == 1:
        _one = str(rows[0].get("line") or rows[0].get("price_text") or "").strip()
        # 3.5.498: «بكام فيديو؟» names production, but the check shares the word. Naming both in
        # one line keeps the production price reachable and still tells the customer the other
        # thing exists, so the guess cannot cost them a wrong figure.
        if str(rows[0].get("name") or "") == "فيديو" and "فحص" not in str(low or ""):
            for _r in SERVICE_CATALOG:
                if str(_r.get("name") or "") == "فاحص المحتوى":
                    _one += (" ولو تقصد فحص الفيديو أو الصورة، فده %s"
                             % str(_r.get("price_text") or "").rstrip("."))
                    break
        return _one
    _lines = [str(r.get("line") or r.get("price_text") or "").strip() for r in rows[:3]]
    return ("فيه أكتر من حاجة بالاسم ده، وكل واحدة سعرها مختلف: " + " | ".join(_lines)
            + " تحب أنهي واحدة؟")


'''

PAIRS = [
    (CATALOG_ANCHOR, CATALOG_NEW),
    (SELF_ANCHOR, SELF_NEW),
    ("def _self_price_answer(msg):", HELPERS + "def _self_price_answer(msg):"),
    ('VERSION = "3.5.497"', 'VERSION = "3.5.498"'),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.497 bytes (%s)" % (path, md5))
        return 2
    for anchor, _new in PAIRS:
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR appears %d times (expected 1): %r" % (n, anchor[:70]))
            return 3
    out = src
    for anchor, new in PAIRS:
        out = out.replace(anchor, new, 1)
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: %d anchors, version 3.5.498, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
