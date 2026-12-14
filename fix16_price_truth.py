#!/usr/bin/env python3
"""fix16: the price the product says is the price in its own table, in the visitor's language.

Three defects, one patch, all of them in the price path:

1. SERVICE_CATALOG carried claims that are not true: the logo row said «مجاني جوه أي باكج»
   while the same table prices it, and post / 5-post pack / 4-video pack were marked
   "inside the plan, no separate price" while the table gives them 65 / 300 / 700.
   That table also renders /services, so the page said it too. The chat quoted it verbatim.
2. _own_price_answer() returned row["line"] with no language check, so an English question
   about a logo got the Arabic catalogue line back. _mirror_line() had no Latin branch and
   told the model «العميل بيكتب عامية مصرية» on an English turn.
3. The prompt carried a unit price for translation («80 لكل 250 كلمة») that the plan table
   does not sell, plus absolute claims («مفيش أي سعر منفصل لأي خدمة»، «مفيش أي حاجة مجانية
   غيرها») that contradicted the table's own rows.

Idempotent on the change (_CATALOG_LINE_EN), never on a version string.
"""
import os
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix16_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:
        pass
    print("fix16 FAILED: %s" % msg)
    sys.exit(1)


if "_CATALOG_LINE_EN" in s:
    print("fix16 already applied (found _CATALOG_LINE_EN); nothing to do")
    sys.exit(0)
for _n in ("_CATALOG_LINE_EN", "_latin_turn", "_svc_line_lang"):
    if ("def %s(" % _n) in s or ("\n%s = " % _n) in s:
        die("top-level name %s already exists" % _n)


def sub1(needle, repl, label):
    global s
    n = s.count(needle)
    if n != 1:
        die("%s: anchor found %d times, wanted 1" % (label, n))
    s = s.replace(needle, repl)
    log.append(label)


def line_with(marker, block, label):
    global s
    i = s.find(marker)
    if i < 0:
        die("%s: marker not found" % label)
    if s.find(marker, i + 1) >= 0:
        die("%s: marker not unique" % label)
    a = s.rfind("\n", 0, i) + 1
    b = s.find("\n", i)
    if b < 0 or b - a > 1500:
        die("%s: line not bounded (%s)" % (label, b - a))
    s = s[:a] + block + s[b:]
    log.append(label)


def span(start, end, repl, label, maxlen=900):
    global s
    i = s.find(start)
    if i < 0:
        die("%s: start not found" % label)
    if s.find(start, i + 1) >= 0:
        die("%s: start not unique" % label)
    j = s.find(end, i)
    if j < 0:
        die("%s: end not found" % label)
    j += len(end)
    if j - i > maxlen:
        die("%s: span %d chars, too long" % (label, j - i))
    s = s[:i] + repl + s[j:]
    log.append(label)


# ---------------------------------------------------------------- 1. the table's own rows
# The numbers are the owner's: single post 65, 5-post pack 300, logo 300 on its own,
# 4-video pack 700. Nothing else in the table is touched, and no row is added.
sub1('''    {"name": "لوجو", "price_text": "مجاني جوه أي باكج، واللوجو لوحده بعرض سعر للمشروع.",
     "line": "اللوجو مجاني جوه أي باكج، واللوجو لوحده السعر بيتحدد حسب المشروع.",''',
     '''    {"name": "لوجو", "price_text": "300 جنيه لوحده، ومجاني جوه أي باكج.",
     "line": "اللوجو 300 جنيه لوحده، ومجاني جوه أي باكج.",''', "catalog logo")

sub1('''    {"name": "بوست", "price_text": "جوه خطة برو أو أعمال، مفيش سعر منفصل.",
     "line": "تصميم البوست جوه خطة برو أو أعمال، مفيش سعر منفصل للخدمة.",''',
     '''    {"name": "بوست", "price_text": "65 جنيه للبوست.",
     "line": "تصميم البوست 65 جنيه.",''', "catalog post")

sub1('''    {"name": "باكج 5 بوستات", "price_text": "جوه خطة برو أو أعمال، مفيش سعر منفصل.",
     "line": "باكج الـ 5 بوستات جوه خطة برو أو أعمال، مفيش سعر منفصل.",''',
     '''    {"name": "باكج 5 بوستات", "price_text": "300 جنيه للباكج (5 بوستات).",
     "line": "باكج الـ 5 بوستات 300 جنيه.",''', "catalog 5-post pack")

sub1('''    {"name": "باكج 4 فيديوهات", "price_text": "جوه خطة برو أو أعمال، مفيش سعر منفصل.",
     "line": "باكج الـ 4 فيديوهات جوه خطة برو أو أعمال، مفيش سعر منفصل.",''',
     '''    {"name": "باكج 4 فيديوهات", "price_text": "700 جنيه للباكج (4 فيديوهات).",
     "line": "باكج الـ 4 فيديوهات 700 جنيه.",''', "catalog 4-video pack")

# ---------------------------------------------------------------- 2. the visitor's language
# One English line per row, mirroring the Arabic one word for word. A row with no English
# line falls through to the model (which answers in English on its own) rather than falling
# back to Arabic.
_NEW_FUNCS = '''# 3.5.393 (Main 21:51): the catalogue's line, in the visitor's language.
# _own_price_answer() returns the table's own sentence so no guard downstream can turn it into
# a refusal, but the sentence was Arabic for everyone: an English question about a logo came
# back in Arabic. The numbers are the same table either way; only the words change. A row with
# no English line returns "" so the model answers in English rather than us answering in Arabic.
_CATALOG_LINE_EN = {
    "لوجو": "The logo is 300 EGP on its own, and free inside any package.",
    "تصميم بوست": "Post design is free on any plan: the Free plan gets 500 messages a day, Pro 1,000.",
    "بوست": "Post design is 65 EGP.",
    "باكج 5 بوستات": "The 5-post package is 300 EGP.",
    "فيديو": "Video is inside the Pro or Business plan; there is no separate price for the service.",
    "باكج 4 فيديوهات": "The 4-video package is 700 EGP.",
    "غلاف": "Cover design is free on any plan: the Free plan gets 500 messages a day, Pro 1,000.",
    "ترجمة": "Translation is inside the Pro or Business plan; there is no separate price per "
             "word. Send the file and I'll translate it.",
    "مقال": "Article writing is free on any plan: the Free plan gets 500 messages a day, Pro 1,000.",
    "وصف منتج": "A product description is inside the Pro or Business plan; there is no separate "
                "price for the service.",
    "مراجعة لغوية": "Proofreading is inside the Pro or Business plan; there is no separate price "
                   "for the service.",
    "سيرة ذاتية": "The CV is free on any plan: the Free plan gets 500 messages a day, Pro 1,000.",
    "موقع شركة": "A company website is quoted per project and the price is not fixed. Send me "
                 "what you need and I'll put a quote together.",
    "بوت خدمة عملاء": "A customer-service bot for your website is part of the plan: it answers "
                     "your visitors from your catalogue and the questions you wrote, and it does "
                     "not invent an answer. Installation is one line of code on your site. Free "
                     "gets one bot and 20 items, Pro three bots and 100 items, Business ten bots "
                     "and 500 items.",
    "فحص الثغرات": "A security scan is inside the Business plan: a passive scan that reads what "
                   "the site publishes about itself, plus a full scan on domains you prove you "
                   "own, with a report in Arabic. It is not a penetration test.",
}


def _latin_turn(text) -> bool:
    """True when the visitor's message is written mostly in Latin script."""
    try:
        t = str(text or "")
        lat = len(_re.findall(r"[A-Za-z]", t))
        ara = len(_re.findall(r"[\\u0600-\\u06FF]", t))
        return lat >= 3 and lat > ara
    except Exception:  # noqa: BLE001 - a language guess must never fail a reply
        return False


def _svc_line_lang(row, msg) -> str:
    """The catalogue's own line, in the visitor's language."""
    try:
        if _latin_turn(msg):
            return str(_CATALOG_LINE_EN.get(str(row.get("name") or "")) or "")
        return str(row.get("line") or "")
    except Exception:  # noqa: BLE001 - the table never fails a reply
        return str(row.get("line") or "")


'''
sub1("def _price_list_sentence() -> str:", _NEW_FUNCS + "def _price_list_sentence() -> str:",
     "insert language helpers")

sub1('        return str(_row.get("line") or "")',
     '        return _svc_line_lang(_row, _m)', "own_price_answer language")

# The multi-service price answer builds its lines straight from the table too, so it had the
# same Arabic-for-everyone shape. Same helper, same table, and a row with no English line
# drops out of the list instead of being shown in Arabic.
sub1('        lines = [str(r.get("line") or "").strip() for r in rows]',
     '        lines = [_svc_line_lang(r, msg).strip() for r in rows]', "multi price answer language")

sub1('''        if f and f >= m:
            # 3.4.378''',
     '''        if _latin_turn(joined):
            tongue = ("العميل بيكتب إنجليزي: ردك كله إنجليزي، ونفس الأرقام بالحرف من القايمة، "
                      "ومن غير أي عربي في الرد")
        elif f and f >= m:
            # 3.4.378''', "mirror_line english")

# ---------------------------------------------------------------- 3. the prompt's price rules
# The rule list exists twice in the source: once inside _WEB_SYSTEM_TPL (one physical line of
# \n escapes) and once as the business prompt's own list. Both copies carry the same sentence,
# so the fix replaces the sentence wherever it appears - and the three new rules ride with it,
# as \n escapes, so they land in both copies without breaking either literal.
_OLD_TRANS_RULE = ("- سعر الترجمة بيتقال كده بس: سعر الوحدة (80 لكل 250 كلمة)، ولو الملف مرفق "
                   "قول عدد كلماته من الرقم اللي الكود حسبه. ممنوع توعد بإجمالي ولا بتكلفة: ممنوع "
                   "«هحسب لك التكلفة» و«أقولك التكلفة» و«بندقة». لو الملف مش مرفق قول بالحرف: "
                   "«ابعت الملف وأنا أقراه وأعدّ كلماته وأقولك سعر الوحدة». ولو الملف مرفق قول "
                   "العدد وسعر الوحدة، والإجمالي بيتحدد بعد ما نشوف الشغل. الكلام ده واحد في الحالتين.")
_NEW_TRANS_RULE = (
    "- الترجمة جوه خطة برو أو أعمال، مفيش سعر منفصل للكلمة، وممنوع تقول أي سعر للترجمة. لو "
    "الملف مرفق قول عدد كلماته من الرقم اللي الكود حسبه، ومتقولش سعر ولا إجمالي ولا مدة تسليم. "
    "لو الملف مش مرفق قول بالحرف: «ابعت الملف وأنا أقراه وأعدّ كلماته». الكلام ده واحد في "
    "الحالتين.\\n"
    "- ممنوع تقول سعر مش مكتوب في القايمة، وممنوع تقرّب رقم أو تحسبه أو تجمعه أو تحوّله. الرقم "
    "بيتقال زي ما هو مكتوب.\\n"
    "- ممنوع تقول إن خدمة ليها رقم في القايمة إنها مجانية أو جوه الباكج أو ضمن الخطة، إلا لو "
    "القايمة بتقول كده على الخدمة دي نفسها. ولو القايمة قالت خدمة مجانية، المجاني ده مش بيتوسّع "
    "لخدمة تانية.\\n"
    "- «السعر بيتحدد حسب المشروع» تتقال بس لخدمة مالهاش رقم في القايمة. لو في القايمة رقم بداية، "
    "قول «يبدأ من» والرقم اللي فيها، ومتجيبش رقم من عندك.")


def subn(needle, repl, label, expect):
    global s
    n = s.count(needle)
    if n != expect:
        die("%s: anchor found %d times, wanted %d" % (label, n, expect))
    s = s.replace(needle, repl)
    log.append("%s (x%d)" % (label, n))


subn(_OLD_TRANS_RULE, _NEW_TRANS_RULE, "price rules", 2)

subn("- العينة المجانية صفحة ترجمة واحدة بس، وتتقال مرة واحدة، ومفيش أي حاجة مجانية غيرها.",
     "- العينة المجانية صفحة ترجمة واحدة بس، وتتقال مرة واحدة. ومفيش حاجة مجانية غير اللي "
     "القايمة بتقول عليها مجانية.", "free-sample rule", 2)

line_with("الزائر: الترجمة بكام؟",
          '''    "الزائر: الترجمة بكام؟ → الترجمة جوه خطة برو أو أعمال، مفيش سعر منفصل للكلمة. ابعت الملف وأنا أقراه.\\n"''',
          "worked example")

line_with("«80 جنيه لكل 250 كلمة» أحسن من",
          '''- رقم وتفصيلة محددة بدل الصفات. «خطة المحتوى: 3 بوستات في الأسبوع» أحسن من «خطة مناسبة».''',
          "style example")

span("بعدها قول السعر ",
     "بيتحدد بعد ما نشوف الشغل.",
     "بعدها قول إن الترجمة جوه خطة برو أو أعمال ومفيش سعر منفصل للكلمة. ومتقولش سعر ولا إجمالي ولا مدة تسليم",
     "attached-file prompt")

sub1('"سعر الترجمة 80 جنيه لكل 250 كلمة."',
     '"الترجمة جوه خطة برو أو أعمال، مفيش سعر منفصل للكلمة."', "self-test fixture")

# ---------------------------------------------------------------- 4. generated price lines
sub1('". مفيش أي سعر منفصل لأي خدمة، وكل خدمة جوه خطة. الخدمات وأي خطة بتشملها: "',
     '". كل سعر بيتقال زي ما هو مكتوب في القايمة، وممنوع رقم من برّه القايمة. الخدمات وأسعارها: "',
     "price_list_sentence body")
sub1('"- أسعار أوميجا بتلات خطط بس: مجاني، و"', '"- خطط أوميجا: مجاني، و"', "price_list_sentence head")
sub1('"أسعار أوميجا تلات باقات بس: مجاني، برو ٢٩٩ جنيه في الشهر، أعمال ٩٩٩ جنيه في الشهر."',
     '"خطط أوميجا: مجاني، برو ٢٩٩ جنيه في الشهر، أعمال ٩٩٩ جنيه في الشهر."', "self_price_text head")
sub1('"وكل خدمة جوه باقة، مفيش سعر منفصل:"]', '"وكل خدمة والسعر اللي بتتقوله:"]', "self_price_text body")

# The price words were Arabic plus "price"/"cost", so "How much is a logo?" was not a price
# question at all and fell through to the model, which is how an English visitor ended up with
# an Arabic answer from somewhere else in the chain.
sub1('_DRAFT_PRICE_WORDS = ("سعر", "أسعار", "اسعار", "بكام", "تكلفة", "تكلفه", "price", "cost")',
     '_DRAFT_PRICE_WORDS = ("سعر", "أسعار", "اسعار", "بكام", "تكلفة", "تكلفه", "price", "cost",\n'
     '                      "how much", "howmuch")', "english price words")

# ---------------------------------------------------------------- 5. the build number
# Tolerant: only moves forward, and only if the chain has not already gone past it. The
# idempotence check above is the marker, never this string.
import re as _re2

_m = _re2.search(r'^VERSION = "(\d+)\.(\d+)\.(\d+)"', s, _re2.M)
if not _m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in _m.groups())
_want = (3, 5, 393)
if _cur < _want:
    s = s[:_m.start()] + 'VERSION = "3.5.393"' + s[_m.end():]
    log.append("VERSION %s -> 3.5.393" % ".".join(map(str, _cur)))
else:
    log.append("VERSION left at %s (already past 3.5.393)" % ".".join(map(str, _cur)))

# ---------------------------------------------------------------- write
import ast
try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

if s.count("_CATALOG_LINE_EN") < 2 or s.count("_svc_line_lang") < 2:
    die("patch did not land as expected")

tmp = P + ".fix16.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix16 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
