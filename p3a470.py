"""3.5.470: a capped OCR pass must never read as "no text".

Main 07:58, after the measured curve on 3.5.469: one line of 90 px text answered in 2.0-2.4 s and
read 5/5, while a page of 32 small lines cost 8.7-8.8 s and returned "no text" 5/5. The cause was
OCR_PER_FRAME_S = 4.0: tesseract was killed at four seconds, the exception was swallowed by
`continue`, and a killed pass looked exactly like an empty page.

Now: the English pass gets OCR_FIRST_S = 8.0 s; the Arabic pass runs only when the first found
nothing and gets OCR_SECOND_S = 12.0 s. Every capped pass is recorded with its name and cap, logged,
and carried out to describe_ar, which says the page is dense instead of claiming there is no text.
If both passes cap, that is its own log line: a page that defeats 8 s and 12 s says something about
the pipeline, not about the photo.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
MP = os.path.join(APP, "omega", "media_probe.py")
API = os.path.join(APP, "omega", "api.py")

src = open(MP, encoding="utf-8").read()

# 1. logging, so a capped pass is greppable in the service log
old = "import json\nimport os\n"
new = "import json\nimport logging\nimport os\n"
assert src.count(old) == 1, "import anchor"
src = src.replace(old, new)
old = "import time\n"
new = 'import time\n\n_log = logging.getLogger("omega.media")\n'
assert src.count(old) == 1, "time import anchor"
src = src.replace(old, new, 1)

# 2. staged caps
old = "OCR_PER_FRAME_S = 4.0            # tesseract gets four seconds a frame, then it is dropped"
new = ("OCR_FIRST_S = 8.0                # 3.5.470: first (English) pass; one line finishes well inside this\n"
       "OCR_SECOND_S = 12.0              # 3.5.470: the Arabic pass, only when the first pass found nothing\n"
       "OCR_PER_FRAME_S = OCR_FIRST_S    # the old name, kept so nothing else breaks")
assert src.count(old) == 1, "cap constant anchor"
src = src.replace(old, new)

# 3. the pass loop: staged cap, and a capped pass is recorded instead of swallowed
old = '''    for lang in passes:
      # 3.5.469 (Main 07:43): the Arabic pass runs only when the English pass found nothing,
      # which is what the 3.4.970 comment above has always said. Measured cost of running both
      # on every image: 8.3-8.9 s of OCR, 94-99% of the whole request.
      if lang != "eng" and lines:
          break
      for f in picks:'''
new = '''    capped = []
    for _pi, lang in enumerate(passes):
      # 3.5.470 (Main 07:58): the first pass gets OCR_FIRST_S, the Arabic pass only runs when the
      # first found nothing and gets OCR_SECOND_S. A pass that is killed by its cap is recorded,
      # never silently treated as an empty page.
      if _pi and lines:
          break
      _cap = OCR_FIRST_S if _pi == 0 else OCR_SECOND_S
      for f in picks:'''
assert src.count(old) == 1, "pass loop anchor"
src = src.replace(old, new)

old = '''        except Exception:  # noqa: BLE001
            continue'''
new = '''        except Exception as exc:  # noqa: BLE001
            if "timeout" in str(exc).lower():
                capped.append({"pass": lang, "cap_s": _cap})
                _log.warning("ocr pass capped: pass=%s cap=%.0fs frame=%s", lang, _cap,
                             os.path.basename(f))
            continue'''
assert src.count(old) == 1, "ocr except anchor"
src = src.replace(old, new)

# 4. return the capped record, and log the case where everything capped
old = '''    return "\\n".join(lines), lines, int((time.time() - t0) * 1000), ""'''
new = '''    if capped and not lines:
        _log.warning("ocr capped with no text: passes=%s - the pipeline, not the photo",
                     ",".join("%s@%.0fs" % (c["pass"], c["cap_s"]) for c in capped))
    return "\\n".join(lines), lines, int((time.time() - t0) * 1000), "", capped'''
assert src.count(old) == 1, "return anchor"
src = src.replace(old, new)

old = '''        return "", [], 0, "ocr unavailable: %r" % (exc,)'''
new = '''        return "", [], 0, "ocr unavailable: %r" % (exc,), []'''
assert src.count(old) == 1, "unavailable anchor"
src = src.replace(old, new)

# 5. both call sites carry the capped record into the result
old = '''    text, lines, ocr_ms, warn = ocr_frames([tmp])'''
new = '''    text, lines, ocr_ms, warn, capped = ocr_frames([tmp])'''
assert src.count(old) == 1, "image call site"
src = src.replace(old, new)

old = '''            text, lines, _ocr_ms, warn = _got if _got else ("", [], 0, "")'''
new = '''            text, lines, _ocr_ms, warn, _capped = _got if _got else ("", [], 0, "", [])
            capped = _capped if _got else []'''
assert src.count(old) == 1, "video call site"
src = src.replace(old, new)

old = '''        if _late:
            out["warnings"].append("ocr overran its slice")
            text, lines, warn = "", [], ""'''
new = '''        capped = []
        if _late:
            out["warnings"].append("ocr overran its slice")
            text, lines, warn = "", [], ""'''
assert src.count(old) == 1, "video late anchor"
src = src.replace(old, new)

old = '''    out["text"] = {"chars": len(text), "lines": lines[:20]}'''
new = '''    out["text"] = {"chars": len(text), "lines": lines[:20], "capped": capped}'''
assert src.count(old) == 2, "text block anchor"
src = src.replace(old, new)

# 6. the answer: dense page is its own case, in the words Main approved
old = '''    if txt:
        lines.append("النص اللي لقيته في الصورة/الفيديو: " + " | ".join(txt[:6]))
    else:
        lines.append("مفيش نص واضح لقيته في الصورة.")'''
new = '''    if txt:
        lines.append("النص اللي لقيته في الصورة/الفيديو: " + " | ".join(txt[:6]))
    elif (r.get("text") or {}).get("capped"):
        lines.append("الصورة فيها نص كتير ومقدرتش أقراه كله. ابعت صورة أقرب للحتة اللي تهمك.")
    else:
        lines.append("مفيش نص واضح لقيته في الصورة.")'''
assert src.count(old) == 1, "describe anchor"
src = src.replace(old, new)

open(MP, "w", encoding="utf-8").write(src)

api = open(API, encoding="utf-8").read()
assert api.count('VERSION = "3.5.469"') == 1, "version anchor"
api = api.replace('VERSION = "3.5.469"', 'VERSION = "3.5.470"')
open(API, "w", encoding="utf-8").write(api)

print("applied: staged caps 8/12, capped record + logs, dense-page answer, VERSION 3.5.470")
for p in (MP, API):
    b = open(p, "rb").read()
    print("%s md5 %s bytes %d" % (os.path.basename(p), hashlib.md5(b).hexdigest(), len(b)))
