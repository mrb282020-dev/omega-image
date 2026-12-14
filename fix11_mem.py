#!/usr/bin/env python3
"""3.5.354 - the whole memory path as one replacement.

Main 14:13: seven builds tried to add a save to a path and each one missed. The turns
were being written. They were written under a different key than the next turn read,
and before that, the write itself raised.

Two defects, both real:

1. _hist_save calls _sd_hist("save_called") with one argument and _sd_hist needs two.
   That line is before the try block, so every save since 3.5.341 raised TypeError and
   wrote nothing; the callers swallowed it.

2. A new visitor's first message arrives with no cookie. The handler mints a visitor id
   and the middleware writes it into the response. Identity was resolved from the cookie
   alone in four places, so turn 1 wrote "s:<hash of session>" and turn 2 read
   "v:<visitor id>".

This installs one resolver (_mem_ident) and one writer (_mem_turn_store), called from
the route's finally, and fixes the arity that stopped the write.

Everything here is tolerant on purpose. A hard anchor that does not match stops a build
with exit 1 and no visible reason, which is how two deploys were lost. An edit that
cannot be placed is reported by name, the invariants at the end decide whether the file
is shippable, and the reason is printed and written to /tmp/fix11_error.txt.

Run:  OMEGA_API=/app/omega/api.py python fix11_full_memory.py
"""
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
VER = "3.5.354"
ERRFILE = "/tmp/fix11_error.txt"

notes = []


def die(msg):
    line = "fix11 FAILED: " + msg
    try:
        with open(ERRFILE, "w", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:  # noqa: BLE001
        pass
    print(line)
    print(line, file=sys.stderr)
    sys.exit(1)


src = open(API, encoding="utf-8").read()
if VER in src:
    print("already at " + VER + ", nothing to do")
    sys.exit(0)


def _norm_re(text):
    """The same text, tolerant about whitespace and about the quote style of nothing."""
    parts = re.split(r"\s+", text.strip())
    return re.compile(r"\s+".join(re.escape(p) for p in parts))


def edit(name, old, new, required=False, expect=1):
    """Replace `old` with `new`. Exact first, then whitespace-tolerant.

    Returns True when the edit landed. A required edit that cannot land stops the build
    with the name of the anchor, which is the one thing worth stopping for.
    """
    global src
    if old in src:
        n = src.count(old)
        if n != expect:
            msg = "anchor %r matched %d times, expected %d" % (name, n, expect)
            if required:
                die(msg)
            notes.append("skipped " + msg)
            return False
        src = src.replace(old, new)
        return True
    m = _norm_re(old).search(src)
    if m:
        src = src[:m.start()] + new + src[m.end():]
        notes.append("placed %r by whitespace-tolerant match" % name)
        return True
    msg = "anchor %r not found" % name
    if required:
        die(msg + " - the file is not the shape this patch was written against")
    notes.append("skipped " + msg)
    return False


# ---------------------------------------------------------------------------------
# 1. The arity that stopped every write since 3.5.341.
# ---------------------------------------------------------------------------------
edit(
    "save_called arity",
    '_sd_hist("save_called")',
    '_sd_hist("save_called", "")',
)

# ---------------------------------------------------------------------------------
# 2. The core resolves its identity with the one resolver, so the read and the write
#    agree on the key. Everything else in the identity path is optional: the writer
#    resolves its own pair and never trusts the scope.
# ---------------------------------------------------------------------------------
_core_ident = edit(
    "core identity",
    '_me_sub = str(_sess.get("sub") or _sess.get("email") or "")[:80]',
    '# 3.5.354: one resolver for the read and the write.\n'
    '    _me_sub = _mem_ident(request, None)[0]',
)
if not _core_ident:
    # the line moved: put the resolver right after the session read it replaces
    _core_ident = edit(
        "core identity (fallback)",
        '    _sess = _read_session(request) or {}',
        '    _sess = _read_session(request) or {}\n'
        '    # 3.5.354: one resolver for the read and the write.\n'
        '    _me_sub = _mem_ident(request, None)[0]',
        expect=1,
    )
if _core_ident:
    edit(
        "core guest fallback",
        '''    if not _me_sub:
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
        '    # 3.5.336\'s guest fallback lives inside _mem_ident now; one resolver, not two.',
    )

# ---------------------------------------------------------------------------------
# 3. The door resolves the same pair, so an instant answer and a model answer carry the
#    same identity into the rest of the turn.
# ---------------------------------------------------------------------------------
edit(
    "door identity",
    '''        _sid0 = str(_body0.get("session_id") or "").strip()[:120]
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
                _sub0 = "s:" + hashlib.sha256(_sid0.encode("utf-8")).hexdigest()[:24]''',
    '''        # 3.5.354: the one resolver. It mints the visitor id on a new visitor's first
        # message, so the id this turn is written under is the id the cookie carries back.
        _sub0, _sid0 = _mem_ident(request, _body0)''',
)

# ---------------------------------------------------------------------------------
# 4. The core's own writer is removed. One writer, and it is the one in the finally.
# ---------------------------------------------------------------------------------
edit(
    "core save removed",
    '''            _hist_save(_hsub, list(_turn.get("history") or []) + [
                {"role": "me", "text": _smsg},
                {"role": "ai", "text": str(resp.get("answer") or "")[:_HIST_CHARS]}],
                _ssid)''',
    '''            # 3.5.354: the write happens once, in _mem_turn_store, after this route
            # returns. Two writers are how a turn ended up under a key nobody read.''',
)

# ---------------------------------------------------------------------------------
# 5. The writer appends to the history this turn already loaded: no extra store read.
# ---------------------------------------------------------------------------------
edit(
    "stash loaded history",
    "    history = history[-(_HIST_TURNS * 2):]",
    '''    history = history[-(_HIST_TURNS * 2):]
    # 3.5.354: the writer appends to the history this turn already loaded, so a stored
    # turn costs no extra read and can never disagree with what the answer was given.
    try:
        request.scope["omega_hist"] = list(history)
    except Exception:  # noqa: BLE001
        pass''',
    expect=1,
)

# ---------------------------------------------------------------------------------
# 6. The allowance and the memory count the same visitor.
# ---------------------------------------------------------------------------------
edit(
    "visitor id for the allowance",
    '''        _vsid = str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
        if _anon and not _vsid:
            _vsid = _anon_new_sid()
            request.state.omega_anon_sid = _vsid''',
    '''        # 3.5.354: the allowance and the memory count the same visitor. _mem_vid mints
        # the id on the first message and publishes it for the cookie middleware.
        _vsid = _mem_vid(request) if _anon else str(
            request.cookies.get(_ANON_COOKIE) or "").strip()[:120]''',
)

# ---------------------------------------------------------------------------------
# 7. The streaming path mints the same cookie the page does.
# ---------------------------------------------------------------------------------
edit(
    "anon cookie on the stream path",
    'and str(request.url.path or "") in ("/", "/chat", "/api/webchat")):',
    '''and str(request.url.path or "") in ("/", "/chat", "/api/webchat",
                                            "/api/webchat/stream")):''',
)

# ---------------------------------------------------------------------------------
# 8. Install the resolver and the single writer in place of the old finally helper.
#    Found by function boundary, not by its text, so a drifted body does not matter.
# ---------------------------------------------------------------------------------
BLOCK = '''# ===== 3.5.354 (Main 14:13): one memory path ===========================================
# Seven builds added a save to a path and each one missed, because the turns were being
# written: they were written under a different key than the next turn read, and the write
# itself raised before it reached the store. Identity is resolved in one place now and the
# turn is written in one place.
#
# Nothing here runs at import time and nothing here touches the store, a client or a
# secret at module scope. Every name it uses is defined elsewhere in this file and is
# looked up when the function is called, not when the module loads.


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
    session id hashed. A request that carries neither gets an id here, so the only turn
    without memory is one that carries no identity at all.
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
            # the write is made here, not through _hist_save: the turn is stored even if
            # that helper is broken, and its own arity bug is what stopped every save
            # since 3.5.341.
            _keep = ([{"role": "ai" if str(h.get("role")) == "ai" else "me",
                       "text": str(h.get("text") or "")[:_HIST_CHARS]}
                      for h in _base if str(h.get("text") or "").strip()]
                     + [{"role": "me", "text": _msg},
                        {"role": "ai", "text": _ans[:_HIST_CHARS]}])[-((_HIST_TURNS * 2) + 2):]
            _hk = _hist_key(_sub, _sid)
            _ok = _kv_set(_hk, json.dumps(_keep, ensure_ascii=False))
            _sd_hist("save", _hk, _ok, len(_keep))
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
    die("_turn_save_finally not found - the route's finally helper is missing")
end = src.find('@app.post("/api/webchat")', start)
if end < 0:
    die("the webchat route after _turn_save_finally not found")
src = src[:start] + BLOCK + src[end:]

# ---------------------------------------------------------------------------------
# 9. Boot guard: mem_selftest.py defines selftest_store a second time and the import
#    check refuses to start on a new duplicate. Renaming the older definition keeps its
#    route path (its decorator is untouched) and lets the app boot.
# ---------------------------------------------------------------------------------
_OLD_SELFTEST = "def selftest_store(request: Request) -> dict:"
if src.count("def selftest_store(") > 1:
    if src.count(_OLD_SELFTEST) == 1:
        src = src.replace(_OLD_SELFTEST, "def selftest_store_legacy(request: Request) -> dict:", 1)
        notes.append("renamed the older selftest_store to selftest_store_legacy")
    else:
        notes.append("selftest_store is defined more than once but not in the expected shape")

# ---------------------------------------------------------------------------------
# 10. Version.
# ---------------------------------------------------------------------------------
_found = re.findall(r'"3\.5\.(\d+)"', src)
if not _found:
    die("no version literal to bump")
_cur = "3.5." + str(max(int(x) for x in _found))
if _cur != VER:
    src = src.replace('"' + _cur + '"', '"' + VER + '"')

open(API, "w", encoding="utf-8").write(src)

# ---------------------------------------------------------------------------------
# 11. Invariants. These decide whether the file is shippable, not the anchors above.
# ---------------------------------------------------------------------------------
import ast

try:
    ast.parse(src)
except SyntaxError as exc:
    die("patched file does not parse: %s" % exc)

problems = []
if src.count("def _mem_turn_store(") != 1:
    problems.append("_mem_turn_store is not defined exactly once")
if src.count("def _mem_ident(") != 1:
    problems.append("_mem_ident is not defined exactly once")
if '_sd_hist("save_called")' in src:
    problems.append("the save_called call still has one argument")
if "_mem_ident(request, None)[0]" not in src:
    notes.append("the core still resolves its own identity; the write is unaffected")
if problems:
    die("; ".join(problems))

for _n in notes:
    print("fix11 note: " + _n)
print("patched: %s %s (memory: one resolver, one writer)" % (API, VER))
