"""OMEGA browser worker: form-login page reads, for background jobs. Runs on the existing free Hugging Face Space (omega-brain),
or anywhere with Chromium. The login arrives inside ONE signed request, lives in memory for that run, and is never stored or logged.
Run as part of a FastAPI app:   from omega_browser_worker import register; register(app)    (needs BROWSER_WORKER_KEY secret)
Browser steps run in a child process with a hard timeout, so a hung page cannot take the Space down.
Env: BROWSER_WORKER_KEY (shared HMAC key), CHROME_PATH (optional; else Playwright's Chromium), WORKER_DAILY_CAP (default 80)."""
import hashlib, hmac, ipaddress, json, os, re, socket, subprocess, sys, threading, time, urllib.parse

import logging

log = logging.getLogger("omega.browser.worker")

LIMITS = {"max_skew_s": 60, "run_timeout_s": 60, "max_text": 60000, "max_body": 4000, "daily_cap": int(os.environ.get("WORKER_DAILY_CAP", "80")), "max_steps": 5}
SEL_RE = r"[A-Za-z0-9_#.\[\]=\"'\- :>*]{1,100}"
_nonces, _lock, _sem = {}, threading.Lock(), threading.Semaphore(1)   # one browser at a time: the Space is shared with the brain
_day = {"d": "", "n": 0}

def sign(key, ts, nonce, body: bytes) -> str:
    return hmac.new(key.encode(), f"{ts}.{nonce}.".encode() + body, hashlib.sha256).hexdigest()

def verify(key, ts, nonce, sig, body: bytes):
    if len(key) < 32: return "worker_not_configured"
    try: ts = int(ts)
    except Exception: return "bad_request"
    if abs(time.time() - ts) > LIMITS["max_skew_s"]: return "stale"
    if not hmac.compare_digest(str(sig), sign(key, ts, nonce, body)): return "bad_signature"
    with _lock:
        for n in [n for n, t in _nonces.items() if t < time.time() - 300]: _nonces.pop(n)
        if nonce in _nonces: return "replay"
        _nonces[nonce] = time.time()
    return None

TEST_LOOPBACK = os.environ.get("OMEGA_TEST_LOOPBACK") == "1"   # tests only. Never set on the Space.
def _public_host(host):
    if TEST_LOOPBACK and host in ("127.0.0.1", "localhost"): return True
    try:
        for i in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(i[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast: return False
        return True
    except Exception: return False

def _check_spec(spec):
    u = urllib.parse.urlparse(str(spec.get("url", "")))
    if TEST_LOOPBACK: pass
    elif u.scheme != "https" or not u.hostname or u.port not in (None, 443): return "bad_url"
    if spec.get("host") != u.hostname: return "host_mismatch"
    lu = urllib.parse.urlparse(str(spec.get("login_url") or spec["url"]))
    if (lu.scheme != "https" and not TEST_LOOPBACK) or lu.hostname != u.hostname: return "bad_login_url"
    mode = str(spec.get("mode") or "login")
    if mode not in ("login", "open"): return "bad_mode"
    if mode == "open":
        steps = spec.get("steps") or []
        if not isinstance(steps, list) or len(steps) > LIMITS["max_steps"]: return "bad_steps"
        for st in steps:
            if not isinstance(st, dict): return "bad_steps"
            op = st.get("op")
            if op == "click":
                if st.get("selector"):
                    if not re.fullmatch(SEL_RE, str(st["selector"])): return "bad_selector"
                elif not (isinstance(st.get("text"), str) and 1 <= len(st["text"]) <= 120):
                    return "bad_steps"
            elif op == "fill":
                if st.get("selector"):
                    if not re.fullmatch(SEL_RE, str(st["selector"])): return "bad_selector"
                elif not (isinstance(st.get("label"), str) and 1 <= len(st["label"]) <= 80):
                    return "bad_steps"
                if not isinstance(st.get("value"), str) or len(st["value"]) > 500: return "bad_steps"
            elif op == "press":
                if str(st.get("key")) not in ("Enter", "Tab", "Escape"): return "bad_steps"
            elif op == "wait":
                try: ms = int(st.get("ms") or 0)
                except Exception: return "bad_steps"
                if not (0 <= ms <= 3000): return "bad_steps"
            else: return "bad_steps"
    else:
        for k in ("username", "password"):
            if not isinstance(spec.get(k), str) or not (1 <= len(spec[k]) <= 200): return "bad_login"
    for k in ("user_selector", "submit_selector"):
        if spec.get(k) and not re.fullmatch(SEL_RE, spec[k]): return "bad_selector"
    if not _public_host(u.hostname): return "private_address"
    return None

def run(key, ts, nonce, sig, body: bytes):
    """Entry point for the HTTP route. Returns (http_status, json_dict). Never echoes the login."""
    err = verify(key, ts, nonce, sig, body)
    if err: return 401, {"ok": False, "error": err}
    if len(body) > LIMITS["max_body"]: return 413, {"ok": False, "error": "too_big"}
    try: spec = json.loads(body)
    except Exception: return 400, {"ok": False, "error": "bad_request"}
    err = _check_spec(spec)
    if err: return 400, {"ok": False, "error": err}
    day = time.strftime("%Y-%m-%d", time.gmtime())
    with _lock:
        if _day["d"] != day: _day.update(d=day, n=0)
        if _day["n"] >= LIMITS["daily_cap"]: return 429, {"ok": False, "error": "daily_cap"}
        _day["n"] += 1
    if not _sem.acquire(timeout=5): return 503, {"ok": False, "error": "busy"}
    try:
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--child"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, "OMEGA_CHILD": "1"})
        try: out, _ = p.communicate(json.dumps(spec).encode(), timeout=LIMITS["run_timeout_s"])
        except subprocess.TimeoutExpired:
            p.kill(); p.communicate(); return 504, {"ok": False, "error": "timeout"}
        try: res = json.loads(out.decode().strip().splitlines()[-1])
        except Exception: return 502, {"ok": False, "error": "worker_crashed"}
        pw = str(spec.get("password") or "")
        if isinstance(res.get("text"), str):
            res["text"] = (res["text"].replace(pw, "[redacted]") if pw else res["text"])[:LIMITS["max_text"]]
        return 200, res
    finally:
        _sem.release()
        spec = None

def register(app):
    from fastapi import Request
    from fastapi.responses import JSONResponse
    @app.post("/browser-run")
    async def browser_run(req: Request):
        body = await req.body()
        import asyncio
        st, res = await asyncio.get_running_loop().run_in_executor(None, run, os.environ.get("BROWSER_WORKER_KEY", ""), req.headers.get("x-omega-ts"), req.headers.get("x-omega-nonce", ""), req.headers.get("x-omega-sig", ""), body)
        return JSONResponse(res, status_code=st, headers={"Cache-Control": "no-store"})
    @app.get("/browser-health")
    async def browser_health(): return {"ok": True, "worker": "browser", "configured": len(os.environ.get("BROWSER_WORKER_KEY", "")) >= 32}

# ------------------------------- child process -------------------------------
def _child():
    spec = json.loads(sys.stdin.read()); pw = str(spec.get("password") or ""); host = spec["host"]
    mode = str(spec.get("mode") or "login")
    def out(d): sys.stdout.write(json.dumps(d) + "\n"); sys.stdout.flush()
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            kw = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]}
            if os.environ.get("CHROME_PATH"): kw["executable_path"] = os.environ["CHROME_PATH"]
            b = p.chromium.launch(**kw); ctx = b.new_context(accept_downloads=False, service_workers="block"); page = ctx.new_page(); page.set_default_timeout(15000)
            violation = {"v": None}
            def gate(route):
                req = route.request; h = urllib.parse.urlparse(req.url).hostname or ""
                if req.url.startswith(("data:", "blob:", "about:")): return route.continue_()
                if not _public_host(h): violation["v"] = "private_address"; return route.abort()
                if pw and (pw in (req.post_data or "") or pw in req.url or pw in " ".join(req.headers.values())):
                    if h != host: violation["v"] = "credential_leak_blocked"; return route.abort()
                route.continue_()
            ctx.route("**/*", gate)
            def page_text():
                t = re.sub(r"[ \t]+", " ", page.inner_text("body")); t = re.sub(r"\n{3,}", "\n\n", t).strip()
                return t[:LIMITS["max_text"]]
            if mode == "open":
                page.goto(spec["url"], wait_until="domcontentloaded")
                if not _public_host(urllib.parse.urlparse(page.url).hostname or ""):
                    return out({"ok": False, "error": "private_address"})
                if page.locator("iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[src*='turnstile']").count(): return out({"ok": False, "error": "captcha"})
                done = []
                def _vis(el):
                    try: return el.is_visible()
                    except Exception: return False
                def _pick(loc):
                    n = loc.count()
                    if n == 0: return None, "element_not_found", 0
                    if n == 1: return loc.first, None, 1
                    vis = [i for i in range(n) if _vis(loc.nth(i))]
                    if len(vis) == 1: return loc.nth(vis[0]), None, 1
                    return None, "ambiguous", n
                for st in spec.get("steps") or []:
                    op = st.get("op")
                    if op == "click":
                        if st.get("selector"): loc = page.locator(str(st["selector"])); how = "selector"
                        else: loc = page.get_by_text(str(st["text"]), exact=True); how = "text"
                        el, err, n = _pick(loc)
                        if err: return out({"ok": False, "error": (err + "_" + how) if err != "element_not_found" else err, "count": n, "how": how, "step": st})
                        try: el.click(timeout=8000)
                        except Exception: return out({"ok": False, "error": "click_failed", "how": how, "step": st})
                        done.append("click:" + (str(st.get("text") or st.get("selector")))[:60])
                    elif op == "fill":
                        if st.get("selector"): loc = page.locator(str(st["selector"])); how = "selector"
                        else: loc = page.get_by_label(str(st["label"]), exact=False); how = "label"
                        el, err, n = _pick(loc)
                        if err: return out({"ok": False, "error": (err + "_" + how) if err != "element_not_found" else err, "count": n, "how": how, "step": st})
                        try: el.fill(str(st.get("value") or ""), timeout=8000)
                        except Exception: return out({"ok": False, "error": "fill_failed", "how": how, "step": st})
                        done.append("fill:" + (str(st.get("label") or st.get("selector")))[:60])
                    elif op == "press":
                        page.keyboard.press(str(st.get("key"))); done.append("press:" + str(st.get("key")))
                    elif op == "wait":
                        page.wait_for_timeout(int(st.get("ms") or 0))
                    try: page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception as _e:  # noqa: BLE001 - a wait that does not settle is not a failure
                        log.info("networkidle wait did not settle: %s", type(_e).__name__)
                if violation["v"]: return out({"ok": False, "error": violation["v"]})
                if not _public_host(urllib.parse.urlparse(page.url).hostname or ""):
                    return out({"ok": False, "error": "private_address"})
                try: title = page.title()[:200]
                except Exception: title = ""
                return out({"ok": True, "text": page_text(), "url": page.url, "title": title, "did": done})
            page.goto(spec.get("login_url") or spec["url"], wait_until="domcontentloaded")
            if urllib.parse.urlparse(page.url).hostname != host: return out({"ok": False, "error": "host_changed"})
            if page.locator("iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[src*='turnstile']").count(): return out({"ok": False, "error": "captcha"})
            pwf = page.locator("input[type=password]:visible").first
            if not page.locator("input[type=password]:visible").count(): return out({"ok": False, "error": "no_login_form"})
            if spec.get("user_selector"): uf = page.locator(spec["user_selector"]).first
            else:
                uf = pwf.locator("xpath=preceding::input[not(@type) or @type='text' or @type='email' or @type='tel'][not(@type='hidden')][1]")
            uf.fill(spec["username"]); pwf.fill(pw)
            if spec.get("submit_selector"): page.locator(spec["submit_selector"]).first.click()
            else:
                sub = pwf.locator("xpath=ancestor::form[1]//*[self::button[not(@type) or @type='submit'] or self::input[@type='submit']]")
                if sub.count(): sub.first.click()
                else: pwf.press("Enter")
            try: page.wait_for_load_state("networkidle", timeout=15000)
            except Exception as _e:  # noqa: BLE001 - a wait that does not settle is not a failure
                log.info("networkidle wait did not settle: %s", type(_e).__name__)
            if violation["v"]: return out({"ok": False, "error": violation["v"]})
            if urllib.parse.urlparse(page.url).hostname != host: return out({"ok": False, "error": "host_changed"})
            if page.locator("input[autocomplete=one-time-code], input[name*=otp i], input[name*=token i][type=text]").count(): return out({"ok": False, "error": "needs_2fa"})
            if page.locator("input[type=password]:visible").count(): return out({"ok": False, "error": "login_failed"})
            if spec["url"] != (spec.get("login_url") or spec["url"]) and page.url.split("#")[0] != spec["url"].split("#")[0]:
                page.goto(spec["url"], wait_until="domcontentloaded")
                try: page.wait_for_load_state("networkidle", timeout=10000)
                except Exception as _e:  # noqa: BLE001 - a wait that does not settle is not a failure
                    log.info("networkidle wait did not settle: %s", type(_e).__name__)
                if urllib.parse.urlparse(page.url).hostname != host or page.locator("input[type=password]:visible").count(): return out({"ok": False, "error": "login_failed"})
            text = re.sub(r"[ \t]+", " ", page.inner_text("body")); text = re.sub(r"\n{3,}", "\n\n", text).strip()
            out({"ok": True, "text": text[:LIMITS["max_text"]]})
            b.close()
    except Exception as e:
        out({"ok": False, "error": "browser_error", "kind": type(e).__name__})
if __name__ == "__main__" and "--child" in sys.argv: _child()
