"""3.5.402: close the anonymous spend doors on /api/webchat and /api/tts.

Two live holes, both measured on 3.5.388 on 14 Dec 22:25-22:30.

1. The origin gate only refuses an Origin it does not recognise. A request with NO Origin
   header is passed through untouched ("curl, the internal API, server-to-server"). Measured
   from a plain client with no cookie and no account: POST /api/webchat with no Origin
   answered with a model reply in 10.05s, and POST /api/tts returned 11,232 bytes of MP3.
   So the two most expensive routes on the service were open to anyone on the internet.

2. The per-address ceiling on the voice route was keyed on the FIRST x-forwarded-for entry,
   which is whatever the caller wrote. Measured: three calls claiming 1.1.1.1 got 200, 429,
   429; a call claiming 2.2.2.2 got 200; a call claiming 3.3.3.3 got 200. The ceiling is real
   but the key was free, so rotating one header reset it. _web_ip() is that key.

What this patch does, and nothing else:

  * A middleware that runs before any handler and refuses /api/webchat, /api/webchat/stream
    and /api/tts unless the request carries an Origin that is this site's own. No Origin, a
    null Origin, or a foreign Origin all get 403 before a body is read or a key is spent.
  * _web_ip() now returns a value the caller cannot write: cf-connecting-ip when Cloudflare
    set it, otherwise the socket peer, and never a forwarded header. Every existing use of
    _web_ip() gets the honest answer, including the anonymous voice bucket.

What it deliberately does NOT do, stated here so nobody reads it as more than it is:

  * A header is not authentication. A script that sends "Origin: https://omega-ai-z5fx.onrender.com"
    still gets through this gate, because it can write that header. What stops a script is the
    per-address ceiling, and that ceiling is 40 model turns and 20 voice clips an hour per
    address. That is a budget, not a lock. The real fix is per-account quota, which arrives
    with 3.5.401 (Bearer tokens). Until then this is a mitigation.
  * The 3D app's chat and voice stop working through its Worker. That is intentional: the
    Worker proxied /api/* with no Origin at all, which is how the hole was reachable from any
    page. The app gets its voice back when it carries a token the site can verify, not before.
    Do not reopen the Worker's webchat/tts path as a "regression fix".
  * Residual risk worth watching in the first hour: if any in-app browser (WhatsApp, Facebook)
    sends no Origin on a same-origin POST, its chat now gets 403. The log line
    "spend door refused: origin_required" counts it, so it can be measured rather than argued.

Run: OMEGA_API=/app/omega/api.py python3 app_door_402.py
"""
import ast
import os
import sys

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

CHECKS = []


def sub(old, new, label, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %r matched %d times, expected %d - refusing to build"
                         % (label, n, count))
    s = s.replace(old, new, count)
    CHECKS.append(label)


# --- 1. the key a limit can actually rest on --------------------------------
sub(
    'def _web_ip(request: Request) -> str:\n'
    '    fwd = request.headers.get("x-forwarded-for") or ""\n'
    '    first = fwd.split(",")[0].strip()\n'
    '    if first:\n'
    '        return first\n'
    '    return request.client.host if request.client else "unknown"\n',
    'def _web_ip(request: Request) -> str:\n'
    '    """3.5.402: the caller\'s address, from a value the caller cannot write.\n'
    '\n'
    '    This used to return the FIRST x-forwarded-for entry, which is whatever the caller\n'
    '    put in the header. Measured on 3.5.388: rotating that header reset the voice\n'
    '    ceilings, so the per-address limit on /api/tts was decorative. cf-connecting-ip is\n'
    '    set by Cloudflare, which refuses a client-supplied one at the edge, and behind that\n'
    '    the socket peer is the only other honest answer. A forwarded header is written by\n'
    '    whoever sent it; it is never the key.\n'
    '    """\n'
    '    return _door_client_ip(request)\n',
    "_web_ip trustworthy",
)

# --- 2. the door itself -----------------------------------------------------
BLOCK = r'''
# =============================================================================
# 3.5.402 (14 Dec 22:32): the anonymous spend doors, closed.
#
# /api/webchat and /api/tts spend a model turn and a paid voice clip per call. Both were
# reachable with no account at all: the origin gate passes a request that carries no Origin
# ("curl, the internal API, server-to-server"), and measured from a plain client that meant a
# model reply in 10 seconds and 11KB of MP3, unauthenticated. The app's Worker made it worse by
# proxying /api/* with no Origin at all, which is what made the hole reachable from any page.
#
# This gate runs before every handler (added last, so it is the outermost middleware) and
# refuses those paths unless the Origin is this site's own. It costs one header read on three
# paths and nothing anywhere else.
#
# It is a mitigation, not a lock: a script can send the site's own Origin, because a header is
# not authentication. The per-address ceiling underneath (40 turns and 20 clips an hour) is
# what makes the spend bounded, and per-account quota arrives with 3.5.401.
# =============================================================================

_DOOR_PATHS = ("/api/webchat", "/api/webchat/stream", "/api/tts")


def _door_client_ip(request) -> str:
    """The caller's address as the edge saw it, or the socket peer, and never a header the
    caller wrote. cf-connecting-ip is Cloudflare's own: a request that tries to set it gets a
    403 at the edge, so a value that arrives is the real one. With no Cloudflare header the
    socket peer is the only honest answer, and it is shared when a proxy sits in front - a
    shared bucket is a nuisance, a caller-written key is not a limit at all.
    """
    try:
        cf = str(request.headers.get("cf-connecting-ip") or "").strip()
        if cf:
            return cf[:64]
    except Exception:  # noqa: BLE001 - a broken header read is not a caller identity
        pass
    try:
        peer = str(getattr(getattr(request, "client", None), "host", "") or "").strip()
        return peer[:64] or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _door_origin_ok(request):
    """(ok, reason). Present and this site's own, or nothing."""
    try:
        origin = str(request.headers.get("origin") or "").strip()
    except Exception:  # noqa: BLE001
        return False, "origin_required"
    if not origin:
        return False, "origin_required"
    if origin.lower() == "null":
        return False, "bad_origin"
    try:
        if not _om_host_ok(origin):
            return False, "bad_origin"
    except Exception:  # noqa: BLE001 - a doubt here keeps the refusal
        return False, "bad_origin"
    return True, ""


@app.middleware("http")
async def _spend_door_gate(request, call_next):
    try:
        _pth = str(request.url.path or "")
    except Exception:  # noqa: BLE001
        _pth = ""
    if _pth not in _DOOR_PATHS:
        return await call_next(request)
    _ok, _why = _door_origin_ok(request)
    if not _ok:
        try:
            logging.getLogger("omega.rl").info("spend door refused: %s on %s", _why, _pth)
            _guard_err("door:" + _why)
        except Exception:  # noqa: BLE001 - a log line never fails a refusal
            pass
        return JSONResponse({"ok": False, "error": _why,
                             "note": "الطلب ده لازم ييجي من الموقع نفسه."},
                            status_code=403,
                            headers={"cache-control": "no-store", "vary": "Origin"})
    _resp = await call_next(request)
    try:
        _have = str(_resp.headers.get("vary") or "")
        if "origin" not in _have.lower():
            _resp.headers["vary"] = (_have + ", Origin") if _have else "Origin"
    except Exception:  # noqa: BLE001
        pass
    return _resp
'''

s = s.rstrip("\n") + "\n\n" + BLOCK.strip("\n") + "\n"
CHECKS.append("spend door gate")

# --- 3. version, and refuse to write something that does not parse ----------
ver = (os.environ.get("OMEGA_PATCH_VERSION") or "").strip()
before = ""
for line in s.splitlines():
    if line.startswith('VERSION = "'):
        before = line.split('"')[1]
        break
if ver:
    old = 'VERSION = "%s"' % before
    if s.count(old) != 1:
        raise SystemExit("version anchor %r matched %d times - refusing to build"
                         % (old, s.count(old)))
    s = s.replace(old, 'VERSION = "%s"' % ver, 1)
    CHECKS.append("version %s -> %s" % (before, ver))

ast.parse(s)

for frag in ('_DOOR_PATHS = ("/api/webchat"', "def _door_client_ip(",
             "def _door_origin_ok(", "async def _spend_door_gate(",
             "return _door_client_ip(request)"):
    if frag not in s:
        raise SystemExit("post-check missing %r - refusing to build" % frag)

open(p, "w", encoding="utf-8").write(s)
print("3.5.402 applied on %s: %s" % (before or "?", ", ".join(CHECKS)))
print("api.py now %d lines, %d bytes" % (s.count("\n") + 1, len(s.encode("utf-8"))))
