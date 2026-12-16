"""3.5.473: three product pages, three prices, one template.

Main 08:53. Each page says what the service does, what it costs and how it is paid, and nothing
else: no capacity, uptime or customer claims. Payment stays manual, so the page says the service
is activated after the transfer is confirmed and never pretends to have a checkout.

The payment destination is ONE line in ONE place: _PRODUCT_PAY_DETAILS. It is empty today because
Main does not have a number to print yet; when he does, that line changes and nothing else does.

The request form posts to the existing /api/support path, which already stores a record and replies
- proven live: sup_dd4471aae9aedbfc.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")
src = open(API, encoding="utf-8").read()

old = '    ("GET", "/services"): ("public", 240),'
new = ('    ("GET", "/services"): ("public", 240),\n'
       '    ("GET", "/business/guard"): ("public", 240),\n'
       '    ("GET", "/business/books"): ("public", 240),\n'
       '    ("GET", "/business/check"): ("public", 240),')
assert src.count(old) == 1, "route table anchor"
src = src.replace(old, new)

BLOCK = r'''

# --- product pages (3.5.473, Main 08:53) ------------------------------------------------------
# One template, three products, one price each. Nothing here claims capacity, uptime or customers.
# The payment destination lives in exactly one place so it can be filled without touching anything
# else on the page.
_PRODUCT_PAY_DETAILS = ""   # <- the one line: fill it and every page shows it. Empty = manual only.

_PRODUCT_CSS = """
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;background:#0a0d14;color:#e8e6f0;font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;line-height:1.75}
.wrap{max-width:420px;margin:0 auto;padding:22px 18px 40px}
.top{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
.brand{font-weight:800;font-size:15px;color:#b6a6f2;text-decoration:none}
.back{color:#9a97ae;font-size:13px;text-decoration:none}
h1{font-size:23px;line-height:1.4;margin:6px 0 10px}
.lead{color:#b9b6c9;font-size:15px;margin:0 0 18px}
ul{padding:0;margin:0 0 18px;list-style:none}
li{position:relative;padding-right:22px;margin:0 0 11px;font-size:15px;color:#dcd9e8}
li:before{content:"";position:absolute;right:0;top:9px;width:8px;height:8px;border-radius:50%;background:#b6a6f2}
.card{border:1px solid #2a2340;border-radius:16px;background:#141020;padding:16px 16px 14px;margin:0 0 16px}
.price{font-size:28px;font-weight:800;color:#fff;margin:0}
.price small{font-size:14px;font-weight:600;color:#9a97ae}
.pnote{color:#9a97ae;font-size:13px;margin:6px 0 0}
.pay{margin:14px 0 0;padding-top:12px;border-top:1px solid #241f38;font-size:13px;color:#b9b6c9}
.proof{background:#101a16;border:1px solid #1f3a2c;border-radius:12px;padding:12px 14px;font-size:13px;color:#cfe9d9;margin:0 0 16px;white-space:pre-line}
.proof b{color:#8ee0b0;display:block;margin-bottom:6px;font-size:12px}
label{display:block;font-size:13px;color:#9a97ae;margin:10px 0 4px}
input,textarea{width:100%;padding:11px 12px;border-radius:10px;border:1px solid #2a2340;background:#0f0d18;color:#e8e6f0;font-size:15px;font-family:inherit}
textarea{min-height:78px;resize:vertical}
button{width:100%;margin-top:12px;padding:13px;border:0;border-radius:12px;background:#7856ff;color:#fff;font-size:16px;font-weight:700;font-family:inherit}
.note{font-size:12px;color:#8c899c;margin:10px 0 0}
.done{display:none;margin-top:12px;padding:11px 12px;border-radius:10px;background:#10261a;color:#9fe7bd;font-size:14px}
"""

_PRODUCT_FORM = """
<form id="pf">
  <label for="pn">اسمك</label><input id="pn" name="name" autocomplete="name">
  <label for="pc">تليفون أو إيميل نكلمك عليه</label><input id="pc" name="contact" autocomplete="tel">
  <label for="pm">عايز تقولنا إيه؟</label><textarea id="pm" name="message" placeholder="__PH__"></textarea>
  <button type="submit">ابعت الطلب</button>
  <div class="done" id="pok">وصلنا طلبك. هنرد عليك على الرقم أو الإيميل اللي كتبته.</div>
  <p class="note">مفيش دفع على الصفحة. بنرد الأول، وبعد التحويل بنفعّل الخدمة.</p>
</form>
<script>
document.getElementById('pf').addEventListener('submit', async function(e){
  e.preventDefault();
  var b = {name: document.getElementById('pn').value,
           contact: document.getElementById('pc').value,
           message: '__TITLE__ — ' + (document.getElementById('pm').value || '')};
  try {
    var r = await fetch('/api/support', {method:'POST', credentials:'same-origin',
      headers:{'Content-Type':'application/json'}, body: JSON.stringify(b)});
    var j = await r.json().catch(function(){return {};});
    if (j && j.id) { document.getElementById('pok').style.display='block'; this.reset(); }
    else { alert((j && j.error) || 'مقدرتش أبعت الطلب، جرّب تاني.'); }
  } catch (err) { alert('مشكلة في الشبكة، جرّب تاني.'); }
});
</script>
"""

_PRODUCTS = {
    "guard": {
        "title": "حارس الشركات الصغيرة",
        "head": "موقعك تحت عين طول اليوم، وتقرير بالعربي كل أسبوع",
        "lead": "خدمة واحدة لصاحب شركة صغيرة: نعرفك أول ما موقعك يقع، ونقولك لو فيه حاجة مكشوفة.",
        "bullets": ["بنتابع موقعك على مدار الساعة، وأول ما يقع بيوصلك تنبيه على واتساب.",
                    "كل أسبوع تقرير بالعربي: الموقع شغال ولا لأ، وإيه اللي اتغير.",
                    "لو ظهر مفتاح أو كلمة سر مكشوفة في كود موقعك، بنبلغك فورًا.",
                    "مفيش تركيب ومفيش كود تحطه في موقعك — إحنا بنتابع من عندنا."],
        "price": "499 جنيه", "unit": "في الشهر",
        "pnote": "موقع واحد. تنبيهات فورية + تقرير أسبوعي على واتساب.",
        "ph": "اسم الموقع أو اللينك، وإيه اللي مقلقك فيه", "proof": ""},
    "books": {
        "title": "ادّي الأوراق وأنا أطلّع الحسابات",
        "head": "ابعت الفواتير والكشوف، وارجع تلاقيها مسجّلة",
        "lead": "مش برنامج تمسك فيه الدفاتر بنفسك. إحنا اللي بنقرا ونسجّل، وإنت بتبعت الأوراق.",
        "bullets": ["تبعت فواتيرك وكشوف حسابك ومخزونك، ونرجّعهم لك مسجّلين ومنظمين.",
                    "بنقرا العربي في الصور والمستندات، وبنطلّع الأرقام من الورق نفسه.",
                    "لحد 100 ورقة في الشهر، والتقرير الشهري بالعربي.",
                    "لو الورقة مش واضحة، بنقولك عايزين صورة أوضح بدل ما نخمّن."],
        "price": "1,200 جنيه", "unit": "في الشهر",
        "pnote": "لحد 100 ورقة في الشهر. أكتر من كده بنتفق على سعر.",
        "ph": "نوع الأوراق اللي عندك وعددها في الشهر",
        "proof": "فاتورة رقم 145 | الاسم: كريم عبد الله | المبلغ: 1250 جنيه مصري | "
                 "التاريخ: 16 ديسمبر 2026 | الحالة: مدفوعة"},
    "check": {
        "title": "فاحص المحتوى",
        "head": "الفيديو ده متعدل؟ الصورة دي بالذكاء الاصطناعي؟",
        "lead": "للغرف الإخبارية والصحفيين: تبعت الفيديو أو الصورة، ونرجّع لك تقرير بالعربي عن اللي ظاهر فيها.",
        "bullets": ["بنقرا الفيديو ونقولك مدته وأبعاده وكام لقطة، والنص اللي فيه.",
                    "بنقولك الصورة أو الفيديو فيه آثار تعديل ولا لأ، والحركة فيه طبيعية ولا مصنوعة.",
                    "التقرير بالعربي، وينفع تحطه في الشغل أو تبعته للمحرر.",
                    "كل فحص بيتم على الملف اللي بعتّه، ومفيش تخزين ليه بعد الفحص."],
        "price": "250 جنيه", "unit": "للفحص",
        "pnote": "أو 10 فحوصات بـ 2,000 جنيه.",
        "ph": "الفيديو أو الصورة اللي عايز تفحصها", "proof": ""},
}


def _product_page_html(slug: str) -> str:
    p = _PRODUCTS.get(str(slug or ""))
    if not p:
        return ""
    pay = "الدفع تحويل، وبعد ما نأكد إنه وصل بنفعّل الخدمة."
    if _PRODUCT_PAY_DETAILS:
        pay = "الدفع تحويل: " + _PRODUCT_PAY_DETAILS + " — وبعد ما نأكد إنه وصل بنفعّل الخدمة."
    proof = ""
    if p.get("proof"):
        proof = ('<div class="proof"><b>مثال حقيقي من الخدمة</b>%s</div>' % p["proof"])
    lis = "".join("<li>%s</li>" % b for b in p["bullets"])
    form = _PRODUCT_FORM.replace("__PH__", p["ph"]).replace("__TITLE__", p["title"])
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s | OMEGA AI</title><style>%s</style></head><body><div class="wrap">'
            '<div class="top"><a class="brand" href="/">OMEGA AI</a>'
            '<a class="back" href="/services">الخدمات</a></div>'
            '<h1>%s</h1><p class="lead">%s</p><ul>%s</ul>%s'
            '<div class="card"><p class="price">%s <small>%s</small></p>'
            '<p class="pnote">%s</p><p class="pay">%s</p></div>%s'
            '</div></body></html>') % (p["title"], _PRODUCT_CSS, p["head"], p["lead"], lis,
                                       proof, p["price"], p["unit"], p["pnote"], pay, form)


@app.get("/business/guard")
def product_guard():
    return HTMLResponse(_product_page_html("guard"), headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/business/books")
def product_books():
    return HTMLResponse(_product_page_html("books"), headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/business/check")
def product_check():
    return HTMLResponse(_product_page_html("check"), headers={"Cache-Control": "no-store, max-age=0"})

# --- end product pages ------------------------------------------------------------------------
'''

src = src.rstrip("\n") + "\n" + BLOCK
assert src.count('VERSION = "3.5.472"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.472"', 'VERSION = "3.5.473"')
open(API, "w", encoding="utf-8").write(src)
print("applied: three product routes, one template, one pay slot, VERSION 3.5.473")
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
