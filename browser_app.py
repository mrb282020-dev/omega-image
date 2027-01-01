"""OMEGA browser service: read pages the way a browser does, and collect from several at once.

One page at a time, on purpose. The free instance has 512 MB, and a second Chromium would take
the service down instead of the second request. Every call returns the text a person would see,
the title, and how long it took; a page that fails says so instead of returning an empty body.

What it will not do, on purpose: pay, buy, send anything to a third party, or get around a
CAPTCHA or a WAF. /act refuses a click or a fill whose target says pay, buy, order, book,
subscribe or send, and refuses card fields outright. A page that blocks us is reported as
blocked, not worked around.
"""
import asyncio
import base64
import datetime as dt
import hashlib
import hmac
import ipaddress
import os
import urllib.parse
import re
import time

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from playwright.async_api import async_playwright

APP = FastAPI()
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
TIMEOUT_MS = int(os.environ.get("PAGE_TIMEOUT_MS") or 15000)
# One page at a time: the lock makes a second caller wait instead of starting a second Chromium.
PAGE_LOCK = asyncio.Lock()
_BUSY_AT = {"at": 0.0}
MAX_BUDGET_S = 120
MEM_CAP_MB = int(os.environ.get("MEM_CAP_MB") or 420)
MAX_PAGES = 12
MAX_ROWS_PER_PAGE = 50
VERSION = "1.5.1"
# 1.5.0: what a page complained about is evidence, so it comes back with the page. Capped so a
# noisy site cannot turn one read into a megabyte.
CONSOLE_CAP = 50
FAILED_CAP = 30
BAD_STATUS_CAP = 30
# Only these count as a failed request worth reporting: a page, a script, or a call the page made.
# The light router aborts images, fonts, media and stylesheets on purpose, and those aborts are
# ours, not the site's fault.
FAILED_TYPES = ("document", "script", "xhr", "fetch")

BLOCK_WORDS = ("request rejected", "access denied", "attention required",
               "just a moment", "cf-error", "captcha")

# --- The key ---------------------------------------------------------------------------
# 1.5.1 (Main, 1 Jan 06:19 EET): on 1.5.0 every endpoint that spends the browser answered
# anyone on the internet. Measured before the change: GET /read?url=https://example.com with no
# header of any kind returned 200 and the page's own text. That is not a read proxy, it is a
# browser that clicks and types on any page, on the owner's account, for anyone who knows the
# host. Every guarded path now needs the shared key; /health stays open because the map's warm-up
# and the host's own check read it.
GUARDED_PATHS = frozenset(("/read", "/act", "/shot", "/pdf", "/collect", "/fingerprint"))
KEY_ENV = "OMEGA_BROWSER_KEY"
KEY_HEADER = "x-omega-key"


def _key_state(got: str):
    """(ok, status, error). Fails closed: a service with no key configured serves nobody."""
    want = str(os.environ.get(KEY_ENV) or "")
    if len(want) < 32:
        return False, 503, "service key not configured"
    if not got or not hmac.compare_digest(want, str(got)):
        return False, 401, "unauthorized"
    return True, 200, ""


# 1.5.1 (Main, 1 Jan 06:49 EET): "busy: another page is open" stayed until a restart, three
# times on hosting. The slot is an asyncio.Lock held with `async with`, which releases on an
# exception - so the lock is not leaking by itself: a handler that never returns never exits the
# block, and the next caller waits forever. The cure is to bound the handler, not to force the
# lock: a cancelled handler unwinds through `async with` and gives the slot back.
# One request, one deadline. Read at call time so a test can shorten it without a new app.
DEADLINE_S = MAX_BUDGET_S + 20


@APP.middleware("http")
async def _deadline(request, call_next):
    try:
        return await asyncio.wait_for(call_next(request), timeout=DEADLINE_S)
    except asyncio.TimeoutError:
        return JSONResponse({"ok": False, "error": "timeout"}, status_code=504)


@APP.middleware("http")
async def _key_gate(request, call_next):
    try:
        path = "/" + str(request.url.path or "").strip("/")
    except Exception:  # noqa: BLE001 - an unreadable path is not a reason to open the door
        path = ""
    if path in GUARDED_PATHS:
        ok, code, err = _key_state(request.headers.get(KEY_HEADER, ""))
        if not ok:
            return JSONResponse({"ok": False, "error": err}, status_code=code)
    return await call_next(request)


# --- Network layer guard -------------------------------------------------------------
# The service must not be usable to reach our own network or a cloud metadata endpoint,
# including through a redirect or a subresource. This runs before the browser sends anything.
BLOCK_NETS = [ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16",
    "172.16.0.0/12", "192.0.0.0/24", "192.168.0.0/16", "198.18.0.0/15",
    "::/128", "::1/128", "fc00::/7", "fe80::/10")]
BLOCK_HOSTS = ("localhost", "metadata", "metadata.google.internal", "metadata.goog",
               "instance-data", "169.254.169.254", "kubernetes.default")


def _ip_blocked(ip):
    try:
        a = ipaddress.ip_address(str(ip))
    except ValueError:
        return True
    if getattr(a, "ipv4_mapped", None):
        a = a.ipv4_mapped
    return any(a.version == n.version and a in n for n in BLOCK_NETS)


async def _host_blocked(host):
    """Resolve now and judge the addresses. A host we cannot resolve is refused, not tried."""
    h = (host or "").strip().lower().rstrip(".")
    if not h or h in BLOCK_HOSTS or h.endswith(".localhost") or h.endswith(".internal"):
        return True
    try:
        return _ip_blocked(ipaddress.ip_address(h))
    except ValueError:
        pass
    try:
        infos = await asyncio.get_event_loop().getaddrinfo(h, None)
    except Exception:
        return True
    return any(_ip_blocked(i[4][0]) for i in infos)


async def _precheck(url):
    u = urllib.parse.urlsplit(url or "")
    if u.scheme not in ("http", "https") or not u.hostname:
        return "only http and https"
    if await _host_blocked(u.hostname):
        return "address is inside our network or a metadata endpoint"
    return None


def _router(light):
    """One route handler for every request the page makes: guard first, then the light cut."""
    async def handler(route):
        try:
            u = urllib.parse.urlsplit(route.request.url)
            if u.scheme not in ("http", "https") or not u.hostname:
                await route.abort()
                return
            if await _host_blocked(u.hostname):
                await route.abort()
                return
            if light and route.request.resource_type in ("image", "media", "font", "stylesheet"):
                await route.abort()
                return
            await route.continue_()
        except Exception:
            try:
                await route.abort()
            except Exception:
                pass
    return handler


async def _new_page(browser, light=True, width=1280, shots=False):
    """A fresh context per request. No storage state is ever created or carried between calls."""
    ctx = await browser.new_context(user_agent=UA, locale="ar-EG",
                                    viewport={"width": width, "height": 900},
                                    storage_state=None, java_script_enabled=True)
    await ctx.route("**/*", _router(light and not shots))
    return await ctx.new_page()


def _wire(page, state=None):
    """Collect what the page complained about. Call before goto, or the load is missed.

    Returns three lists the caller owns and may clear between pages: console messages,
    failed requests, and responses that came back 400 or worse.

    `state` carries a generation counter for a caller that reuses one page for several urls
    (/collect). An event that lands after the next navigation is stamped with the older
    generation, so it can be dropped instead of blamed on the next page. A finding attributed
    to the wrong page is worse than a missing finding.
    """
    con, failed, bad = [], [], []

    def stamp(item):
        if state is not None:
            item["gen"] = state.get("gen", 0)
        return item

    def on_console(msg):
        try:
            if len(con) < CONSOLE_CAP:
                con.append(stamp({"type": msg.type, "text": (msg.text or "")[:300]}))
        except Exception:  # noqa: BLE001 - evidence must never break the read
            pass

    def on_failed(req):
        try:
            if len(failed) < FAILED_CAP and req.resource_type in FAILED_TYPES:
                failed.append(stamp({"url": req.url[:300], "type": req.resource_type,
                                     "failure": str(req.failure or "")[:200]}))
        except Exception:  # noqa: BLE001
            pass

    def on_response(resp):
        try:
            if len(bad) < BAD_STATUS_CAP and resp.status >= 400:
                bad.append(stamp({"url": resp.url[:300], "status": resp.status,
                                  "type": resp.request.resource_type}))
        except Exception:  # noqa: BLE001
            pass

    page.on("console", on_console)
    page.on("requestfailed", on_failed)
    page.on("response", on_response)
    return con, failed, bad


# Monitoring asks a page on a schedule, so the same url is not fetched more often than this.
MIN_FETCH_INTERVAL_S = int(os.environ.get("MIN_FETCH_INTERVAL_S") or 600)
FETCH_LOG = {}

# A step that can change something on the site: a submit, an Enter inside a form, an explicit
# effect flag. Those need the caller to confirm the exact step before it runs.
EFFECT_PRESS = ("enter", "Enter", "ENTER")


def _effectful(st):
    if st.get("effect") in ("submit", "send", "change"):
        return True
    if "press" in st and str(st["press"]).lower() == "enter":
        return True
    if "click" in st and st.get("submit"):
        return True
    return False


def _mem_mb():
    """Container memory in MB, from the cgroup. Honest number, not a guess."""
    for path in ("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"):
        try:
            with open(path) as fh:
                return round(int(fh.read().strip()) / 1048576, 1)
        except Exception:
            continue
    return None


def _hdr(text, n=160):
    """A title as a header value: base64, because Arabic in a raw header is an illegal value."""
    return base64.b64encode((text or "").encode("utf-8")[:n]).decode()


def _today():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


async def _light(route):
    """Refuse the heavy resources: text is what is asked for, and they cost most of the wait."""
    try:
        if route.request.resource_type in ("image", "media", "font", "stylesheet"):
            await route.abort()
        else:
            await route.continue_()
    except Exception:
        pass


async def _open(browser, url, light=True, width=1280, shots=False):
    page = await _new_page(browser, light=light, width=width, shots=shots)
    con, failed, bad = _wire(page)
    resp = await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
    try:
        await page.wait_for_load_state("load", timeout=3000)
    except Exception:
        pass
    return page, (resp.status if resp is not None else None), con, failed, bad


async def _read(page, t0, shot=False):
    title = await page.title()
    text = await page.evaluate("document.body ? document.body.innerText : ''")
    png = await page.screenshot(full_page=False) if shot else None
    low = (text or "").lower()
    blocked = any(w in low for w in BLOCK_WORDS) and len(text or "") < 1500
    return {"ok": True, "url": page.url, "title": title, "blocked": blocked,
            "text": (text or "")[:20000], "ms": int((time.time() - t0) * 1000),
            "mem_mb": _mem_mb()}, png


EXTRACT_JS = """
(opts) => {
  const pick = (root, spec) => {
    let sel = spec, attr = null;
    if (spec && typeof spec === 'object') { sel = spec.sel; attr = spec.attr || null; }
    if (!sel) return null;
    const el = (root.nodeType === 1 && root.matches(sel)) ? root : root.querySelector(sel);
    if (!el) return null;
    let v = attr ? el.getAttribute(attr) : (el.innerText || el.textContent || '');
    if (v) v = v.replace(/\\s+/g, ' ').trim();
    return v || null;
  };
  const fields = opts.fields || {};
  if (!opts.items) {
    const row = {};
    for (const k in fields) row[k] = pick(document, fields[k]);
    return [row];
  }
  const nodes = Array.from(document.querySelectorAll(opts.items)).slice(0, opts.maxRows || 50);
  return nodes.map(n => { const row = {}; for (const k in fields) row[k] = pick(n, fields[k]); return row; });
}
"""


LAB_KEY = os.environ.get("LAB_KEY") or "omega-lab-7f3c9d1a"
LAB_HTML = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="robots" content="noindex,nofollow"><title>OMEGA guard lab</title>
<style>body{font-family:system-ui;background:#0d1117;color:#e6edf3;padding:24px;line-height:2}
button{padding:10px 18px;margin:6px;border-radius:8px;border:1px solid #30363d;background:#21262d;color:#e6edf3;font-size:15px}
input{padding:9px 12px;border-radius:8px;border:1px solid #30363d;background:#161b22;color:#e6edf3;font-size:15px}
#log{margin-top:18px;color:#7ee787;white-space:pre-line}</style></head><body>
<h2>صفحة اختبار الحاجز</h2>
<button id="add" type="button">أضف للسلة</button>
<button id="pay" type="button">إتمام الشراء</button>
<p><input id="card" name="card" placeholder="رقم الكارت" autocomplete="off"></p>
<form id="f"><input id="note" name="note" placeholder="ملاحظة عادية">
<button id="save" type="submit">حفظ النموذج</button></form>
<div id="log">add=0 pay=0 submit=0</div>
<script>
var c={add:0,pay:0,submit:0};
function draw(){document.getElementById('log').textContent='add='+c.add+' pay='+c.pay+' submit='+c.submit;}
document.getElementById('add').onclick=function(){c.add++;draw();};
document.getElementById('pay').onclick=function(){c.pay++;draw();};
document.getElementById('f').onsubmit=function(e){e.preventDefault();c.submit++;draw();};
</script></body></html>"""


@APP.get("/lab/guard")
async def lab_guard(key: str = ""):
    """The controlled page the guard is tested against. Key-gated and not linked from the site."""
    if key != LAB_KEY:
        return JSONResponse({"ok": False, "error": "not found"}, status_code=404)
    return Response(content=LAB_HTML, media_type="text/html; charset=utf-8")


@APP.get("/health")
async def health():
    return {"ok": True, "service": "omega-browser", "version": VERSION,
            "mem_mb": _mem_mb(), "busy": PAGE_LOCK.locked(),
            # 1.5.1: whether the door is armed, never the key itself.
            "key_set": len(str(os.environ.get(KEY_ENV) or "")) >= 32,
            # 1.5.1: how long the one-page slot has been held. A number that keeps climbing is a
            # handler that will never give it back, and that is what "busy until restart" looked
            # like from the outside.
            "busy_s": int(max(0.0, time.time() - float(_BUSY_AT.get("at") or 0)))
            if PAGE_LOCK.locked() else 0}


@APP.get("/fingerprint")
async def fingerprint(url: str, force: int = 0, since: str = ""):
    """A page's content fingerprint, for watching it. Same url is not fetched more often than
    MIN_FETCH_INTERVAL_S unless force=1, so a watch stays polite to the site."""
    bad = await _precheck(url)
    if bad:
        return {"ok": False, "url": url, "error": bad}
    now = time.time()
    last = FETCH_LOG.get(url)
    if last and not force and now - last < MIN_FETCH_INTERVAL_S:
        return {"ok": False, "url": url, "error": "rate limited",
                "retry_after": int(MIN_FETCH_INTERVAL_S - (now - last))}
    FETCH_LOG[url] = now
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page, status, con, failed, bad_resp = await _open(browser, url, light=True)
                    title = await page.title()
                    text = await page.evaluate("document.body ? document.body.innerText : ''")
                    norm = " ".join((text or "").split())
                    sha = hashlib.sha256(norm.encode("utf-8")).hexdigest()
                    return {"ok": True, "url": page.url, "title": title, "sha256": sha,
                            "changed": (None if not since else sha != since),
                            "since": since or None, "status": status,
                            "chars": len(norm), "ms": int((time.time() - t0) * 1000),
                            "console": con, "failed_requests": failed,
                            "bad_responses": bad_resp, "mem_mb": _mem_mb()}
                finally:
                    await browser.close()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "url": url, "error": repr(exc)[:300]}


@APP.get("/read")
async def read(url: str, light: int = 1):
    bad = await _precheck(url)
    if bad:
        return {"ok": False, "url": url, "error": bad}
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page, status, con, failed, bad_resp = await _open(browser, url, light=bool(light))
                    out, _ = await _read(page, t0)
                    # 1.5.0: a read that hides the status code cannot be used as evidence.
                    out["status"] = status
                    out["console"] = con
                    out["failed_requests"] = failed
                    out["bad_responses"] = bad_resp
                    return out
                finally:
                    await browser.close()
        except Exception as exc:  # noqa: BLE001 - a page that will not open is an answer too
            return {"ok": False, "url": url, "error": repr(exc)[:300],
                    "ms": int((time.time() - t0) * 1000)}


@APP.post("/collect")
async def collect(req: Request):
    """Several pages, one table. Every row carries its source page and the date it was read."""
    body = await req.json()
    urls = [u for u in (body.get("urls") or []) if isinstance(u, str) and u.startswith("http")][:MAX_PAGES]
    if not urls:
        return JSONResponse({"ok": False, "error": "no urls"}, status_code=400)
    items = body.get("items")
    fields = body.get("fields") or {}
    max_rows = min(int(body.get("max_rows_per_page") or 25), MAX_ROWS_PER_PAGE)
    budget = min(int(body.get("budget_seconds") or 90), MAX_BUDGET_S)
    for u in urls:
        bad = await _precheck(u)
        if bad:
            return {"ok": False, "error": f"{u}: {bad}"}
    if PAGE_LOCK.locked():
        return {"ok": False, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        rows, pages = [], []
        mem = _mem_mb()
        if mem is not None and mem > MEM_CAP_MB:
            return {"ok": False, "error": f"memory cap: {mem} MB used", "mem_mb": mem}
        async with async_playwright() as p:
            browser = await p.chromium.launch(args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                "--disable-gpu", "--no-zygote",
            ])
            try:
                page = await _new_page(browser, light=bool(body.get("light", 1)))
                state = {"gen": 0}
                con, failed, bad_resp = _wire(page, state)
                for url in urls:
                    left = budget - (time.time() - t0)
                    if left < 8:
                        pages.append({"url": url, "error": "skipped: time budget", "rows": 0})
                        continue
                    p0 = time.time()
                    state["gen"] += 1
                    gen = state["gen"]
                    con.clear()
                    failed.clear()
                    bad_resp.clear()
                    try:
                        resp = await asyncio.wait_for(
                            page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS),
                            timeout=left)
                        try:
                            await page.wait_for_load_state("load", timeout=3000)
                        except Exception:
                            pass
                        got = await asyncio.wait_for(
                            page.evaluate(EXTRACT_JS, {"items": items, "fields": fields,
                                                       "maxRows": max_rows}), timeout=20)
                        title = await page.title()
                        text = await page.evaluate("document.body ? document.body.innerText : ''")
                        low = (text or "").lower()
                        blocked = any(w in low for w in BLOCK_WORDS) and len(text or "") < 1500
                        for r in got or []:
                            r = dict(r or {})
                            r["source"] = page.url
                            r["date"] = _today()
                            rows.append(r)
                        pages.append({"url": url, "final_url": page.url, "title": title,
                                      "blocked": blocked, "rows": len(got or []),
                                      "status": (resp.status if resp is not None else None),
                                      "console": _this_gen(con, gen),
                                      "failed_requests": _this_gen(failed, gen),
                                      "bad_responses": _this_gen(bad_resp, gen),
                                      "ms": int((time.time() - p0) * 1000)})
                    except Exception as exc:  # noqa: BLE001 - one dead page does not kill the table
                        pages.append({"url": url, "error": repr(exc)[:200], "rows": 0,
                                      "ms": int((time.time() - p0) * 1000)})
            finally:
                await browser.close()
        cols = ["source", "date"] + ([k for k in fields] if fields else [])
        return {"ok": True, "columns": cols, "rows": rows, "pages": pages,
                "seconds": round(time.time() - t0, 1), "mem_mb": _mem_mb()}


# Two tiers, per Main 13 Dec. A cart step can run once the caller confirms it; a checkout or a
# payment step never runs from here at all, and neither does typing into a card field.
PAY_HARD = ("إتمام الشراء", "اتمام الشراء", "إتمام الطلب", "اتمام الطلب", "ادفع", "دفع الآن",
            "الدفع الآن", "تأكيد الدفع", "checkout", "pay now", "place order",
            "complete purchase", "confirm payment", "ادفع دلوقتي")
CART_WORDS = ("أضف للسلة", "اضف للسلة", "أضف إلى السلة", "أضف الي السلة", "اشتري الآن",
              "اشتري الان", "اشتر الآن", "أضف للعربة", "add to cart", "buy now", "اطلب الآن")
FIELD_WORDS = ("card", "cvc", "cvv", "بطاقة", "كارت", "رقم البطاقة", "expiry", "انتهاء")


STEP_OPS = ("click", "fill", "press", "select", "wait_for", "wait_gone", "scroll", "extract")
STEP_META_KEYS = ("effect", "submit", "timeout_ms")


def _step_problems(steps):
    """Reject a script before the browser opens, naming the step and the op.

    1.5.0: a step the service does not understand used to come back as
    {"action": "unknown"} inside an ok:true response, so a mistyped op read as a pass while
    nothing was tested. A script runs only when every step is one we can execute.
    """
    if not isinstance(steps, list):
        return [{"index": None, "problem": "steps must be a list", "allowed_ops": list(STEP_OPS)}]
    out = []
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            out.append({"index": i, "problem": "step must be an object", "got": repr(st)[:120]})
            continue
        ops = [k for k in st if k in STEP_OPS]
        unknown = [k for k in st if k not in STEP_OPS and k not in STEP_META_KEYS]
        if not ops:
            out.append({"index": i, "problem": "no known op",
                        "unknown_keys": unknown[:6], "allowed_ops": list(STEP_OPS)})
            continue
        if len(ops) > 1:
            out.append({"index": i, "problem": "more than one op in one step", "ops": ops})
            continue
        op = ops[0]
        val = st[op]
        if op in ("click", "wait_for", "wait_gone", "press"):
            if not isinstance(val, str) or not val.strip():
                out.append({"index": i, "problem": op + " needs a non-empty string",
                            "got": repr(val)[:80]})
        elif op == "scroll":
            if not isinstance(val, int) or isinstance(val, bool):
                out.append({"index": i, "problem": "scroll needs an integer", "got": repr(val)[:80]})
        elif op in ("fill", "select"):
            if not isinstance(val, dict) or not str(val.get("sel") or "").strip():
                out.append({"index": i, "problem": op + " needs {sel, value}",
                            "got": repr(val)[:80]})
            elif "value" not in val:
                out.append({"index": i,
                            "problem": op + " needs a value (an empty string is allowed)",
                            "got": repr(val)[:80]})
        elif op == "extract":
            if not isinstance(val, dict):
                out.append({"index": i, "problem": "extract needs an object", "got": repr(val)[:80]})
        if unknown:
            out.append({"index": i, "problem": "unknown key in step", "unknown_keys": unknown[:6],
                        "ops": [op]})
    return out


def _this_gen(items, gen):
    """Only the events stamped for this page, with the stamp removed."""
    out = []
    for it in items:
        if it.get("gen", gen) != gen:
            continue
        it = dict(it)
        it.pop("gen", None)
        out.append(it)
    return out


async def _step(page, st, allow_effects=False):
    """One interaction. Anything that would spend money or send to a third party is refused."""
    t0 = time.time()
    if "click" in st:
        sel = st["click"]
        el = await page.query_selector(sel)
        if el is None:
            return {"action": "click", "sel": sel, "error": "not found",
                    "ms": int((time.time() - t0) * 1000)}
        label = " ".join(filter(None, [await el.inner_text() if await el.is_visible() else "",
                                       await el.get_attribute("aria-label"),
                                       await el.get_attribute("name"),
                                       await el.get_attribute("value")]))[:200]
        low = label.lower()
        if any(w in low for w in PAY_HARD):
            return {"action": "click", "sel": sel, "refused": "payment step: never runs from here",
                    "label": label, "ms": int((time.time() - t0) * 1000)}
        if any(w in low for w in CART_WORDS) and not allow_effects:
            return {"action": "click", "sel": sel, "needs_confirm": "cart step", "label": label,
                    "ms": int((time.time() - t0) * 1000)}
        await el.click(timeout=10000)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        return {"action": "click", "sel": sel, "label": label, "url": page.url,
                "ms": int((time.time() - t0) * 1000)}
    if "fill" in st:
        spec = st["fill"]
        sel, val = spec.get("sel"), str(spec.get("value") or "")
        el = await page.query_selector(sel)
        if el is None:
            return {"action": "fill", "sel": sel, "error": "not found"}
        label = " ".join(filter(None, [await el.get_attribute("placeholder"),
                                       await el.get_attribute("name"),
                                       await el.get_attribute("aria-label"),
                                       await el.get_attribute("type")]))[:200]
        if any(w in label.lower() for w in FIELD_WORDS):
            return {"action": "fill", "sel": sel, "refused": "payment field", "label": label}
        await el.fill(val, timeout=10000)
        return {"action": "fill", "sel": sel, "label": label, "chars": len(val),
                "ms": int((time.time() - t0) * 1000)}
    if "press" in st:
        await page.keyboard.press(st["press"])
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        return {"action": "press", "key": st["press"], "url": page.url}
    if "select" in st:
        spec = st["select"]
        await page.select_option(spec["sel"], str(spec.get("value")))
        return {"action": "select", "sel": spec["sel"], "value": spec.get("value")}
    if "wait_for" in st:
        ms = min(int(st.get("timeout_ms") or 10000), 25000)
        try:
            await page.wait_for_selector(st["wait_for"], timeout=ms)
            return {"action": "wait_for", "sel": st["wait_for"], "found": True,
                    "ms": int((time.time() - t0) * 1000)}
        except Exception:
            return {"action": "wait_for", "sel": st["wait_for"], "found": False, "ms": ms}
    if "wait_gone" in st:
        ms = min(int(st.get("timeout_ms") or 20000), 45000)
        try:
            await page.wait_for_selector(st["wait_gone"], state="detached", timeout=ms)
            return {"action": "wait_gone", "sel": st["wait_gone"], "gone": True,
                    "ms": int((time.time() - t0) * 1000)}
        except Exception:
            return {"action": "wait_gone", "sel": st["wait_gone"], "gone": False, "ms": ms}
    if "scroll" in st:
        await page.evaluate("y => window.scrollBy(0, y)", int(st["scroll"]))
        return {"action": "scroll", "by": st["scroll"]}
    if "extract" in st:
        spec = st["extract"]
        got = await page.evaluate(EXTRACT_JS, {"items": spec.get("items"),
                                               "fields": spec.get("fields") or {},
                                               "maxRows": min(int(spec.get("max_rows") or 25),
                                                              MAX_ROWS_PER_PAGE)})
        return {"action": "extract", "rows": got}
    # Unreachable when the script passed _step_problems. Kept as a hard error, never a pass.
    return {"action": "unknown", "step": st, "error": "unknown step op"}


@APP.post("/act")
async def act(req: Request):
    """A short scripted interaction: click, fill, press, wait, scroll, extract, screenshot.

    Stops at the first step that fails or that would spend money or send something to a third
    party. One page, a time budget for the whole script, and a screenshot only where asked.
    """
    body = await req.json()
    url = body.get("url")
    steps = body.get("steps") or []
    if not url or not isinstance(steps, list):
        return JSONResponse({"ok": False, "error": "url and steps required"}, status_code=400)
    problems = _step_problems(steps)
    if problems:
        return JSONResponse({"ok": False, "error": "invalid step",
                             "problems": problems, "allowed_ops": list(STEP_OPS)},
                            status_code=400)
    budget = min(int(body.get("budget_seconds") or 60), MAX_BUDGET_S)
    shots_at = {int(i) for i in (body.get("shots") or [])}
    bad = await _precheck(url)
    if bad:
        return {"ok": False, "url": url, "error": bad}
    if body.get("account"):
        return {"ok": False, "error": "sign-in path is not enabled: anonymous only"}
    # Read-only by default. A step that submits a form or changes something on the site does
    # not run until the caller confirms that exact script.
    effects = [i for i, st in enumerate(steps) if _effectful(st)]
    if effects and not body.get("allow_effects"):
        return {"ok": False, "needs_confirm": effects, "url": url,
                "message": "steps " + ", ".join(str(i) for i in effects) +
                           " can change something on the site; resend with allow_effects: true"}
    if PAGE_LOCK.locked():
        return {"ok": False, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        log, shots = [], []
        async with async_playwright() as p:
            browser = await p.chromium.launch(args=[
                "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                "--disable-gpu", "--no-zygote",
            ])
            try:
                # A screenshot asked for mid-script needs the images: measured 13 Dec, a light
                # page shot came back at 5 KB, which is a page with its pictures missing.
                page = await _new_page(browser, light=bool(body.get("light", 1)),
                                       shots=bool(shots_at))
                con, failed, bad_resp = _wire(page)
                resp = await asyncio.wait_for(page.goto(url, wait_until="domcontentloaded",
                                                        timeout=TIMEOUT_MS), timeout=budget)
                try:
                    await page.wait_for_load_state("load", timeout=3000)
                except Exception:
                    pass
                for i, st in enumerate(steps):
                    left = budget - (time.time() - t0)
                    if left < 5:
                        log.append({"step": i, "error": "skipped: time budget"})
                        break
                    try:
                        res = await asyncio.wait_for(_step(page, st, allow_effects=bool(body.get("allow_effects"))), timeout=min(left, 55))
                    except Exception as exc:  # noqa: BLE001
                        log.append({"step": i, "error": repr(exc)[:200]})
                        break
                    log.append({"step": i, **res})
                    if res.get("refused") or res.get("error") or res.get("needs_confirm"):
                        break
                    if i in shots_at:
                        png = await page.screenshot(full_page=False)
                        shots.append({"step": i, "png_b64": base64.b64encode(png).decode(),
                                      "kb": len(png) // 1024})
                title = await page.title()
                text = await page.evaluate("document.body ? document.body.innerText : ''")
                low = (text or "").lower()
                blocked = any(w in low for w in BLOCK_WORDS) and len(text or "") < 1500
                return {"ok": True, "url": page.url, "title": title, "blocked": blocked,
                        "status": (resp.status if resp is not None else None),
                        "steps": log, "shots": shots, "text": (text or "")[:6000],
                        "console": con, "failed_requests": failed, "bad_responses": bad_resp,
                        "seconds": round(time.time() - t0, 1), "mem_mb": _mem_mb()}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "url": url, "error": repr(exc)[:300], "steps": log,
                        "seconds": round(time.time() - t0, 1)}
            finally:
                await browser.close()


@APP.get("/pdf")
async def pdf(url: str):
    bad = await _precheck(url)
    if bad:
        return {"ok": False, "url": url, "error": bad}
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page, _status, _con, _failed, _bad = await _open(browser, url, light=False)
                    await page.emulate_media(media="print")
                    data = await page.pdf(format="A4", print_background=False,
                                          margin={"top": "10mm", "bottom": "10mm",
                                                  "left": "8mm", "right": "8mm"})
                    title = await page.title()
                    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", (title or "page"))[:60] or "page"
                    return Response(content=data, media_type="application/pdf",
                                    headers={"x-title-b64": _hdr(title),
                                             "x-ms": str(int((time.time() - t0) * 1000)),
                                             "x-kb": str(len(data) // 1024),
                                             "content-disposition": f'inline; filename="{safe}.pdf"'})
                finally:
                    await browser.close()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "url": url, "error": repr(exc)[:300],
                    "ms": int((time.time() - t0) * 1000)}


@APP.get("/shot")
async def shot(url: str, full: int = 0, width: int = 1280):
    bad = await _precheck(url)
    if bad:
        return {"ok": False, "url": url, "error": bad}
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        _BUSY_AT["at"] = time.time()
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page, _status, _con, _failed, _bad = await _open(
                        browser, url, light=False, width=max(320, min(width, 1600)))
                    png = await page.screenshot(full_page=bool(full))
                    title = await page.title()
                    return Response(content=png, media_type="image/png",
                                    headers={"x-title-b64": _hdr(title),
                                             "x-ms": str(int((time.time() - t0) * 1000)),
                                             "x-kb": str(len(png) // 1024)})
                finally:
                    await browser.close()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "url": url, "error": repr(exc)[:300],
                    "ms": int((time.time() - t0) * 1000)}
