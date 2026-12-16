"""3.5.474: three corrections on the product pages, from Main 08:57.

1. The books page said «مثال حقيقي من الخدمة». The name in that line is a test image, not a
   customer, so the label becomes «مثال توضيحي».
2. The check page promised «مفيش تخزين ليه بعد الفحص». Measured on the product path: /api/file
   writes the upload to a temp file and unlinks it in the same handler, media_probe's own work
   directory is removed in a finally block, no attachment record is written, and the log line
   carries name, mime, kind, timings and sizes only - never content. So the file is not stored;
   the sentence now says exactly that and nothing wider.
3. Nothing else changes: prices, pay line and the one payment slot stay as they are.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")
src = open(API, encoding="utf-8").read()

old = "'<div class=\"proof\"><b>مثال حقيقي من الخدمة</b>%s</div>' % p[\"proof\"])"
new = "'<div class=\"proof\"><b>مثال توضيحي</b>%s</div>' % p[\"proof\"])"
assert src.count(old) == 1, "proof label anchor"
src = src.replace(old, new)

old = '"كل فحص بيتم على الملف اللي بعتّه، ومفيش تخزين ليه بعد الفحص."'
new = '"كل فحص بيتم على الملف اللي بعتّه، والملف نفسه مش بيتخزن بعد الفحص."'
assert src.count(old) == 1, "check page storage claim anchor"
src = src.replace(old, new)

assert src.count('VERSION = "3.5.473"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.473"', 'VERSION = "3.5.474"')
open(API, "w", encoding="utf-8").write(src)
print("applied: proof label, storage sentence, VERSION 3.5.474")
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
