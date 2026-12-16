"""3.5.475: the payment destination, from Omar through Main (09:00).

Printed on all three pages, plain text, no link, no tel:/wa.me wrapper, no other channel beside it:

    محفظة الموبايل: 01023861841

and one flow sentence under it, in his voice:

    حوّل على الرقم ده، وبعدها ابعت الطلب ومعاه رقم العملية أو صورة التحويل. بعد التأكيد بنفعّل الخدمة.

Both live in the same two constants as before, so the destination is still one place to change.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")
src = open(API, encoding="utf-8").read()

old = '_PRODUCT_PAY_DETAILS = ""   # <- the one line: fill it and every page shows it. Empty = manual only.'
new = ('_PRODUCT_PAY_DETAILS = "محفظة الموبايل: 01023861841"   # Omar, via Main 09:00. Plain text only:\n'
       '# no link, no tel:/wa.me wrapper, and no second channel beside it.\n'
       '_PRODUCT_PAY_FLOW = ("حوّل على الرقم ده، وبعدها ابعت الطلب ومعاه رقم العملية أو صورة التحويل. "\n'
       '                     "بعد التأكيد بنفعّل الخدمة.")')
assert src.count(old) == 1, "pay details anchor"
src = src.replace(old, new)

old = '''    pay = "الدفع تحويل، وبعد ما نأكد إنه وصل بنفعّل الخدمة."
    if _PRODUCT_PAY_DETAILS:
        pay = "الدفع تحويل: " + _PRODUCT_PAY_DETAILS + " — وبعد ما نأكد إنه وصل بنفعّل الخدمة."'''
new = '''    pay = "الدفع تحويل، وبعد ما نأكد إنه وصل بنفعّل الخدمة."
    if _PRODUCT_PAY_DETAILS:
        # Plain text: the number is printed, never wrapped in a link or a tel:/wa.me handler.
        pay = ("%s<br><span style=\\"display:block;margin-top:6px\\">%s</span>"
               % (_PRODUCT_PAY_DETAILS, _PRODUCT_PAY_FLOW))'''
assert src.count(old) == 1, "pay line anchor"
src = src.replace(old, new)

assert src.count('VERSION = "3.5.474"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.474"', 'VERSION = "3.5.475"')
open(API, "w", encoding="utf-8").write(src)
print("applied: payment destination + flow sentence, VERSION 3.5.475")
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
