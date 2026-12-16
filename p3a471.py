"""3.5.471: ask tesseract which script it is looking at, before choosing the pass order.

Main 08:18. Measured on 3.5.470: a correctly rendered Arabic invoice (tesseract reads it perfectly
on its own, word confidence 89-96, even at 480 px) came back through /api/file as
"145 | alll | 1250 | 2026 16". "alll" is the English model reading «الله». The English pass runs
first, its garbage is confident enough to pass the filters, and the 3.5.469 rule - Arabic only when
English found nothing - therefore never fired. Garbage defeated the rule, not emptiness.

Now OSD (--psm 0) runs once per request, about 50 ms. If it says the script is Arabic the pass order
becomes ara+eng first, English as the fallback. Any OSD failure keeps the old order and is logged:
a 50 ms probe must never be able to break the analysis.

Also (Main 08:14): when the first pass CAPS, the second pass is skipped. A page that already
defeated 8 s will not be read by spending another 12 s, and the user gets the dense-page answer in
about 8 s instead of 17.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
MP = os.path.join(APP, "omega", "media_probe.py")
API = os.path.join(APP, "omega", "api.py")

src = open(MP, encoding="utf-8").read()

old = '''    capped = []
    for _pi, lang in enumerate(passes):'''
new = '''    # 3.5.471 (Main 08:18): ask tesseract which script this is before choosing the pass order.
    # English reads Arabic glyphs as confident nonsense, so "Arabic only if English found nothing"
    # never fired. OSD costs about 50 ms and any failure keeps the previous order.
    _script = ""
    try:
        _osd = pytesseract.image_to_osd(picks[0]) if picks else ""
        _m = [ln for ln in str(_osd).splitlines() if ln.strip().lower().startswith("script:")]
        _script = _m[0].split(":", 1)[1].strip() if _m else ""
    except Exception as exc:  # noqa: BLE001
        _log.info("ocr osd failed: %r - keeping the english-first order", exc)
    if _script and "arabic" in _script.lower() and "ara+eng" in passes:
        passes = ["ara+eng"] + [p for p in passes if p != "ara+eng"]
    _log.info("ocr script=%s passes=%s frames=%d", _script or "unknown", ",".join(passes), len(picks))
    capped = []
    for _pi, lang in enumerate(passes):'''
assert src.count(old) == 1, "loop head anchor"
src = src.replace(old, new)

old = '''      if _pi and lines:
          break'''
new = '''      if _pi and (lines or capped):
          # 3.5.471: a capped first pass is not an empty one. Spending another cap on the same
          # page only doubles the wait for the same answer.
          break'''
assert src.count(old) == 1, "break anchor"
src = src.replace(old, new)

open(MP, "w", encoding="utf-8").write(src)

api = open(API, encoding="utf-8").read()
assert api.count('VERSION = "3.5.470"') == 1, "version anchor"
api = api.replace('VERSION = "3.5.470"', 'VERSION = "3.5.471"')
open(API, "w", encoding="utf-8").write(api)

print("applied: OSD script detection, capped-first-pass skip, VERSION 3.5.471")
for p in (MP, API):
    b = open(p, "rb").read()
    print("%s md5 %s bytes %d" % (os.path.basename(p), hashlib.md5(b).hexdigest(), len(b)))
