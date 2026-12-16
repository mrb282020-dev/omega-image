"""3.5.476: link the three product pages from /services, and an owner-only delete for a support record.

Main 09:06. The three pages exist and answer; nothing on the site pointed at them. They now sit on
/services in the same card language as every other service - one line each, the price visible, and
a link to the page instead of a chat prefill, because these three are ordered on their own page.

The delete is owner-only by the same rule as the close button beside it: the POST /owner/support
route requires the owner session, and there is no API-key shortcut. It removes the record's key from
the store rather than marking it done.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")
src = open(API, encoding="utf-8").read()

old = '''            + "'>اطلب دلوقتي</button></div>")
    _css = ('''
new = '''            + "'>اطلب دلوقتي</button></div>")
    # 3.5.476 (Main 09:06): the three product pages, in this page's own card language - one line
    # each, the price visible, and a link because these are ordered on their own page.
    for _nm, _pr, _href in (("حارس الشركات الصغيرة", "499 جنيه شهريًا", "/business/guard"),
                            ("ادّي الأوراق وأنا أطلّع الحسابات", "1,200 جنيه شهريًا", "/business/books"),
                            ("فاحص المحتوى", "250 جنيه للفحص", "/business/check")):
        cards.append(
            "<div class='card'><div class='nm'>" + _html.escape(_nm) + "</div>"
            "<div class='pr'>" + _html.escape(_pr) + "</div>"
            "<a class='go' href='" + _href + "' style='display:block;text-align:center;"
            "text-decoration:none'>التفاصيل والطلب</a></div>")
    _css = ('''
assert src.count(old) == 1, "services cards anchor"
src = src.replace(old, new)

old = '''            raw = _kv_get("sup:" + sid)
            if raw:
                d = json.loads(raw)
                d["status"] = "done"
                _kv_set("sup:" + sid, json.dumps(d, ensure_ascii=False))'''
new = '''            if str(form.get("action") or "") == "delete":
                # 3.5.476 (Main 09:06): a test record can be removed, not only marked done.
                _neon_sql("DELETE FROM omega_kv WHERE k=$1", ["sup:" + sid])
            else:
                raw = _kv_get("sup:" + sid)
                if raw:
                    d = json.loads(raw)
                    d["status"] = "done"
                    _kv_set("sup:" + sid, json.dumps(d, ensure_ascii=False))'''
assert src.count(old) == 1, "owner close anchor"
src = src.replace(old, new)

old = '''            '<input type="hidden" name="id" value="%s">'
            '<button type="submit" style="background:#2a2340;color:#e8e6f0;border:0;border-radius:8px;'
            'padding:6px 12px;font-size:12px">اتقفلت</button></form>' % _html_escape(str(m.get("id") or ""))))'''
new = '''            '<input type="hidden" name="id" value="%s">'
            '<button type="submit" style="background:#2a2340;color:#e8e6f0;border:0;border-radius:8px;'
            'padding:6px 12px;font-size:12px">اتقفلت</button>'
            '<button type="submit" name="action" value="delete" style="background:#3a1f24;color:#f3b8c0;'
            'border:0;border-radius:8px;padding:6px 12px;font-size:12px;margin-right:6px">امسح</button>'
            '</form>' % _html_escape(str(m.get("id") or ""))))'''
assert src.count(old) == 1, "owner panel button anchor"
src = src.replace(old, new)

assert src.count('VERSION = "3.5.475"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.475"', 'VERSION = "3.5.476"')
open(API, "w", encoding="utf-8").write(src)
print("applied: three cards on /services, owner delete, VERSION 3.5.476")
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
