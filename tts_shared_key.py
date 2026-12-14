"""3.5.334: the avatar app's own worker may speak, with a shared key.

3.5.333 put /api/tts behind a session, which silenced the 3D app: its worker calls the API
with no session and now gets 401. Main's decision (14 Dec 11:13) is a shared key, not an open
door. A request is accepted when it carries a session cookie, or when it carries
`x-omega-tts-key` and that value equals OMEGA_TTS_SHARED_KEY exactly.

The key is read from the environment on every request. When the variable is absent or empty
the header is ignored and the route behaves exactly as 3.5.333 did: 401 without a session.
No secret is stored in this image, and no comparison is done unless both sides are non-empty.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = __import__("re").subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.334"', s, count=1, flags=__import__("re").M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '    _user = _read_session(request)\n',
    '    _user = _read_session(request)\n'
    '    # 3.5.334 (Main 11:13): the avatar app\'s worker speaks with a shared key. A session\n'
    '    # still works; the header is honoured only when the environment holds a real value and\n'
    '    # the two match. With no value set this route behaves exactly as it did before.\n'
    '    if not _user:\n'
    '        try:\n'
    '            _k_env = str(os.environ.get("OMEGA_TTS_SHARED_KEY") or "").strip()\n'
    '            _k_hdr = str(request.headers.get("x-omega-tts-key") or "").strip()\n'
    '            if _k_env and _k_hdr and _hmac.compare_digest(_k_env, _k_hdr):\n'
    '                _user = {"sub": "worker:tts"}\n'
    '        except Exception:  # noqa: BLE001 - a broken key check is simply no key\n'
    '            pass\n',
    "shared-key",
)

if "import hmac as _hmac" not in s:
    s = s.replace("import os\n", "import os\nimport hmac as _hmac\n", 1)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.334")
