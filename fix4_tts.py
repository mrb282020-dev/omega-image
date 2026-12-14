"""3.5.333: /api/tts is a signed-in feature with a real per-user limit.

Measured on 3.5.324 (audit, 14 Dec): /api/tts answered anyone without sign-in, and it refused
only after three rapid anonymous requests (one bucket of ten an hour, two seconds apart, keyed
on the connection address).

What this patch does:
  - a request without a session is refused with 401 and an Arabic line that says to sign in
    (the probe the video pipeline and our own checks use stays exempt, as it was);
  - a signed-in caller keeps the hourly bucket (TTS_HOURLY_LIMIT) and gets a one-second gap
    between clips, per identity, so a script cannot farm the voice legs;
  - a malformed body and an empty text answer 400 instead of 200.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %s matched %d times, expected %d" % (tag, n, count))
    return s.replace(old, new)


# 1) the door -------------------------------------------------------------------------------
s = swap(
    '@app.post("/api/tts")\nasync def api_tts(request: Request):',
    '_TTS_USER_GAP = 1.0        # seconds between two clips for one identity\n'
    '_TTS_LAST = {}\n'
    '\n'
    '\n'
    '@app.post("/api/tts")\nasync def api_tts(request: Request):',
    "tts-consts")

s = swap(
    '    _ip = "anon"\n'
    '    if not _user and not _is_probe:\n'
    '        try:\n'
    '            # 3.4.657 (Main 13:50): the connection address is the caller; the header is only a\n'
    '            # hint. 3.4.654 keyed on the appended x-forwarded-for entry to stop a caller rotating\n'
    '            # it, and twelve anonymous clips then went out in a row where ten should have stopped\n'
    '            # them - one caller\'s hits were landing in more than one bucket. A caller who rotates\n'
    '            # a header is a smaller problem than one caller who is not capped at all.\n'
    '            _conn = str(getattr(request.client, "host", "") or "").strip()\n'
    '            _fwd = str(request.headers.get("x-forwarded-for") or "").split(",")[-1].strip()\n'
    '            _ip = _conn or _fwd or "anon"\n'
    '        except Exception:  # noqa: BLE001 - no address is still one anonymous caller\n'
    '            _ip = "anon"\n'
    '        _now0 = _time.time()\n'
    '        if len(_TTS_IP) > 2000:\n'
    '            _TTS_IP.clear()\n'
    '        _hits = [t for t in _TTS_IP.get(_ip, []) if _now0 - t < 3600.0]\n'
    '        # 3.4.657: one line per anonymous call, so a refusal (or a missing one) can be traced to\n'
    '        # a key and a bucket instead of guessed at. The address is not personal data we print\n'
    '        # anywhere else, so only its shape is logged: full value only for the last two octets.\n'
    '        try:\n'
    '            logging.getLogger("omega.tts").info(\n'
    '                "tts anon key=%s bucket=%d gap=%.2f", _ip, len(_hits),\n'
    '                (_now0 - _hits[-1]) if _hits else -1.0)\n'
    '        except Exception:  # noqa: BLE001 - a log line never fails a clip\n'
    '            pass\n'
    '        if (_hits and (_now0 - _hits[-1]) < _TTS_IP_GAP) or len(_hits) >= _TTS_IP_HOURLY:\n'
    '            return JSONResponse({"error": "الصوت طلب كتير في وقت قصير. جرّب بعد شوية."},\n'
    '                                status_code=429, headers={"Retry-After": "60"})\n'
    '        _hits.append(_now0)\n'
    '        _TTS_IP[_ip] = _hits\n',
    '    # 3.5.333 (audit, 14 Dec): this route spoke for anyone without sign-in and refused only\n'
    '    # after three rapid anonymous requests. It spends a paid voice leg, so it is a signed-in\n'
    '    # feature now. The probe - the video pipeline and our own checks - stays exempt.\n'
    '    if not _user and not _is_probe:\n'
    '        try:\n'
    '            logging.getLogger("omega.tts").info(\n'
    '                "tts refused: no session %s", _evt("tts_anon", "TT001"))\n'
    '        except Exception:  # noqa: BLE001 - a log line never fails a refusal\n'
    '            pass\n'
    '        return JSONResponse(\n'
    '            {"error": "الصوت محتاج تسجيل دخول. سجّل بجوجل وبعدين شغّل الصوت.",\n'
    '             "login_required": True, "login": "/login"},\n'
    '            status_code=401, headers={"WWW-Authenticate": "session"})\n'
    '    _ip = "anon"\n',
    "tts-auth")

# 2) the per-identity bucket and gap ----------------------------------------------------------
s = swap(
    '    user = _user or {}\n'
    '    key = str(user.get("sub") or ("anon:" + str(_ip)))\n'
    '    now = _time.time()\n'
    '    bucket = _tts_buckets.setdefault(key, [])\n',
    '    user = _user or {}\n'
    '    key = str(user.get("sub") or "probe")\n'
    '    now = _time.time()\n'
    '    # 3.5.333: a script inside one account still cannot machine-gun the voice legs.\n'
    '    if not _is_probe:\n'
    '        _last = float(_TTS_LAST.get(key) or 0.0)\n'
    '        if now - _last < _TTS_USER_GAP:\n'
    '            return JSONResponse({"error": "استنى ثانية بين كل مقطع والتاني."},\n'
    '                                status_code=429, headers={"Retry-After": "2"})\n'
    '        _TTS_LAST[key] = now\n'
    '        if len(_TTS_LAST) > 5000:\n'
    '            _TTS_LAST.clear()\n'
    '    bucket = _tts_buckets.setdefault(key, [])\n',
    "tts-user-limit")

# 3) real status codes -------------------------------------------------------------------------
s = swap(
    '    except Exception:\n'
    '        _guard_err("api_tts:4877")\n'
    '        return {"error": "طلب غير صالح."}\n',
    '    except Exception:\n'
    '        _guard_err("api_tts:4877")\n'
    '        return JSONResponse({"error": "الطلب مش مظبوط. ابعت النص في خانة text."},\n'
    '                            status_code=400)\n',
    "tts-400")

s = swap(
    '    if not text:\n'
    '        return {"error": "مفيش نص."}\n',
    '    if not text:\n'
    '        return JSONResponse({"error": "مفيش نص."}, status_code=400)\n',
    "tts-empty")

# 4) version -------------------------------------------------------------------------------------
s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.333"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.333 (tts auth)")
