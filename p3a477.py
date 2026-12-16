"""3.5.477: the three product cards belong on the page that is actually served.

3.5.476 added them to _services_html(), but /services is rendered from _SERVICES_PAGE, which is
built at import time from _services_cards_html(). The build gate counted the strings in api.py and
went green while the served page showed nothing - caught by grepping the live page for
business/guard and getting 0. Same cards, same language, added where the page reads from.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")
src = open(API, encoding="utf-8").read()

old = '''        out.append('<div class="card"><div class="nm">%s</div><div class="pr">%s</div>'
                   '<button class="go" data-msg="%s">اطلب دلوقتي</button></div>'
                   % (_row["name"], _row["price_text"], _row["order"]))
    return "".join(out)'''
new = '''        out.append('<div class="card"><div class="nm">%s</div><div class="pr">%s</div>'
                   '<button class="go" data-msg="%s">اطلب دلوقتي</button></div>'
                   % (_row["name"], _row["price_text"], _row["order"]))
    # 3.5.477 (Main 09:06): the three product pages, in this page's own card language - one line
    # each, the price visible, and a link because these are ordered on their own page. 3.5.476 put
    # them in _services_html(), which /services does not render; this is the function it does use.
    for _nm, _pr, _href in (("حارس الشركات الصغيرة", "499 جنيه شهريًا", "/business/guard"),
                            ("ادّي الأوراق وأنا أطلّع الحسابات", "1,200 جنيه شهريًا", "/business/books"),
                            ("فاحص المحتوى", "250 جنيه للفحص", "/business/check")):
        out.append('<div class="card"><div class="nm">%s</div><div class="pr">%s</div>'
                   '<a class="go" href="%s" style="display:block;text-align:center;'
                   'text-decoration:none">التفاصيل والطلب</a></div>' % (_nm, _pr, _href))
    return "".join(out)'''
assert src.count(old) == 1, "cards_html return anchor"
src = src.replace(old, new)

assert src.count('VERSION = "3.5.476"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.476"', 'VERSION = "3.5.477"')
open(API, "w", encoding="utf-8").write(src)

# prove the served page really carries the three links before any build
i = src.index("def _services_cards_html()")
j = src.index("_WEB_SYSTEM_TPL =")
block = src[i:j]
ns = {"SERVICE_CATALOG": []}
exec(block, ns)
html = ns["_services_cards_html"]()
print("cards html carries guard:", "business/guard" in html,
      "| books:", "business/books" in html, "| check:", "business/check" in html,
      "| len:", len(html))
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
