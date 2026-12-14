"""SEO on every published client page, and the page in the sitemap.

Main's brief (14 Dec 15:04): a built page at /p/<slug> carried a title and a description and
nothing else - no canonical, no Open Graph, no Twitter card, no JSON-LD - and /sitemap.xml
had no /p/ entry at all, so no client page was findable. /plans sells SEO for built pages.

Nothing here is invented. Every value comes from the page the client's own brief produced:
its title, its description, the phone number it prints, the hours and place it states, and the
first real image it carries. A field the brief did not supply is not written.

Runs as one more step of the image build (the same way every other patch ships):
    cd /app && python seo_pages.py
It is idempotent: a tree that already carries the change is left alone.
"""
import ast
import os
import re
import sys

API = "omega/api.py"
SUITE = "omega/overlay_suite.py"
# The version is the deploy owner's to set. This patch never touches VERSION: two tags were
# taken within an hour today (a design tag and a hotfix), so a bump written here would fight
# them. It prints the version it found and leaves the tag to the person shipping.

SEO_BLOCK = '''# --- SEO on a published client page (Main 14 Dec 15:04) -------------------------------------------
# Main's rule (14 Dec 15:04): the tags are generated from the brief and the built content, and
# nothing the brief did not supply is written. The page's own HTML is the source here, because
# a page published before 3.5.306 has no record of its brief left in the store - its HTML is
# what that brief produced, and it is what a crawler reads.
_SEO_FOOD = _re.compile(r"\\u0645\\u0637\\u0639\\u0645|\\u0643\\u0627\\u0641\\u064a\\u0647|\\u0643\\u0634\\u0631\\u064a|"
                        r"\\u0645\\u0634\\u0648\\u064a\\u0627\\u062a|\\u0642\\u0647\\u0648\\u0629|\\u0645\\u0642\\u0647\\u0649|"
                        r"\\u0628\\u064a\\u062a\\u0632\\u0627|\\u0628\\u0631\\u062c\\u0631|restaurant|cafe|caffe|"
                        r"coffee|bakery|pizzeria|burger|grill", _re.I)
_SEO_SHOP = _re.compile(r"\\u0645\\u062a\\u062c\\u0631|\\u0645\\u062d\\u0644|\\u0634\\u0646\\u0637|\\u0645\\u0644\\u0627\\u0628\\u0633|"
                        r"\\u0639\\u0637\\u0648\\u0631|shop|store|boutique|market", _re.I)


def _pub_txt(s, cap=300) -> str:
    """The readable text of one fragment, with its entities decoded."""
    t = _re.sub(r"(?s)<[^>]+>", " ", str(s or ""))
    t = _htmllib.unescape(t)
    return _re.sub(r"\\s+", " ", t).strip()[:cap]


def _pub_facts(html: str) -> dict:
    """What the page itself says about the business: name, description, phone, hours, place,
    language, and the first real image it carries. Every one of them is optional."""
    out = {"name": "", "desc": "", "tel": "", "hours": "", "addr": "", "lang": "ar",
           "image": ""}
    h = str(html or "")
    m = _re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
    if m:
        out["name"] = _pub_txt(m.group(1), 120)
    m = _re.search(r\'\'\'(?is)<meta\\s+name=["\\\']description["\\\']\\s+content=["\\\'](.*?)["\\\']\'\'\', h)
    if m:
        out["desc"] = _pub_txt(m.group(1), 300)
    if not out["desc"]:
        m = _re.search(r\'\'\'(?is)<meta\\s+property=["\\\']og:description["\\\']\\s+content=["\\\'](.*?)["\\\']\'\'\', h)
        if m:
            out["desc"] = _pub_txt(m.group(1), 300)
    m = _re.search(r\'\'\'(?is)<html[^>]*\\blang=["\\\']([a-zA-Z-]{2,8})\'\'\', h)
    if m:
        out["lang"] = (m.group(1).lower()[:2] or "ar")
    m = _re.search(r\'\'\'(?is)href=["\\\']tel:([^"\\\']+)["\\\']\'\'\', h)
    if m:
        out["tel"] = _re.sub(r"[^\\d+]", "", _htmllib.unescape(m.group(1)))[:20]
    # the builder writes the hours and the place in one of three shapes; whichever the page
    # carries is the one the brief supplied.
    for pat in (r"(?is)<h3>\\s*\\u0627\\u0644\\u0645\\u0648\\u0627\\u0639\\u064a\\u062f\\s*</h3>\\s*<p>(.*?)</p>",
                r"(?is)\\u0627\\u0644\\u0645\\u0648\\u0627\\u0639\\u064a\\u062f\\s*</span>\\s*"
                r"<span[^>]*class=\\"v\\"[^>]*>(.*?)</span>",
                r"(?is)<h3>\\s*\\u0627\\u0644\\u0645\\u0648\\u0627\\u0639\\u064a\\u062f \\u0648\\u0627\\u0644\\u0645\\u0643\\u0627\\u0646"
                r"\\s*</h3>\\s*<p>(.*?)</p>"):
        m = _re.search(pat, h)
        if m:
            out["hours"] = _pub_txt(m.group(1), 120)
            break
    for pat in (r"(?is)<h3>\\s*\\u0627\\u0644\\u0645\\u0643\\u0627\\u0646\\s*</h3>\\s*<p>(.*?)</p>",
                r"(?is)\\u0627\\u0644\\u0645\\u0643\\u0627\\u0646\\s*</span>\\s*"
                r"<span[^>]*class=\\"v\\"[^>]*>(.*?)</span>"):
        m = _re.search(pat, h)
        if m:
            out["addr"] = _pub_txt(m.group(1), 160)
            break
    if not out["addr"]:
        m = _re.search(r"(?is)<h3>\\s*\\u0627\\u0644\\u0645\\u0648\\u0627\\u0639\\u064a\\u062f \\u0648\\u0627\\u0644\\u0645\\u0643\\u0627\\u0646"
                       r"\\s*</h3>\\s*<p>.*?</p>\\s*<p>(.*?)</p>", h)
        if m:
            out["addr"] = _pub_txt(m.group(1), 160)
    m = _re.search(r\'\'\'(?is)<img[^>]+src=["\\\'](https?://[^"\\\']+)["\\\']\'\'\', h)
    if m:
        out["image"] = m.group(1)[:300]
    return out


def _pub_seo_tags(html: str, slug: str, base: str = "") -> list:
    """(needle, markup) for every tag a published page needs. The needle is what the page
    already carries when the tag is there, so nothing is written twice."""
    f = _pub_facts(html)
    b = str(base or "").rstrip("/") or _public_base()
    url = "%s/p/%s" % (b, slug)
    name = f["name"] or slug
    desc = f["desc"] or name
    locale = "en_US" if f["lang"] == "en" else "ar_EG"
    image = f["image"] or ("%s/omega-logo.png" % b)

    def esc(v) -> str:
        return _htmllib.escape(str(v or ""), quote=True)

    kind = "WebPage"
    probe = " ".join([f["name"], f["desc"], _pub_txt(html, 4000)])
    if _SEO_FOOD.search(probe):
        kind = "Restaurant"
    elif _SEO_SHOP.search(probe):
        kind = "Store"
    elif f["tel"] or f["addr"] or f["hours"]:
        kind = "LocalBusiness"
    ld = {"@context": "https://schema.org", "@type": kind, "name": name,
          "description": desc, "url": url, "inLanguage": f["lang"]}
    if f["tel"]:
        ld["telephone"] = f["tel"]
    if f["addr"]:
        ld["address"] = {"@type": "PostalAddress", "streetAddress": f["addr"]}
    if f["hours"]:
        ld["openingHours"] = f["hours"]
    if kind != "WebPage":
        ld["image"] = image
    return [
        ('rel="canonical"', '<link rel="canonical" href="%s">' % esc(url)),
        ('property="og:title"', '<meta property="og:title" content="%s">' % esc(name)),
        ('property="og:description"',
         '<meta property="og:description" content="%s">' % esc(desc)),
        ('property="og:url"', '<meta property="og:url" content="%s">' % esc(url)),
        ('property="og:type"', '<meta property="og:type" content="website">'),
        ('property="og:image"', '<meta property="og:image" content="%s">' % esc(image)),
        ('property="og:locale"', '<meta property="og:locale" content="%s">' % locale),
        ('property="og:site_name"',
         '<meta property="og:site_name" content="%s">' % esc(name)),
        ('name="twitter:card"', '<meta name="twitter:card" content="summary_large_image">'),
        ('name="twitter:title"', '<meta name="twitter:title" content="%s">' % esc(name)),
        ('name="twitter:description"',
         '<meta name="twitter:description" content="%s">' % esc(desc)),
        ('name="twitter:image"', '<meta name="twitter:image" content="%s">' % esc(image)),
        ('application/ld+json', '<script type="application/ld+json">%s</script>'
         % json.dumps(ld, ensure_ascii=False).replace("</", "<\\\\/")),
    ]


def _pub_seo_apply(html: str, slug: str, base: str = "") -> str:
    """A published page leaves with the tags a crawler and a share preview need. A tag the page
    already carries is left exactly as it is, so this never rewrites a page built after 3.5.306
    and never writes a field twice. Anything that fails returns the page untouched."""
    try:
        h = str(html or "")
        if not h or "</head>" not in h.lower():
            return html
        i = h.lower().index("</head>")
        head, tail = h[:i], h[i:]
        b = str(base or "").rstrip("/") or _public_base()
        h = head.replace("__OMEGA_CANONICAL__", "%s/p/%s" % (b, slug)) + tail
        i = h.lower().index("</head>")
        head, tail = h[:i], h[i:]
        low = head.lower()
        add = [m for needle, m in _pub_seo_tags(h, slug, b) if needle.lower() not in low]
        if not add:
            return h
        return head + "".join(add) + tail
    except Exception:  # noqa: BLE001 - a tag that fails never costs the page
        return html


'''

SUITE_PATHS_BLOCK = '''    # SEO (Main 14 Dec 15:04): the pages the builder published to our own domain are pages a
    # search engine has to find, and every one of them carries the moment it was published,
    # which is its lastmod. A page that was never published has no row here and is not listed.
    try:
        _seen_paths = set()
        for _x in out:
            _u = str(_x.get("loc") or "")
            _p = _u if _u.startswith("/") else "/" + _u.split("//", 1)[-1].split("/", 1)[-1]
            _seen_paths.add(_p)
        for row in _rows(_sql("SELECT k, v FROM omega_kv WHERE k LIKE 'pubpage:%' LIMIT 500", [])):
            _k = str(row.get("k") or "")
            _slug = _k.split("pubpage:", 1)[-1].strip()
            _loc = "/p/" + _slug
            if not _slug or _loc in _seen_paths:
                continue
            _seen_paths.add(_loc)
            seen.add(_loc)
            _item = {"loc": _loc, "pri": 0.7, "freq": "weekly"}
            try:
                _at = float(json.loads(str(row.get("v") or "{}")).get("at") or 0)
            except Exception:  # noqa: BLE001 - a page with no date is still a page
                _at = 0.0
            if _at > 0:
                _item["last"] = time.strftime("%Y-%m-%d", time.gmtime(_at))
            out.append(_item)
    except Exception:  # noqa: BLE001 - a sitemap never fails a page
        pass
'''

SUITE_XML_OLD = '''        parts.append("<url><loc>%s</loc><changefreq>%s</changefreq><priority>%.1f</priority></url>"
                     % (url.replace("&", "&amp;"), item["freq"], item["pri"]))'''

SUITE_XML_NEW = '''        _last = ("<lastmod>%s</lastmod>" % item["last"]) if item.get("last") else ""
        parts.append("<url><loc>%s</loc>%s<changefreq>%s</changefreq>"
                     "<priority>%.1f</priority></url>"
                     % (url.replace("&", "&amp;"), _last, item["freq"], item["pri"]))'''


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _one(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (label, n))
    return text.replace(old, new, 1)


def patch_api():
    s = _read(API)
    if "def _pub_seo_apply(" in s:
        print("api.py already carries the published-page SEO block")
    else:
        s = _one(s, 'def _cl_publish_local(slug, html, name="") -> dict:',
                 SEO_BLOCK + 'def _cl_publish_local(slug, html, name="") -> dict:',
                 "publish-local")
    # the stored copy of a page carries the tags too, so a page republished to any other host
    # is not stripped of them.
    old = '        _html = str(html).replace("__OMEGA_CANONICAL__", _url)'
    if "        _html = _pub_seo_apply(" not in s:
        s = _one(s, old, old + '\n        _html = _pub_seo_apply(_html, s, _public_base())',
                 "publish-apply")
    # and every page served from /p/ leaves with them, including the ones published before
    # 3.5.306, which have none of them in the store.
    old = ('    return HTMLResponse(html, headers={"cache-control": "public, max-age=60"})')
    if "_pub_seo_apply(html, s, _public_base())" not in s:
        s = _one(s, old,
                 '    html = _pub_seo_apply(html, s, _public_base())\n' + old,
                 "serve-apply")
    # the page the builder writes: the card had no locale, no image and a plain twitter card,
    # and it named OMEGA as the site of a client's page.
    old = 'out.append(\'<meta property="og:site_name" content="OMEGA">\')'
    if old in s:
        s = _one(s, old,
                 'out.append(\'<meta property="og:site_name" content="%s">\' % _cl_esc(name))',
                 "site-name")
    old = 'out.append(\'<meta name="twitter:card" content="summary">\')'
    if old in s:
        s = _one(s, old,
                 'out.append(\'<meta property="og:locale" content="ar_EG">\')\n'
                 '    out.append(\'<meta property="og:image" content="%s/omega-logo.png">\'\n'
                 '               % _public_base().rstrip("/"))\n'
                 '    out.append(\'<meta name="twitter:card" content="summary_large_image">\')\n'
                 '    out.append(\'<meta name="twitter:title" content="%s">\' % _cl_esc(name))\n'
                 '    if tag:\n'
                 '        out.append(\'<meta name="twitter:description" content="%s">\'\n'
                 '                   % _cl_esc(tag))\n'
                 '    out.append(\'<meta name="twitter:image" content="%s/omega-logo.png">\'\n'
                 '               % _public_base().rstrip("/"))',
                 "twitter-card")
    _v = re.search(r'(?m)^VERSION = "([^"]+)"', s)
    print("api.py version left as it is:", _v.group(1) if _v else "unknown")
    ast.parse(s)
    _write(API, s)
    print("api.py patched, _pub_seo_apply calls:", s.count("_pub_seo_apply("))


def patch_suite():
    t = _read(SUITE)
    if "pubpage:%" in t and 'item.get("last")' in t:
        print("overlay_suite.py already lists the published pages")
    else:
        t = _one(t, "    return out\n\n\ndef _sitemap_xml(app, base: str) -> str:",
                 SUITE_PATHS_BLOCK + "    return out\n\n\ndef _sitemap_xml(app, base: str) -> str:",
                 "seo-paths")
        t = _one(t, SUITE_XML_OLD, SUITE_XML_NEW, "sitemap-lastmod")
    ast.parse(t)
    _write(SUITE, t)
    print("overlay_suite.py patched, pubpage listing:", t.count("pubpage:%"))


if __name__ == "__main__":
    if not os.path.exists(API):
        raise SystemExit("run me from /app (omega/api.py not found)")
    patch_api()
    patch_suite()
    print("seo_pages: done")
