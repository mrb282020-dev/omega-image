"""The fixed source map (Main, 13 Dec 04:55).

One place that says, for each kind of question, which free source answers it, how the answer is
read off the page, and what makes the row valid. Nothing here invents a value: an entry either
returns rows that carry a number/date the page states, or it returns nothing and says why in the
log. A source that stops answering, or changes its shape, is logged once per call so the map
shows its own rot instead of quietly going empty.

Every row: {"title", "url", "snippet", "date", "source"}.
"""
import html
import json
import hashlib
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

LOG = logging.getLogger("omega.sourcemap")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
HDRS = {"user-agent": UA, "accept-language": "ar-EG,ar;q=0.9,en;q=0.7"}

# What each entry is for, in one line, so the map reads without opening the functions.
KINDS = {
    "news": "current events and headlines",
    "fact": "facts, people, dates, definitions",
    "gold": "gold and silver prices in Egypt",
    "fx": "the pound against foreign currency",
    "mobile": "phone and device prices in Egypt",
    "match": "football results and fixtures",
    "official": "opening hours, addresses, official notices",
    # 3.5.575 (Main 13:13): cars and fuel had no entry at all, so every «سعر» question about
    # them was classified as a phone price and sent to a phone-price site. Measured on 574:
    # four kinds of price question all refused with the same sentence, and the car and fuel ones
    # refused in 3.6s and 2.8s - too fast to be a search that failed.
    "car": "car prices in Egypt",
    "fuel": "fuel prices in Egypt",
    "any": "anything the map does not name",
}


BROWSER = os.environ.get("OMEGA_BROWSER_URL") or "https://omega-browser.onrender.com"
# 1.5.1 (Main, 1 Jan 06:19 EET): the browser service now needs the shared key on every call that
# spends it. This map is the one caller that was already using those endpoints, so it carries the
# key; without it the second door closes and a refused page stays refused. The key is read from the
# environment, never written here, and an unset key simply sends nothing - the service answers 503
# and the map falls back the way it already does when the browser is asleep.
BROWSER_KEY = str(os.environ.get("OMEGA_BROWSER_KEY") or "")
# 3.5.664 (Main 12:37): 50 was the whole turn's patience, and the comment below records one
# read that took 50.6 seconds. Twelve is enough for an awake instance and short enough that a
# sleeping one cannot hold a customer.
BROWSER_BUDGET_S = float(os.environ.get("OMEGA_BROWSER_BUDGET_S") or 25.0)
# 3.5.751 (Main, 1 Jan 06:49 EET): the read used to be capped at 8 seconds, and the real read on
# the service is 10.6-10.7 seconds - measured twice by hosting. So every read was cut before the
# page arrived, the function returned 0 characters, and the map looked open while it was closed:
# no exception, no log, nothing. A cap below the real time is worse than no cap, because it fails
# silently. The ceiling is now above the measurement with room, and a read that still runs out
# raises instead of returning an empty page.
BROWSER_READ_MAX_S = float(os.environ.get("OMEGA_BROWSER_READ_MAX_S") or 25.0)


def _browser_read(url, ms=None):
    """3.5.264 (Main 13:12): a page that refuses plain HTTP is read through our own browser
    service instead. The service is anonymous only and takes one page at a time, and a cold
    instance takes about 35 seconds, so the first call is a warm-up ping and the read gets what
    is left of its own budget. A browser that fails returns nothing and the map keeps its old
    answer; this is a second door on the same source, never a new claim.
    """
    ms = float(ms or BROWSER_BUDGET_S)
    t0 = time.time()
    # 3.5.664 (Main 12:37): the warm-up used to fail and CARRY ON, and `max(6.0, ...)` then
    # guaranteed six more seconds of read against a service that had just refused. A sleeping
    # free-tier instance cost 8 + 6 seconds at best and 50 at worst, on the loop thread, in the
    # answer path. The ping is two seconds and a failed ping RETURNS: an awake instance answers
    # /health in well under a second, and one that does not is not going to serve a page read.
    try:
        urllib.request.urlopen(urllib.request.Request(BROWSER + "/health",
                                                      headers={"user-agent": "omega-map",
                                                               "x-omega-key": BROWSER_KEY}),
                               timeout=2).read()
    except Exception as exc:  # noqa: BLE001 - a warm-up that fails ends this leg
        LOG.info("browser warm-up failed in %dms, not reading: %r",
                 int((time.time() - t0) * 1000), exc)
        return 0, ""
    # 3.5.751: no floor above the caller's own budget. The old `max(6.0, ...)` guaranteed six
    # seconds of read against a service that had just refused, and it also overrode a caller that
    # asked for less. The budget is the budget; only the ceiling above it changed.
    left = min(BROWSER_READ_MAX_S, max(1.5, ms - (time.time() - t0)))
    try:
        u = BROWSER + "/read?" + urllib.parse.urlencode({"url": url})
        with urllib.request.urlopen(urllib.request.Request(
                u, headers=dict(HDRS, **{"x-omega-key": BROWSER_KEY})), timeout=left) as r:
            data = json.loads(r.read().decode("utf-8", "ignore") or "{}")
        text = str(data.get("text") or "")
        if data.get("ok") and text.strip():
            LOG.info("browser read %s in %dms (%d chars)", url, int((time.time() - t0) * 1000),
                     len(text))
            return 200, text
        # 3.5.751: a 200 with an empty body is the failure that hid this defect. It is now an
        # error with a name, so the caller and the log both see it.
        LOG.warning("browser read returned no text for %s after %dms: %r",
                    _src_host(url), int((time.time() - t0) * 1000),
                    str(data.get("error") or "")[:80])
        raise RuntimeError("browser read returned no text for %s" % _src_host(url))
    except RuntimeError:
        raise
    except Exception as exc:  # noqa: BLE001 - a dead leg is not a broken answer, but it is said
        LOG.warning("browser read failed %s after %dms: %r", _src_host(url),
                    int((time.time() - t0) * 1000), exc)
        raise RuntimeError("browser read did not finish for %s (%s)"
                           % (_src_host(url), type(exc).__name__))


_WAF_MARK = "Request Rejected"


def _src_host(url):
    try:
        return urllib.parse.urlsplit(str(url or "")).netloc
    except Exception:  # noqa: BLE001 - a log label is never worth a raise
        return "?"


def _get(url, ms=12.0, fallback=True, expect="page"):
    try:
        req = urllib.request.Request(url, headers=HDRS)
        with urllib.request.urlopen(req, timeout=ms) as r:
            st = r.status
            ctype = str(r.headers.get("content-type") or "")
            raw = r.read().decode("utf-8", "ignore")
            # 3.5.624 (Main 09:42): a 200 that means "rejected" is not a page. CBE's WAF answers
            # the map's own user agent with HTTP 200 and a 269-byte "Request Rejected" body, so a
            # blocked fetch and an empty page were the same thing to every caller: no rows, no
            # error, and an answer that quietly changed shape. The marker is checked first and
            # unconditionally - no real rates page contains that phrase at any size. The size
            # floor is narrower: only an HTML body where rows were expected, because plenty of
            # legitimate sources are small (a JSON object, an RSS item, a redirect stub) and
            # failing those loudly would break a source that works today. Both name the host.
            if _WAF_MARK in (raw or ""):
                LOG.warning("source rejected by a waf: host=%s bytes=%d ctype=%s",
                            _src_host(url), len(raw or ""), ctype[:40])
                raise RuntimeError("waf rejection from %s" % _src_host(url))
            if (expect == "rows" and len(raw or "") < 2048
                    and ("html" in ctype.lower() or str(raw or "").lstrip()[:1] == "<")):
                LOG.warning("source returned a stub, not rows: host=%s bytes=%d ctype=%s",
                            _src_host(url), len(raw or ""), ctype[:40])
                raise RuntimeError("stub body from %s" % _src_host(url))
            return st, raw
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 405, 406, 409, 429, 503) and fallback:
            return _browser_read(url)
        raise
    except Exception:  # noqa: BLE001 - a refused or dead plain request gets the second door
        # 3.5.589 (Main 16:28): the browser door has no budget of its own. One google-news read
        # spent 50.6 seconds in it during a local run, and that is the whole turn's patience for
        # a price question. A price leg asks with a short timeout and no second door.
        if not fallback:
            raise
        st, raw = _browser_read(url)
        if st:
            return st, raw
        raise


def _text(raw):
    # 3.5.588 (Main 16:14): Google News puts the description in CDATA with the tags escaped, so
    # stripping before unescaping handed the answer a literal <a href=...>. Decode first, then
    # strip, so a snippet is prose in every feed.
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw or "", flags=re.S)
    t = re.sub(r"<[^>]+>", " ", html.unescape(t))
    return re.sub(r"\s+", " ", t)


def _rss_items(raw, n=5):
    out = []
    for m in re.finditer(r"<item>(.*?)</item>", raw or "", re.S):
        b = m.group(1)

        def pick(tag):
            x = re.search(r"<%s>(.*?)</%s>" % (tag, tag), b, re.S)
            return _text(x.group(1)).strip() if x else ""
        url = pick("link")
        title = pick("title")
        if url and title:
            out.append({"title": title[:160], "url": url, "snippet": pick("description")[:400],
                        "date": pick("pubDate")[:32], "source": "bing-rss"})
    return out[:n]


# --- entries -------------------------------------------------------------------------------

def _news(q, n):
    """Google News RSS: headline, link, its own date. Arabic locale."""
    u = ("https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar"
         % urllib.parse.quote(q))
    st, raw = _get(u, 5.0, fallback=False)
    rows = []
    for m in re.finditer(r"<item>(.*?)</item>", raw, re.S):
        b = m.group(1)
        g = lambda t: (_text(re.search(r"<%s>(.*?)</%s>" % (t, t), b, re.S).group(1)).strip()
                       if re.search(r"<%s>(.*?)</%s>" % (t, t), b, re.S) else "")
        if g("title") and g("link"):
            rows.append({"title": g("title")[:160], "url": g("link"),
                         "snippet": g("description")[:400], "date": g("pubDate")[:32],
                         "source": "google-news"})
        if len(rows) >= n:
            break
    return rows


def _fact(q, n):
    """Wikipedia search, then Wikidata for a bare entity. Two shapes, same validation: a page."""
    lang = "ar"
    u = ("https://%s.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=%d"
         "&srsearch=%s" % (lang, n, urllib.parse.quote(q)))
    req = urllib.request.Request(u, headers={
        "user-agent": "omega-sourcemap/1.0 (https://omega-ai-z5fx.onrender.com)",
        "accept-language": "ar-EG,ar;q=0.9"})
    with urllib.request.urlopen(req, timeout=12.0) as r:
        st, raw = r.status, r.read().decode("utf-8", "ignore")
    j = json.loads(raw or "{}")
    rows = []
    for s in (j.get("query", {}).get("search") or [])[:n]:
        rows.append({"title": s.get("title", ""),
                     "url": "https://%s.wikipedia.org/wiki/%s"
                            % (lang, urllib.parse.quote(str(s.get("title", "")).replace(" ", "_"))),
                     "snippet": _text(s.get("snippet", ""))[:400], "date": "",
                     "source": "wikipedia-ar"})
    return rows


def _gold(q, n):
    """theprice1.com, the gold table: each karat with its buy and sell price, and the page's
    own «آخر تحديث» date. Measured 13 Dec: عيار 21 = 5,905 جنيه بيع / 5,881 شراء."""
    u = "https://theprice1.com/gold-prices-today-in-egypt/"
    st, raw = _get(u, expect="rows")
    if st != 200:
        raise RuntimeError("http %s" % st)
    t = _text(raw)
    day = ""
    m = re.search(r"آخر تحديث:?\s*([^—]{0,40}?\d{1,2}\s+\S+\s+\d{4})", t)
    if m:
        day = m.group(1).strip()[:40]
    rows = []
    for mm in re.finditer(r"عيار\s*(24|21|18|14)\s*([\d,]{3,})\s*جنيه\s*([\d,]{3,})\s*جنيه", t):
        rows.append({"title": "سعر الذهب عيار %s" % mm.group(1), "url": u,
                     "snippet": "عيار %s: بيع %s جنيه، شراء %s جنيه"
                                % (mm.group(1), mm.group(2), mm.group(3)),
                     "date": day, "source": "theprice1"})
        if len(rows) >= 4:
            break
    if len(rows) > 1:
        line = " | ".join(r["snippet"] for r in rows)
        rows = [{"title": "أسعار الذهب في مصر اليوم", "url": u, "snippet": line[:400],
                 "date": day, "source": "theprice1"}]
    return rows


def _fx(q, n):
    """The Central Bank of Egypt's market rates, with the bank's own update date.

    Measured 13 Dec: «آخر تحديث لأسعار السوق بالجنيه المصرى 10 ديسمبر 2026 العملة شراء بيع
    دولار أمريكى 54.1996 54.2996 يورو 58.7849 59.1703».
    """
    u = "https://www.cbe.org.eg/ar/economic-research/statistics/exchange-rates"
    st, raw = _get(u, expect="rows")
    if st != 200:
        raise RuntimeError("http %s" % st)
    t = _text(raw)
    day = ""
    m = re.search(r"(?:آخر تحديث[^0-9]{0,60})?(\d{1,2}\s+(?:يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)\s+\d{4})", t)
    if m:
        day = m.group(1).strip()[:32]
    rows = []
    for mm in re.finditer(r"(دولار أمريكى|دولار أمريكي|يورو|جنيه إسترلينى|ريال سعودى)\s+"
                          r"([\d.]+)\s+([\d.]+)", t):
        rows.append({"title": "سعر الصرف — %s" % mm.group(1), "url": u,
                     "snippet": "%s: شراء %s جنيه، بيع %s جنيه"
                                % (mm.group(1), mm.group(2), mm.group(3)),
                     "date": day, "source": "cbe"})
        if len(rows) >= 4:
            break
    if len(rows) > 1:
        line = " | ".join(r["snippet"] for r in rows)
        rows = [{"title": "أسعار السوق بالجنيه المصري — البنك المركزي", "url": u,
                 "snippet": line[:400], "date": day, "source": "cbe"}]
    return rows


def _mobile(q, n):
    """Aggregate Egyptian price pages that answer; the big stores are blocked (measured)."""
    rows = []
    for host, u in (
        ("phones7", "https://phones7.com/eg/prices/%s-price-in-egypt/"),
    ):
        slug = re.sub(r"[^a-z0-9]+", "-", str(q).lower()).strip("-")[:40]
        # 3.5.588 (Main 16:14): the Arabic question reduced to "3" and the site answered 404 in
        # 212ms. A slug with no Latin word is a page that cannot exist, so it is not requested.
        if not re.search(r"[a-z]{2,}", slug):
            LOG.info("sourcemap mobile %s skipped: no latin product name in %r", host, str(q)[:40])
            continue
        try:
            st, raw = _get(u % slug, expect="rows")
        except Exception as exc:  # noqa: BLE001
            LOG.info("sourcemap mobile %s err=%r", host, repr(exc)[:80])
            continue
        t = _text(raw)
        m = re.search(r"([\d][\d,\.]{3,})\s*(?:جنيه|EGP)", t)
        if m:
            rows.append({"title": "سعر %s على %s" % (q, host), "url": u % slug,
                         "snippet": m.group(0), "date": "", "source": host})
    return rows


def _match(q, n):
    """Filgoal's own homepage feed: the result sentence, both teams, the score, the league.

    Measured 13 Dec on the live page: «فوز النصر على الشباب 2-1 (الدوري السعودي)»، «تعادل
    اتحاد جدة 1-1 أهلي جدة (الدوري السعودي)»، «هدف فوز أبو قير للأسمدة على سموحة 1-0
    (الدوري المصري)». The homepage is the source of the sentence; the row keeps filgoal's URL.
    """
    u = "https://www.filgoal.com/"
    st, raw = _get(u)
    if st != 200:
        raise RuntimeError("http %s" % st)
    t = _text(raw)
    rows = []
    pat = (r"(?:ملخص\s+)?(?:هدف\s+)?(فوز|تعادل|خسارة)\s+([\u0621-\u064a0-9 ]{3,40}?)\s+"
           r"(?:على|مع|أمام|من)\s+([\u0621-\u064a0-9 ]{3,40}?)\s+(\d{1,2})\s*-\s*(\d{1,2})"
           r"\s*(?:\(([^)]{3,40})\))?")
    tk = _tokens(q)
    for m in re.finditer(pat, t):
        line = m.group(0).strip()
        if tk and not any(w in line for w in tk):
            continue
        rows.append({"title": line[:160], "url": u, "snippet": line[:300],
                     "date": "", "source": "filgoal"})
        if len(rows) >= n:
            break
    return rows


# 3.5.266 (Main 13:52): official pages we have actually read through our own browser service,
# each with the date it answered 200 there. A page is added only after that check, never from
# memory, and a question that matches none of them is refused rather than guessed.
OFFICIAL_PAGES = (
    ("https://www.eta.gov.eg/ar/home", "2026-12-13",
     ("ضريبة", "ضرائب", "مصلحة الضرائب", "eta.gov")),
    ("http://rta.gov.eg/", "2026-12-13",
     ("الشهر العقاري", "ضريبة عقارية", "rta.gov")),
)


def _official(q, n):
    """The official page for a question that names one of the services we verified.

    The list above is the whole allowance: each entry was opened through the browser service
    and answered 200 there on the date it carries. The read goes through _get, so a page that
    refuses a plain request still arrives. A row carries a sentence from the page itself and
    the date the page was verified; no match means no row, and the answer stays a refusal.
    """
    rows = []
    text_q = str(q or "")
    for url, seen, words in OFFICIAL_PAGES:
        if not any(w in text_q for w in words):
            continue
        try:
            st, raw = _get(url)
        except Exception as exc:  # noqa: BLE001 - a dead leg is not a broken answer
            LOG.info("sourcemap official %s err=%r", url, repr(exc)[:60])
            continue
        if st != 200:
            LOG.info("sourcemap official %s http %s", url, st)
            continue
        t = _text(raw)
        title = "صفحة رسمية"
        mt = re.search(r"<title[^>]*>(.*?)</title>", raw or "", re.S | re.I)
        if mt:
            title = _text(mt.group(1)).strip()[:120] or title
        sent = ""
        for cand in re.split(r"[.\u06d4\u061b\n]", t):
            cand = cand.strip()
            if len(cand) < 25 or len(cand) > 320:
                continue
            if not any(w in cand for w in words):
                continue
            # a row is a sentence that states a time, or an official notice with a year in it;
            # navigation text and menu labels are not an answer.
            if (re.search(r"(?:من|يبدأ|تبدأ|مواعيد|ساعات)[^.؛\n]{0,80}"
                          r"(?:صباح|مساء|\d{1,2}\s*[:：]\s*\d{2})", cand)
                    or re.search(r"(?:قرار|بيان|إعلان)[^.؛\n]{0,80}\d{4}", cand)):
                sent = cand[:300]
                break
        if sent:
            rows.append({"title": title, "url": url, "snippet": sent,
                         "date": seen, "source": "official"})
            if len(rows) >= n:
                break
    return rows


def _tokens(q):
    return [w for w in re.findall(r"[\w\u0621-\u064a]{3,}", str(q or ""))
            if w not in ("سعر", "بكام", "كام", "في", "من", "على", "النهاردة", "دلوقتي")]


def _any(q, n):
    """The fallback: Bing RSS, plain URL, locale in the header.

    A fallback row still has to be about the question: measured 13 Dec, the gold question came
    back with «Andy Jassy - Wikipedia». A row survives only when it shares a real word with
    the question, in its title or its snippet.
    """
    u = "https://www.bing.com/search?q=%s&format=rss" % urllib.parse.quote(q)
    st, raw = _get(u)
    rows = _rss_items(raw, max(n * 3, 8))
    tk = _tokens(q)
    keep = []
    for r in rows:
        hay = (r.get("title") or "") + " " + (r.get("snippet") or "")
        if not tk or any(t in hay for t in tk):
            keep.append(r)
        else:
            LOG.info("sourcemap bing-rss dropped off-topic url=%s", (r.get("url") or "")[:60])
        if len(keep) >= n:
            break
    return keep


# 3.5.588 (Main 16:14): the price leg. Google News is the one source measured today that
# answers an Arabic price question with a number - «قائمة أسعار الكنبة السرير في مصر.. تبدأ من
# 2000 جنيه». The raw sentence is a bad query though: «كنبة 3 مقاعد» matched car adverts, and
# «أسعار تلفزيون» matched a television channel. So the query is built from the question's own
# head noun, a row has to mention that noun, and a row that states a price comes first.
_PRICE_RE = re.compile(r"[\d][\d,\.]{2,}\s*(?:جنيه|ج\.م|جنيهًا|جنيها|EGP)")
_PRICE_STOP = {"سعر", "أسعار", "اسعار", "بكام", "بكم", "كام", "النهاردة", "النهارده", "اليوم",
               "دلوقتي", "في", "من", "على", "مصر", "لو", "سمحت", "فضلك", "عايز", "اعرف",
               "أعرف", "ايه", "إيه", "قد", "إيه", "كام؟"}


def _ar_norm(t):
    """Alef and hamza folded, so «ايفون» matches «آيفون» in a headline."""
    return re.sub(r"[أإآٱ]", "ا", str(t or "")).replace("ى", "ي")


def _price_terms(q):
    """The head noun of a price question and the first two words of it, for two queries."""
    toks = [w for w in re.findall(r"[\w\u0621-\u064a]{2,}", str(q or ""))
            if w not in _PRICE_STOP]
    if not toks:
        return "", ""
    return toks[0], " ".join(toks[:2])


def _news_price(q, n):
    """News rows that price the thing that was asked about, a priced row first."""
    head, two = _price_terms(q)
    if not head:
        return _news(q, n)
    best = []
    for _q in ("أسعار " + head, "أسعار " + two):
        try:
            rows = _news(_q, max(int(n) * 3, 8)) or []
        except Exception as exc:  # noqa: BLE001 - a dead leg is not a failed answer
            LOG.info("sourcemap news-price query %r err=%r", _q, repr(exc)[:80])
            continue
        _h = _ar_norm(head)
        keep = [r for r in rows
                if _h in _ar_norm((r.get("title") or "") + " " + (r.get("snippet") or ""))]
        priced = [r for r in keep
                  if _PRICE_RE.search((r.get("title") or "") + " " + (r.get("snippet") or ""))]
        if priced:
            LOG.info("sourcemap news-price q=%r priced=%d kept=%d", _q, len(priced), len(keep))
            return priced[:n]
        if keep and not best:
            best = keep
        LOG.info("sourcemap news-price q=%r priced=0 kept=%d", _q, len(keep))
    return best[:n]


def _match_fallback(q, n):
    """When the feed has no line for this team: only a row that states a score counts."""
    rows = _any(q, n * 3)
    out = [r for r in rows if re.search(r"\d\s*[-–]\s*\d", (r.get("title") or "") + " " + (r.get("snippet") or ""))]
    for r in rows:
        if r not in out:
            LOG.info("sourcemap match dropped no-score url=%s", (r.get("url") or "")[:60])
    return out[:n]


ROUTES = {
    "news": [("google-news", _news)],
    "fact": [("wikipedia-ar", _fact)],
    "gold": [("theprice1", _gold), ("any", _any)],
    "fx": [("cbe", _fx), ("any", _any)],
    # 3.5.588 (Main 16:14): google-news is the first leg for a price question because it is the
    # one source measured today that answers in Arabic with a number in the text - «القاهرة -
    # أسوان بـ 150 جنيها», «خصومات تصل إلى 809 جنيهات». Bing's RSS returned ten IMDb pages for
    # the fuel question, which the token filter correctly dropped, and that zero was being read
    # as "no answer exists".
    "goods": [("google-news-price", _news_price), ("bing-rss", _any)],
    "mobile": [("phones7", _mobile), ("google-news-price", _news_price), ("any", _any)],
    "match": [("filgoal", _match), ("bing-rss", _match_fallback)],
    "official": [("official", _official), ("any", _any)],
    "car": [("google-news-price", _news_price), ("bing-rss", _any)],
    "fuel": [("google-news-price", _news_price), ("bing-rss", _any)],
    "any": [("bing-rss", _any)],
}

# Measured from this machine on 13 Dec 04:55 (the app's own network may differ; the log below
# is what tells us). Blocked ones stay in the file, marked, and are not called.
BLOCKED = {
    "btech.com": "HTTP 520 from here and from Render",
    "2b.com.eg": "HTTP 403",
    "jumia.com.eg": "HTTP 403",
}


# 3.5.587 (Main 15:59): the last few decisions, where a person can read them. The 575 log line
# writes to stdout, which nobody outside the container can read - so two open defects (the price
# refusal and the news alternation) were blocked on visibility rather than on cleverness. No user
# text and no identity: a hash prefix of the question, the kind, each source and its row count.
_RECENT = []
_RECENT_MAX = 20


_KEY = {"n": 0}


def recent(limit: int = 12) -> list:
    """The last decisions, newest last. What /diag/sources returns."""
    out = []
    for e in list(_RECENT)[-int(limit or 12):]:
        out.append({k: v for k, v in e.items() if k != "_k"})
    return out


_CUR = {"k": None}


def begin_turn(kind="turn"):
    """3.5.634: one record per chat turn, written before anything is fetched.

    633 gave a turn a record only when the source map was consulted, so a turn that never
    reached the map wrote its counts into whatever record was newest - the previous turn's -
    and two turns became one row with mixed numbers. Now every turn starts a row, and a fetch
    stamps that row instead of making a second one.
    """
    try:
        _KEY["n"] = int(_KEY["n"]) + 1
        _k = _KEY["n"]
        _CUR["k"] = _k
        _remember({"at": int(time.time()), "kind": str(kind or "turn")[:16], "sources": [],
                   "verdict": "turn", "ms": 0, "_k": _k})
        return _k
    except Exception as exc:  # noqa: BLE001 - a missing row never costs an answer
        LOG.info("sourcemap begin_turn skipped %r", exc)
        return None


def _stamp(k, fields):
    """Write fields into the record for this turn, or append one if it does not exist."""
    try:
        for e in reversed(_RECENT):
            if e.get("_k") == k:
                e.update(fields)
                return True
    except Exception as exc:  # noqa: BLE001
        LOG.info("sourcemap stamp lookup skipped %r", exc)
    try:
        row = dict(fields)
        row["_k"] = k
        _remember(row)
        return True
    except Exception as exc:  # noqa: BLE001
        LOG.info("sourcemap stamp skipped %r", exc)
        return False


def last_key():
    """The key of the newest record, so a later decision in the same turn can find it."""
    try:
        return _RECENT[-1].get("_k") if _RECENT else None
    except Exception:  # noqa: BLE001 - a missing key is never an error
        return None


def state_of(key):
    """3.5.657: the three states a price turn can be in, and the field each one reads.

    found-and-current  -> `found` True and `day` equals today's date: a figure we could use.
    found-but-stale    -> `found` True and `day` is another date: the source answered, with an
                          older figure. Refusing is right; saying "no source" is not.
    not-found          -> `found` False: no source produced a row at all.
    `found` and `day` are written where the fetch happens, because the payload's `sources`
    are empty by the time the exit guard decides, which is how `exit_discard` came to print
    the no-source sentence.
    """
    try:
        for e in reversed(_RECENT):
            if e.get("_k") == key:
                return {"found": bool(e.get("found") or e.get("verdict") == "rows"),
                        "day": str(e.get("day") or "")[:32], "kind": str(e.get("kind") or "")}
    except Exception as exc:  # noqa: BLE001 - an unreadable record is an unknown state
        LOG.info("sourcemap state skipped %r", exc)
    return {"found": False, "day": "", "kind": ""}


def mark(key=None, **fields):
    """3.5.631: attach a later fact to the record this turn already wrote.

    The record is written where the source is fetched, which runs in a worker thread; the
    decisions that matter happen later, in the route. A key travels between them, and with no
    key the newest record is used - which is right for a kind whose fetch the route never sees.
    Numbers and short labels only: this ring is public.
    """
    try:
        # 3.5.633: `emit` is a sequence, not a field. 631 kept only the last writer and the
        # exit guard overwrote the two labels that would have named the site, so the reading
        # narrowed the window and not the culprit. `emits` keeps the order, newest last.
        _em = fields.pop("emit", None)
        target = None
        if key is None:
            # 3.5.634: a mark with no key belongs to no turn and is dropped. 633 fell back to
            # the newest record, which is how one turn's counts landed in another turn's row.
            return False
        for e in reversed(_RECENT):
            if e.get("_k") == key:
                target = e
                break
        if target is None:
            return False
        if _em:
            _seq = target.get("emits")
            if not isinstance(_seq, list):
                _seq = []
            _seq.append(str(_em)[:24])
            target["emits"] = _seq[-6:]
            target["emit"] = str(_em)[:24]
        target.update(fields)
        return True
    except Exception as exc:  # noqa: BLE001 - a lost mark never fails an answer
        LOG.info("sourcemap mark skipped %r", exc)
    return False


def _remember(entry: dict) -> None:
    try:
        _RECENT.append(entry)
        if len(_RECENT) > _RECENT_MAX:
            del _RECENT[:-_RECENT_MAX]
    except Exception as exc:  # noqa: BLE001 - a lost record never fails an answer
        LOG.info("sourcemap record skipped %r", exc)


def fetch(kind, q, n=5):
    """Rows for this kind of question, or [] with the reason in the log."""
    if _CUR.get("k") is None:
        try:
            _KEY["n"] = int(_KEY["n"]) + 1
        except Exception as _kexc:  # noqa: BLE001 - a key never blocks a fetch
            LOG.info("sourcemap key skipped %r", _kexc)
    kind = kind if kind in ROUTES else "any"
    t0 = time.time()
    _tried = []
    for name, fn in ROUTES[kind]:
        try:
            rows = fn(q, n) or []
        except Exception as exc:  # noqa: BLE001 - one dead source is not a failed answer
            LOG.warning("sourcemap %s/%s failed err=%r", kind, name, repr(exc)[:120])
            continue
        _tried.append({"source": name, "rows": len(rows)})
        if rows:
            LOG.info("sourcemap %s/%s rows=%d ms=%d", kind, name, len(rows),
                     int((time.time() - t0) * 1000))
            # 3.5.627 (Main 10:48): the decision, not the person. The question's hash and its
            # length are gone from the public ring: the hash added exactly one thing - the power
            # to confirm that a specific question was asked recently - and that is a fact about a
            # customer. The timestamp already correlates a turn with the ring.
            # 3.5.657 (Main 21 Dec 08:09): the card's own date travels with the record, so the
            # router can tell "found today's figure" from "found yesterday's" without asking
            # the payload - the payload's sources are already empty by the time it decides.
            _day0 = ""
            try:
                _day0 = str(next((r.get("date") for r in rows if r.get("date")), "") or "")[:32]
            except Exception as _dexc:  # noqa: BLE001 - a missing date is not a missing row
                LOG.info("sourcemap day skipped %r", _dexc)
            _stamp(_CUR.get("k") if _CUR.get("k") is not None else _KEY["n"],
                   {"at": int(time.time()), "kind": kind, "sources": _tried,
                    "verdict": "rows", "found": True, "day": _day0,
                    "ms": int((time.time() - t0) * 1000)})
            return rows
        LOG.info("sourcemap %s/%s rows=0 ms=%d", kind, name, int((time.time() - t0) * 1000))
    # 3.5.575 (Main 13:13): one line that says the whole route was walked. Without it a refusal
    # could not be told apart from a routing miss, which is why this ticket sat open for days:
    # the same sentence answered both.
    LOG.info("sourcemap %s exhausted sources=%s rows=0 ms=%d q=%r", kind,
             [n for n, _f in ROUTES[kind]], int((time.time() - t0) * 1000), str(q)[:80])
    _stamp(_CUR.get("k") if _CUR.get("k") is not None else _KEY["n"],
           {"at": int(time.time()), "kind": kind, "sources": _tried,
            "verdict": "empty", "found": False, "day": "",
            "ms": int((time.time() - t0) * 1000)})
    return []


def classify(msg):
    """Which entry a question belongs to. Order matters: a price of gold is not a fact."""
    m = str(msg or "")
    if re.search(r"ذهب|دهب|فضة|جرام", m):
        return "gold"
    if re.search(r"دولار|يورو|ريال|عملة|صرف", m):
        return "fx"
    # 3.5.262 (Main 10:22): «صيدلية مفتوحة في اسكندرية دلوقتي» is the same question as «يفتح»,
    # and it missed the gate on the word alone, so it went through the whole search chain and
    # then refused 30 seconds later.
    if re.search(r"مواعيد|يفتح|يقفل|مفتوح|مفتوحة|شغال دلوقتي|شغّال دلوقتي|متاح دلوقتي|"
                 r"عنوان|فرع|ساعات العمل", m):
        return "official"
    if re.search(r"ماتش|مباراة|مباراه|نتيجة|الدوري|ملعب", m):
        return "match"
    # 3.5.575: a price question is not a phone question. Fuel and cars are named before the
    # generic price rule, because that rule sent every «سعر …» to the phone-price entry.
    if re.search(r"بنزين|سولار|مازوت|ديزل|وقود|كيروسين|petrol|diesel|gasoline", m):
        return "fuel"
    if re.search(r"عربي(ة|ه)|سيار(ة|ه)|سيارات|تويوتا|كورولا|هيونداي|كيا|نيسان|ميتسوبيشي|"
                 r"شيفروليه|فيات|رينو|سكودا|سوزوكي|مازدا|هوندا|مرسيدس|بي ?إم|bmw|لادا|موديل|"
                 r"شيري|بي واي دي|byd|mg|جيلي", m):
        return "car"
    # 3.5.588 (Main 16:14): «سعر كنبة 3 مقاعد كام؟» was classified mobile, so a phone price site
    # was asked for it, slugged the whole Arabic sentence to "3", and answered 404. A sofa is not
    # a phone. Goods are named before the phone brands because «تلفزيون سامسونج» carries a phone
    # brand and is not a phone; the generic price rule below no longer means "phone" either.
    if re.search(r"كنب|كنبة|أنتريه|انتريه|سرير|مرتبة|مراتب|سجادة|ستارة|دولاب|مكتب|كرسي|"
                 r"طقم|أثاث|اثاث|مفروشات|تلفزيون|تليفزيون|شاشة|ثلاجة|تلاجة|غسالة|تكييف|"
                 r"مكيف|بوتاجاز|فرن|ميكروويف|ديب فريزر|لابتوب|تابلت|ساعة|كاميرا|مروحة|"
                 r"سخان|مكواة|خلاط|مطبخ|صالة|غرفة|مفروشة", m):
        return "goods"
    if re.search(r"ايفون|آيفون|iphone|شاومي|xiaomi|أوبو|اوبو|oppo|ريلمي|realme|هواوي|huawei|"
                 r"سامسونج|samsung|نوكيا|nokia|موبايل|تليفون|هاتف|redmi|infinix|تكنو|tecno|"
                 r"فيفو|vivo|ون بلس|oneplus", m):
        return "mobile"
    if re.search(r"سعر|بكام|بكم|أسعار|اسعار|تمن", m):
        return "goods"
    if re.search(r"أخبار|اخبار|آخر الأخبار|جديد", m):
        return "news"
    return "fact"
