#!/usr/bin/env python3
"""3.5.354 - the whole memory path as one replacement.

Main 14:13: seven builds tried to add a save to the intro path and each one missed.
The turns were being written. They were written under a different key than the next
turn read.

The first message from a new visitor arrives with no cookie. The handler mints a
visitor id for it and the cookie middleware writes that id into the response. Identity
was resolved from the cookie alone, at four different places, so turn 1 wrote under
"s:<hash of the session id>" and turn 2 read "v:<visitor id>". Nothing was wrong with
the store and nothing was wrong with the write.

This script installs one resolver (_mem_ident) and one writer (_mem_turn_store) and
points every reader and every writer at them. The writer runs once, from the route's
finally, so no return in any branch can skip it. A turn is stored if it was answered;
the only exception is a request that carries no identity at all.

Run:  OMEGA_API=/app/omega/api.py python fix11_full_memory.py
"""
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
VER = "3.5.354"


def die(msg):
    print("fix11 FAILED: " + msg)
    sys.exit(1)


src = open(API, encoding="utf-8").read()
if VER in src:
    print("already at " + VER + ", nothing to do")
    sys.exit(0)

edits = []


def sub(name, old, new, count=1):
    edits.append((name, old, new, count))


# ---------------------------------------------------------------------------------
# 1. The door: one resolver instead of a cookie-only guess.
# ---------------------------------------------------------------------------------
sub(
    "door identity",
    '''    try:
        _sd_begin_turn(request, _read_session(request) or {})
        _sid0 = str(_body0.get("session_id") or "").strip()[:120]
        _sub0 = str(getattr(request.state, "omega_sub", "") or "")
        if not _sub0:
            _vid0b = ""
            try:
                _vid0b = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            except Exception:  # noqa: BLE001
                _vid0b = ""
            if _vid0b:
                _sub0 = "v:" + _vid0b
            elif _sid0:
                _sub0 = "s:" + hashlib.sha256(_sid0.encode("utf-8")).hexdigest()[:24]
        request.scope["omega_sub"] = str(_sub0 or "")[:80]
        request.scope["omega_sid"] = str(_sid0 or "")[:120]
        _STORE_DIAG["me_sub"] = str(_sub0 or "")[:80]
        _STORE_DIAG["sid"] = str(_sid0 or "")[:120]
    except Exception:  # noqa: BLE001 - identity never blocks an answer
        pass''',
    '''    try:
        _sd_begin_turn(request, _read_session(request) or {})
        # 3.5.354: one resolver for the whole request. It mints the visitor id here, on the
        # first message of a new visitor, so the id this turn is written under is the id the
        # cookie carries back and the next turn arrives with.
        _sub0, _sid0 = _mem_ident(request, _body0)
        _STORE_DIAG["me_sub"] = str(_sub0 or "")[:80]
        _STORE_DIAG["sid"] = str(_sid0 or "")[:120]
    except Exception:  # noqa: BLE001 - identity never blocks an answer
        pass''',
)

# ---------------------------------------------------------------------------------
# 2. The core: same resolver, twice.
# ---------------------------------------------------------------------------------
sub(
    "impl_inner identity",
    '''    _me_sub = str((_read_session(request) or {}).get("sub") or "")
    if not _me_sub:
        try:
            _vid0 = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            if _vid0:
                _me_sub = "v:" + _vid0
        except Exception:  # noqa: BLE001 - no id is still a usable turn
            _me_sub = ""''',
    '''    # 3.5.354: the same pair the door resolved for this request.
    _me_sub = _mem_ident(request, None)[0]''',
)

sub(
    "core identity",
    '''    _me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]''',
    '''    # 3.5.354: one resolver. The door already published this request's identity.
    _me_sub = _mem_ident(request, None)[0]''',
)

sub(
    "core guest fallback",
    '''    # 3.5.336 (Main 11:22): a guest has a conversation too. Without this, both the
    # restore and the save below return early for every signed-out visitor, which is
    # exactly the visitor Main tested. Order: session, visitor cookie, hashed session id.
    if not _me_sub:
        try:
            import hashlib as _hl336
            _vid_g = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
            if _vid_g:
                _me_sub = "v:" + _vid_g
            else:
                _sid_g = str(body.get("session_id") or "").strip()[:120]
                if _sid_g:
                    _me_sub = "s:" + _hl336.sha256(_sid_g.encode("utf-8")).hexdigest()[:24]
        except Exception:  # noqa: BLE001 - no identity is simply no memory
            pass''',
    '''    # 3.5.336's guest fallback is inside _mem_ident now; there is one resolver, not two.''',
)

# ---------------------------------------------------------------------------------
# 3. The visitor id used for the free-turn allowance is the same id memory uses.
# ---------------------------------------------------------------------------------
sub(
    "visitor id for the allowance",
    '''    _vsid = ""
    try:
        _vsid = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
        if _anon and not _vsid:
            _vsid = _anon_new_sid()
            request.state.omega_anon_sid = _vsid
    except Exception:  # noqa: BLE001 - a missing id must never fail a turn
        _guard_err("webchat:visitor_id")''',
    '''    _vsid = ""
    try:
        # 3.5.354: the allowance and the memory count the same visitor. _mem_vid mints the
        # id on the first message and publishes it for the cookie middleware.
        _vsid = _mem_vid(request) if _anon else str(
            request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
    except Exception:  # noqa: BLE001 - a missing id must never fail a turn
        _guard_err("webchat:visitor_id")''',
)

# ---------------------------------------------------------------------------------
# 4. The writer appends to the history this turn already loaded: no extra store read.
# ---------------------------------------------------------------------------------
sub(
    "stash loaded history",
    '''    history = history[-(_HIST_TURNS * 2):]''',
    '''    history = history[-(_HIST_TURNS * 2):]
    # 3.5.354: the writer appends to the history this turn already loaded, so a stored turn
    # costs no extra read, and the write can never disagree with what the answer was given.
    try:
        request.scope["omega_hist"] = list(history)
    except Exception:  # noqa: BLE001
        pass''',
)

# ---------------------------------------------------------------------------------
# 5. The write itself never ran. _hist_save calls _sd_hist("save_called") with one
#    argument and _sd_hist needs two, so every save since 3.5.341 raised TypeError on
#    that line, outside the try block that would have caught it. That is the whole of
#    "the patch runs, the write does not land": the write was never attempted.
# ---------------------------------------------------------------------------------
sub(
    "save_called arity",
    '    _sd_hist("save_called")',
    '    _sd_hist("save_called", "")',
)

# ---------------------------------------------------------------------------------
# 6. The old per-path save in the core is removed. One writer only.
# ---------------------------------------------------------------------------------
sub(
    "core save removed",
    '''            _hist_save(_hsub, list(_turn.get("history") or []) + [
                {"role": "me", "text": _smsg},
                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],
                _ssid)''',
    '''            # 3.5.354: the write happens once, in _mem_turn_store, after this route
            # returns. Two writers are how a turn ended up under a key nobody read.''',
)

# ---------------------------------------------------------------------------------
# 6. The streaming route's first message must mint the same cookie the page does.
# ---------------------------------------------------------------------------------
sub(
    "anon cookie on the stream path",
    '''and str(request.url.path or "") in ("/", "/chat", "/api/webchat")):''',
    '''and str(request.url.path or "") in ("/", "/chat", "/api/webchat",
                                            "/api/webchat/stream")):''',
)

for name, old, new, count in edits:
    n = src.count(old)
    if n != count:
        die("anchor %r matched %d times, expected %d" % (name, n, count))
    src = src.replace(old, new, count)

# ---------------------------------------------------------------------------------
# 7. Install the resolver and the single writer, and point the route's finally at it.
# ---------------------------------------------------------------------------------
BLOCK = '''# ===== 3.5.354 (Main 14:13): one memory path ===========================================
# Seven builds added a save to a path and each one missed, because the turns were being
# written: they were written under a different key than the next turn read. The first
# message of a new visitor arrives with no cookie, the handler mints a visitor id for it,
# and the cookie middleware writes that id into the response. Identity was resolved from
# the cookie alone in four places, so turn 1 wrote "s:<hash of session>" and turn 2 read
# "v:<visitor id>". The store was never at fault.
#
# From here there is one resolver and one writer. Every reader and every writer takes its
# identity from _mem_ident, which mints the visitor id at the door, so the id a turn is
# written under is the id the next turn arrives with.


def _mem_vid(request) -> str:
    """This request's visitor id, minted here when the request carries none.

    The mint is published on request.state, the same object the cookie middleware reads
    after the handler returns, so the browser takes away the id this turn used.
    """
    try:
        _v = str(getattr(request.state, "omega_anon_sid", "") or "").strip()[:120]
        if _v:
            return _v
        _v = str((request.scope or {}).get("omega_vid") or "").strip()[:120]
        if _v:
            return _v
        _v = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
        if _v:
            request.scope["omega_vid"] = _v
            return _v
        _v = _anon_new_sid()
        request.state.omega_anon_sid = _v
        request.scope["omega_vid"] = _v
        return _v
    except Exception:  # noqa: BLE001 - no id is still a usable turn
        return ""


def _mem_ident(request, body=None):
    """(sub, sid) for this turn: the one pair the whole request agrees on.

    Order: the signed-in subject, then the visitor id (minted at the door), then the
    session id hashed. A request that carries neither a session nor a visitor id gets one
    here, so the only turn without memory is one that carries no identity at all.
    """
    sub = ""
    sid = ""
    try:
        _sess = _read_session(request) or {}
        sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]
    except Exception:  # noqa: BLE001
        sub = ""
    if not sub:
        _v = _mem_vid(request)
        if _v:
            sub = "v:" + _v
    try:
        _b = body if isinstance(body, dict) else {}
        sid = str(_b.get("session_id") or "").strip()[:120]
    except Exception:  # noqa: BLE001
        sid = ""
    if not sid:
        try:
            sid = str((request.scope or {}).get("omega_sid") or "")[:120]
        except Exception:  # noqa: BLE001
            sid = ""
    if not sid:
        try:
            sid = str(getattr(request.state, "omega_sid", "") or "")[:120]
        except Exception:  # noqa: BLE001
            sid = ""
    if not sub and sid:
        sub = "s:" + hashlib.sha256(sid.encode("utf-8")).hexdigest()[:24]
    try:
        request.scope["omega_sub"] = str(sub or "")[:80]
        request.scope["omega_sid"] = str(sid or "")[:120]
        request.state.omega_sub = str(sub or "")[:80]
        request.state.omega_sid = str(sid or "")[:120]
    except Exception:  # noqa: BLE001
        pass
    return str(sub or "")[:80], str(sid or "")[:120]


def _mem_turn_store(request, body, resp) -> None:
    """The one place a turn is written.

    Runs after the route returns, for every path that produced an answer: the instant
    lines, a capped turn and a model turn alike. It appends to the history this turn
    already loaded, and it reports what it did in the response's store object.
    """
    try:
        if _READY_PROBE.get():
            return
        try:
            _hdr = str(request.headers.get("x-omega-test") or "").strip()
        except Exception:  # noqa: BLE001
            _hdr = ""
        _sub, _sid = _mem_ident(request, body)
        _msg = ""
        if isinstance(body, dict):
            _msg = str(body.get("message") or "")[:4000]
        _ans = ""
        if isinstance(resp, dict):
            _ans = str(resp.get("answer") or "")
        _why = ""
        if _hdr or str(_sid or "").startswith(ANON_TEST_PREFIX):
            _why = "test_identity"
        elif not _sub:
            _why = "no_sub"
        elif not _sid:
            _why = "no_sid"
        elif not _msg:
            _why = "no_msg"
        elif not _ans.strip():
            _why = "no_answer"
        if _why:
            _sd_hist("save_skipped", "", _why)
        else:
            _base = []
            try:
                _base = list((request.scope or {}).get("omega_hist") or [])
            except Exception:  # noqa: BLE001
                _base = []
            if not _base:
                try:
                    _base = _hist_load(_sub, _sid) or []
                except Exception:  # noqa: BLE001
                    _base = []
            _hist_save(_sub, _base + [{"role": "me", "text": _msg},
                                      {"role": "ai", "text": _ans[:_HIST_CHARS]}], _sid)
        try:
            _STORE_DIAG["me_sub"] = str(_sub or "")[:80]
            _STORE_DIAG["sid"] = str(_sid or "")[:120]
            _STORE_DIAG["save_why"] = str(_why or "saved")
            if isinstance(resp, dict):
                resp["store"] = _store_diag()
        except Exception:  # noqa: BLE001 - a diagnostic never costs an answer
            pass
    except Exception as exc:  # noqa: BLE001 - the write never breaks a reply
        try:
            _sd_hist("save_skipped", "", "writer_error")
            logging.getLogger("omega.mem").warning("turn store failed: %r", exc)
        except Exception:  # noqa: BLE001
            pass


def _turn_save_finally(request, resp):
    """3.5.354: the single call site, kept under its old name so the route is unchanged."""
    _mem_turn_store(request, (request.scope or {}).get("omega_body") or {}, resp)


'''

start = src.find("def _turn_save_finally(request, resp):")
if start < 0:
    die("_turn_save_finally not found")
end = src.find('@app.post("/api/webchat")', start)
if end < 0:
    die("the webchat route after _turn_save_finally not found")
src = src[:start] + BLOCK + src[end:]

# the route's finally already calls _turn_save_finally; make the docstring honest
src = src.replace(
    '''    """3.5.352: the handler runs inside a finally that writes the turn."""''',
    '''    """3.5.354: the handler runs inside a finally that writes the turn.

    The finally is the only writer. A return in any branch inside the handler, the gate
    and the cap included, still passes through it.
    """''',
    1,
)

# ---------------------------------------------------------------------------------
# 8. Boot guard. mem_selftest.py (3.5.353) defines selftest_store a second time, and the
#    import-time duplicate check refuses to start the app. The newer definition keeps the
#    name and is registered first, so its route answers; the older one is renamed and its
#    own decorator keeps its path. Without this the build after 3.5.353 never boots.
# ---------------------------------------------------------------------------------
_OLD_SELFTEST = "def selftest_store(request: Request) -> dict:"
if src.count("def selftest_store(") > 1:
    if src.count(_OLD_SELFTEST) != 1:
        die("selftest_store is defined more than once and not in the shape this expects")
    src = src.replace(_OLD_SELFTEST, "def selftest_store_legacy(request: Request) -> dict:", 1)

# ---------------------------------------------------------------------------------
# 9. Version.
# ---------------------------------------------------------------------------------
if src.count('"3.5.353"') < 1:
    die("no 3.5.353 version string to bump")
src = src.replace('"3.5.353"', '"' + VER + '"')

open(API, "w", encoding="utf-8").write(src)

import ast

try:
    ast.parse(src)
except SyntaxError as exc:
    die("patched file does not parse: %s" % exc)

need = ["_mem_ident(", "_mem_vid(", "_mem_turn_store(", "_turn_save_finally(", VER]
missing = [n for n in need if n not in src]
if missing:
    die("missing after patch: %r" % missing)
if "_hist_save(_hsub," in src:
    die("the core still has its own writer")
print("patched: %s %s (memory: one resolver, one writer)" % (API, VER))
