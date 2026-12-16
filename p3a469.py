"""3.5.469: the OCR pass nobody asked for, and a decode cap.

Main 07:43. media_probe built passes = ["eng", "ara+eng"] unconditionally and ran both on every
image, while the 3.4.970 comment above it says the Arabic pass is meant for the case where English
found nothing. Measured on 3.5.468: 8.3-8.9 s of OCR on every image, 94-99% of the request.

Also: decoding a 12 MP photo cost +103 MB of RSS (307.7 -> 411.0 MB) for no gain, because OCR runs
at OCR_WIDTH=480 anyway. The image is now downscaled to at most 4 MP before analysis, and the
downscale is written into the warnings so it reaches the log and the technical note.
"""
import hashlib
import os
import sys

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
MP = os.path.join(APP, "omega", "media_probe.py")
API = os.path.join(APP, "omega", "api.py")

src = open(MP, encoding="utf-8").read()

old_pass = '''    for lang in passes:
      for f in picks:'''
new_pass = '''    for lang in passes:
      # 3.5.469 (Main 07:43): the Arabic pass runs only when the English pass found nothing,
      # which is what the 3.4.970 comment above has always said. Measured cost of running both
      # on every image: 8.3-8.9 s of OCR, 94-99% of the whole request.
      if lang != "eng" and lines:
          break
      for f in picks:'''
assert src.count(old_pass) == 1, "ocr loop anchor"
src = src.replace(old_pass, new_pass)

old_open = '''        with Image.open(path) as im:
            out["facts"] = {"width": im.width, "height": im.height, "mode": im.mode,'''
new_open = '''        with Image.open(path) as im:
            # 3.5.469 (Main 07:43): cap the decode. A 12 MP photo cost +103 MB of RSS and OCR
            # runs at 480 px wide anyway, so nothing downstream ever sees those pixels.
            _px = int(im.width) * int(im.height)
            if _px > MAX_DECODE_PIXELS:
                _sc = (MAX_DECODE_PIXELS / float(_px)) ** 0.5
                _w, _h = max(1, int(im.width * _sc)), max(1, int(im.height * _sc))
                im = im.resize((_w, _h), Image.LANCZOS)
                out["downscaled_from_px"] = _px
                out["warnings"].append(
                    "downscaled %d MP to %.1f MP before analysis" % (round(_px / 1e6, 1),
                                                                     round(_w * _h / 1e6, 1)))
            out["facts"] = {"width": im.width, "height": im.height, "mode": im.mode,'''
assert src.count(old_open) == 1, "image open anchor"
src = src.replace(old_open, new_open)

old_const = '''OCR_WIDTH = 480                  # text is still readable here, and half the pixels to chew'''
new_const = '''OCR_WIDTH = 480                  # text is still readable here, and half the pixels to chew
MAX_DECODE_PIXELS = 4000000      # 3.5.469: decode ceiling before analysis; OCR sees 480 px anyway'''
assert src.count(old_const) == 1, "ocr width anchor"
src = src.replace(old_const, new_const)

open(MP, "w", encoding="utf-8").write(src)

api = open(API, encoding="utf-8").read()
assert api.count('VERSION = "3.5.468"') == 1, "version anchor"
api = api.replace('VERSION = "3.5.468"', 'VERSION = "3.5.469"')
open(API, "w", encoding="utf-8").write(api)

print("applied: conditional Arabic pass, 4 MP decode cap, VERSION 3.5.469")
for p in (MP, API):
    b = open(p, "rb").read()
    print("%s md5 %s bytes %d" % (os.path.basename(p), hashlib.md5(b).hexdigest(), len(b)))
