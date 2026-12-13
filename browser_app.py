"""OMEGA browser service: read a page the way a browser does.

One page at a time, on purpose. The free instance has 512 MB, and a second Chromium would take
the service down instead of the second request. Every call returns the text a person would see,
the title, and how long it took; a page that fails says so instead of returning an empty body.
"""
import os
import time

from fastapi import FastAPI, Response
from playwright.async_api import async_playwright

APP = FastAPI()
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
TIMEOUT_MS = int(os.environ.get("PAGE_TIMEOUT_MS") or 15000)


@APP.get("/health")
async def health():
    return {"ok": True, "service": "omega-browser", "version": "1.0.0"}


async def _read(url: str, shot: bool = False):
    t0 = time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--single-process",
            "--disable-gpu", "--no-zygote",
        ])
        try:
            page = await browser.new_page(user_agent=UA, locale="ar-EG",
                                          viewport={"width": 1280, "height": 900})

            # Measured 13 Dec: filgoal took 25s and most of it was waiting for images and
            # fonts on a page whose text was already there. Text is what is asked for, so the
            # heavy resources are refused and the network-idle wait is gone.
            async def _light(route):
                try:
                    if route.request.resource_type in ("image", "media", "font", "stylesheet"):
                        await route.abort()
                    else:
                        await route.continue_()
                except Exception:
                    pass

            await page.route("**/*", _light)
            await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
            try:
                await page.wait_for_load_state("load", timeout=3000)
            except Exception:
                pass
            title = await page.title()
            text = await page.evaluate("document.body ? document.body.innerText : ''")
            png = await page.screenshot(full_page=False) if shot else None
            return {"ok": True, "url": page.url, "title": title,
                    "text": (text or "")[:20000], "ms": int((time.time() - t0) * 1000)}, png
        finally:
            await browser.close()


@APP.get("/read")
async def read(url: str):
    try:
        out, _ = await _read(url)
        return out
    except Exception as exc:  # noqa: BLE001 - a page that will not open is an answer too
        return {"ok": False, "url": url, "error": repr(exc)[:300]}


@APP.get("/shot")
async def shot(url: str):
    try:
        out, png = await _read(url, shot=True)
        if png is None:
            return {"ok": False, "error": "no screenshot"}
        return Response(content=png, media_type="image/png",
                        headers={"x-page-title": (out.get("title") or "")[:120],
                                 "x-ms": str(out.get("ms") or "")})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "url": url, "error": repr(exc)[:300]}
