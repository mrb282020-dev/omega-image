"""3.5.358: anonymous voice with a strict per-address ceiling, and unknown paths answer 404.

Two changes, both from Main on 14 Dec.

1. Voice (Main 15:13): drop the shared key entirely. Keep the session path, serve anonymous
   callers again with 20 clips per hour per address and the existing one second gap, on top
   of the per-identity bucket, and keep the four-voice allowlist. No secret anywhere.
2. Version (defect found on 3.5.357): the label the host reports had drifted one version
   behind the image, so /health answered 3.5.356 for the 3.5.357 build. The bump is an
   anchored edit of the VERSION line itself, not a shell grep that a comment can satisfy.
3. Unknown paths (Main 15:22): the login gate bounced a mistyped address to /login before the
   404 page could speak, which made the page decorative. A path no route claims now answers
   the site's own 404; a path that exists keeps the old behaviour.
Applies after the design step.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.358"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '    if not _user and not _is_probe:\n',
    '    # 3.5.358 (Main 15:13): anonymous is served again with a hard per-address ceiling;\n'
    '    # the four-voice allowlist below is what keeps this from being a general speech API.\n'
    '    if False and not _user and not _is_probe:\n',
    "tts-anon-open",
)

s = swap(
    '    user = _user or {}\n'
    '    key = str(user.get("sub") or "probe")\n',
    '    user = _user or {}\n'
    '    # 3.5.358: a signed-in caller keeps their own bucket; a visitor is counted by address,\n'
    '    # so one address cannot farm the voice legs and no secret is needed anywhere.\n'
    '    _is_anon_tts = not str(user.get("sub") or "")\n'
    '    if _is_probe:\n'
    '        key = "probe"\n'
    '    elif _is_anon_tts:\n'
    '        try:\n'
    '            key = "ip:" + str(_web_ip(request))[:80]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            key = "ip:unknown"\n'
    '    else:\n'
    '        key = str(user.get("sub"))[:120]\n',
    "tts-key",
)

s = swap(
    '    if len(bucket) >= TTS_HOURLY_LIMIT and not _is_probe:\n',
    '    _tts_cap = TTS_ANON_HOURLY_LIMIT if _is_anon_tts else TTS_HOURLY_LIMIT\n'
    '    if len(bucket) >= _tts_cap and not _is_probe:\n',
    "tts-cap",
)

s = swap(
    '_TTS_USER_GAP = 1.0        # seconds between two clips for one identity\n',
    '_TTS_USER_GAP = 1.0        # seconds between two clips for one identity\n'
    'TTS_ANON_HOURLY_LIMIT = 20  # 3.5.358 (Main 15:13): anonymous clips per address per hour\n',
    "tts-const",
)

_NF_GATE = (
    '            if not _read_session(request):\n'
    '                # 3.4.364: an /api/ path answers 401 JSON, never a redirect. A redirect sent a\n'
)

s = swap(
    _NF_GATE,
    '            if not _read_session(request):\n'
    '                # 3.5.358 (Main 15:22): a mistyped address is not a private page. Ask the\n'
    '                # router whether any route claims this path; when none does, answer the\n'
    '                # site\'s own 404 instead of bouncing the visitor to login. A path that\n'
    '                # does exist keeps the old behaviour, so nothing private is opened.\n'
    '                _nf_known = True\n'
    '                _nf_path = str(request.url.path or "")\n'
    '                try:\n'
    '                    from starlette.routing import Match as _NFMatch\n'
    '                    _nf_scope = {"type": "http", "path": _nf_path,\n'
    '                                 "method": request.method, "root_path": "",\n'
    '                                 "app": request.app, "headers": []}\n'
    '                    _nf_known = any(\n'
    '                        getattr(_rt, "matches", None) is not None\n'
    '                        and _rt.matches(_nf_scope)[0] is not _NFMatch.NONE\n'
    '                        for _rt in request.app.router.routes)\n'
    '                except Exception:  # noqa: BLE001 - a doubt here must not open a door\n'
    '                    _nf_known = True\n'
    '                if not _nf_known and not _nf_path.startswith("/api"):\n'
    '                    if "text/html" in (request.headers.get("accept") or ""):\n'
    '                        return HTMLResponse(_NF_HTML, status_code=404)\n'
    '                    return PlainTextResponse("404", status_code=404)\n'
    + _NF_GATE,
    "nf-gate",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.358 (anonymous voice per address, unknown paths 404)")
