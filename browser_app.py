"""OMEGA browser service: read pages the way a browser does, and collect from several at once.

One page at a time, on purpose. The free instance has 512 MB, and a second Chromium would take
the service down instead of the second request. Every call returns the text a person would see,
the title, and how long it took; a page that fails says so instead of returning an empty body.

What it will not do, on purpose: pay, buy, send anything to a third party, or get around a
CAPTCHA or a WAF. There is no code here that submits a form or clicks a payment button. A page
that blocks us is reported as blocked, not worked around.
"""
import asyncio
import base64
import datetime as dt
import os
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
MAX_BUDGET_S = 120
MEM_CAP_MB = int(os.environ.get("MEM_CAP_MB") or 420)
MAX_PAGES = 12
MAX_ROWS_PER_PAGE = 50

BLOCK_WORDS = ("request rejected", "access denied", "attention required",
               "just a moment", "cf-error", "captcha")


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


async def _open(browser, url, light=True, width=1280):
    page = await browser.new_page(user_agent=UA, locale="ar-EG",
                                  viewport={"width": width, "height": 900})
    if light:
        await page.route("**/*", _light)
    await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
    try:
        await page.wait_for_load_state("load", timeout=3000)
    except Exception:
        pass
    return page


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


@APP.get("/health")
async def health():
    return {"ok": True, "service": "omega-browser", "version": "1.1.1",
            "mem_mb": _mem_mb(), "busy": PAGE_LOCK.locked()}


@APP.get("/read")
async def read(url: str, light: int = 1):
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page = await _open(browser, url, light=bool(light))
                    out, _ = await _read(page, t0)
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
    if PAGE_LOCK.locked():
        return {"ok": False, "error": "busy: another page is open"}
    async with PAGE_LOCK:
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
                page = await browser.new_page(user_agent=UA, locale="ar-EG",
                                              viewport={"width": 1280, "height": 900})
                if body.get("light", 1):
                    await page.route("**/*", _light)
                for url in urls:
                    left = budget - (time.time() - t0)
                    if left < 8:
                        pages.append({"url": url, "error": "skipped: time budget", "rows": 0})
                        continue
                    p0 = time.time()
                    try:
                        await asyncio.wait_for(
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
                                      "ms": int((time.time() - p0) * 1000)})
                    except Exception as exc:  # noqa: BLE001 - one dead page does not kill the table
                        pages.append({"url": url, "error": repr(exc)[:200], "rows": 0,
                                      "ms": int((time.time() - p0) * 1000)})
            finally:
                await browser.close()
        cols = ["source", "date"] + ([k for k in fields] if fields else [])
        return {"ok": True, "columns": cols, "rows": rows, "pages": pages,
                "seconds": round(time.time() - t0, 1), "mem_mb": _mem_mb()}


@APP.get("/pdf")
async def pdf(url: str):
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page = await _open(browser, url, light=False)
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
    if PAGE_LOCK.locked():
        return {"ok": False, "url": url, "error": "busy: another page is open"}
    async with PAGE_LOCK:
        t0 = time.time()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
                    "--disable-gpu", "--no-zygote",
                ])
                try:
                    page = await _open(browser, url, light=False, width=max(320, min(width, 1600)))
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
