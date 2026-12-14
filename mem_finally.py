"""3.5.352: the save runs in a finally, so no return above it can skip the write.

Main 14:01: a block at the bottom of the route is the wrong shape, a capped turn must still be
written, and the write must not depend on remembering to add a save to each new early return.

So the route body becomes `_webchat_impl`, and a thin registered route calls it inside
try/finally. The finally writes this turn under the identity and session id the door already
put on the request scope, whatever path produced the answer: the model, a canned intro, a
refusal, or the capped sentence. The existing save block stays where it is and the write is
idempotent, so nothing that worked before changes.
Applies after 3.5.351.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.352"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '@app.post("/api/webchat")\n'
    'async def webchat(request: Request):\n'
    '    """Every answer path persists, including the instant ones.\n',
    'def _turn_save_finally(request, resp):\n'
    '    """3.5.352: write this turn, whatever path answered it.\n'
    '\n'
    '    Main 14:01: a capped turn must still be written, and the write must not depend on a\n'
    '    save call at the bottom of the route. Identity and session come from the request\n'
    '    scope the door fills, so this is the same key the next turn reads.\n'
    '    """\n'
    '    try:\n'
    '        _sc = request.scope or {}\n'
    '        _fsub = str(_sc.get("omega_sub") or "")\n'
    '        _fsid = str(_sc.get("omega_sid") or "")\n'
    '        if not (_fsub and _fsid):\n'
    '            _sd_hist("save_skipped", "", "finally_no_identity")\n'
    '            return\n'
    '        _fans = ""\n'
    '        if isinstance(resp, dict):\n'
    '            _fans = str(resp.get("answer") or "")\n'
    '        if not _fans:\n'
    '            _sd_hist("save_skipped", "", "finally_no_answer")\n'
    '            return\n'
    '        _fmsg = ""\n'
    '        try:\n'
    '            _fb = (request.scope or {}).get("omega_body") or {}\n'
    '            _fmsg = str((_fb or {}).get("message") or "")[:4000]\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _fmsg = ""\n'
    '        if not _fmsg:\n'
    '            _sd_hist("save_skipped", "", "finally_no_msg")\n'
    '            return\n'
    '        _hist_save(_fsub, [{"role": "me", "text": _fmsg},\n'
    '                           {"role": "ai", "text": _fans[:_HIST_CHARS]}], _fsid)\n'
    '    except Exception as exc:  # noqa: BLE001 - the save never breaks a reply\n'
    '        try:\n'
    '            _sd_hist("save_skipped", "", "finally_error")\n'
    '            logging.getLogger("omega.mem").warning("finally save failed: %r", exc)\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n'
    '\n'
    '\n'
    '@app.post("/api/webchat")\n'
    'async def webchat(request: Request):\n'
    '    """3.5.352: the handler runs inside a finally that writes the turn."""\n'
    '    resp = None\n'
    '    try:\n'
    '        try:\n'
    '            request.scope["omega_body"] = await request.json()\n'
    '        except Exception:  # noqa: BLE001\n'
    '            request.scope["omega_body"] = {}\n'
    '        resp = await _webchat_route_inner(request)\n'
    '        return resp\n'
    '    finally:\n'
    '        _turn_save_finally(request, resp)\n'
    '\n'
    '\n'
    'async def _webchat_route_inner(request: Request):\n'
    '    """Every answer path persists, including the instant ones.\n',
    "finally-wrapper",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.352 (save in a finally)")
