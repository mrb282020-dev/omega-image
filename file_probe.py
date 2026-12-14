"""3.5.318: a key-protected extraction probe, so PDF and image reading can be measured.

Main's conditions, all of them enforced here:
  1. the key lives in an environment variable (OMEGA_FILE_TEST_KEY), never in this file;
  2. no session is minted and no store is read: the probe only extracts the bytes it is sent,
     so it cannot reach any user's data at all;
  3. six calls a minute, and every call logs the time and a short fingerprint of the key,
     never the key itself;
  4. when the variable is absent the route answers 404 and is indistinguishable from a path
     that does not exist, so it is never live by accident and nothing links to it;
  5. it is removed before any commercial launch (recorded in the report).
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.317"', 'VERSION = "3.5.318"', "version")

route = '''@app.post("/selftest/file-extract")
async def selftest_file_extract(request: Request):
    """3.5.318: extract text from a PDF or an image, for measurement only.

    Off unless OMEGA_FILE_TEST_KEY is set in the environment. It reads no session, no store and
    no user record: the only input is the body of the request.
    """
    _k = str(os.environ.get("OMEGA_FILE_TEST_KEY") or "")
    if not _k:
        return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
    try:
        _got = str(request.headers.get("x-omega-file-key") or "")
    except Exception:  # noqa: BLE001
        _got = ""
    if not _got or not secrets.compare_digest(_got, _k):
        return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
    _now = _time.time()
    if _now - float(_FILE_TEST.get("at") or 0) > 60.0:
        _FILE_TEST["at"] = _now
        _FILE_TEST["n"] = 0
    _FILE_TEST["n"] = int(_FILE_TEST.get("n") or 0) + 1
    if _FILE_TEST["n"] > 6:
        return JSONResponse({"ok": False, "error": "busy"}, status_code=429)
    _fp = hashlib.sha256(_k.encode("utf-8")).hexdigest()[:8]
    try:
        raw = await request.body()
    except Exception:  # noqa: BLE001
        raw = b""
    if not raw or len(raw) > 15 * 1024 * 1024:
        logging.getLogger("omega.selftest").info(
            "file test key=%s rejected empty_or_large bytes=%d", _fp, len(raw or b""))
        return JSONResponse({"ok": False, "error": "empty or too large"}, status_code=400)
    name = urllib.parse.unquote(request.headers.get("x-file-name") or "file")[:120]
    mime = (request.headers.get("x-file-type") or "").split(";")[0].strip().lower()[:80]
    if mime == "application/pdf" or name.lower().endswith(".pdf"):
        kind = "pdf"
    elif mime.startswith("image/") or name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        kind = "image"
    else:
        kind = "other"
    text = ""
    try:
        if kind == "pdf":
            text = str(_pdf_text(raw) or "")
        elif kind == "image":
            _tmp = _media_temp(raw, name, mime or "image/png")
            try:
                try:
                    from . import media_probe as _mp  # noqa: PLC0415
                except Exception:  # noqa: BLE001
                    import media_probe as _mp  # noqa: PLC0415
                text = json.dumps(_mp.analyze(_tmp), ensure_ascii=False)
            finally:
                try:
                    os.unlink(_tmp)
                except Exception:  # noqa: BLE001
                    pass
    except Exception as exc:  # noqa: BLE001 - the probe reports, it never crashes the app
        logging.getLogger("omega.selftest").warning(
            "file test key=%s at=%s name=%s failed %r", _fp,
            _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()), name, exc)
        return JSONResponse({"ok": False, "error": "extract_failed"}, status_code=500)
    logging.getLogger("omega.selftest").info(
        "file test key=%s at=%s name=%s bytes=%d kind=%s chars=%d", _fp,
        _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()), name, len(raw), kind, len(text))
    return {"ok": True, "kind": kind, "chars": len(text), "text": text[:2000]}


'''
s = swap('@app.get("/selftest/keys")', route + '@app.get("/selftest/keys")', "route")

s = swap('_last_web_test = {"at": 0.0}', '_last_web_test = {"at": 0.0}\n_FILE_TEST = {"at": 0.0, "n": 0}', "counter")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
