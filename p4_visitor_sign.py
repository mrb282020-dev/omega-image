"""Patch P4, re-based for the 3.5.418 tree: the visitor cookie is signed, existing ids migrate.

Why this file exists: the first P4 (visitor_sign.py) was written against the 3.5.386 overlay and
two of its nine hunks no longer match the 3.5.418 tree, both in code that later builds rewrote:
  - the minting block: 418 sets `max_age=int(VISITOR_COOKIE_MAXAGE)` (3.5.407 made Max-Age an
    integer) and shapes the surrounding `if` differently;
  - the memory patch's `_vsid = _mem_vid(request) if _anon else str(request.cookies.get(
    _ANON_COOKIE) or "").strip()[:120]`.
So this version stops matching that prose exactly and locates both places by shape, asserting a
single match for each and refusing to guess.

What it does, in order:
  1. inserts the signing helpers after _anon_new_sid (unchanged from the first version);
  2. replaces _anon_sid_of with the resolving version (unchanged): a signed id is used as-is, an
     unsigned id the store knows is accepted once and reissued signed, an unknown or forged id
     becomes a fresh signed id, and an unreadable store keeps the old id;
  3. normalises the remaining direct reads of the cookie to _anon_sid_of(request), and for the
     memory patch's _vsid line keeps _mem_vid() on the branch where it is used today, routing only
     the cookie branch through the verifier:
         _vsid = _mem_vid(request) if _anon else _anon_sid_of(request)
  4. signs the cookie the middleware writes: the reissue block is inserted above the existing
     minting `if`, reusing whatever max_age expression that call uses, and the value passed to the
     existing set_cookie is wrapped in _anon_sign().

The two things that must survive, because they are the whole point of P4:
  - a signed cookie behaves like today's cookie everywhere, including the memory path;
  - an unsigned id the store knows is accepted once and reissued signed, so no visitor loses
    their memory or their count.

Acceptance, from outside (see ACCEPTANCE.md, section P4):
  1. POST /api/webchat, Origin site, Cookie omega_visitor=legacy14dec7f3a9 (an unsigned id the
     store knows), body {"message":"إيه اسمي وإيه اللي بحبه؟"} -> 200, still names سامي and
     القهوة السادة, and sets omega_visitor=legacy14dec7f3a9.<signature>.
  2. Same with that signed cookie -> same memory, no Set-Cookie.
  3. Cookie omega_visitor=randomstring -> fresh signed id in Set-Cookie.
  4. Cookie omega_visitor=legacy14dec7f3a9.deadbeef (forged) -> fresh signed id, no access to that
     id's memory.
  5. No cookie -> a signed id is minted, as before.

Version marker: OMEGA_PATCH_VERSION (default 3.5.419) + "-visitor-sign-418". A re-run at the same
version refuses; a different version applies as a different patch.
"""
import os
import re

VER = str(os.environ.get("OMEGA_PATCH_VERSION") or "3.5.419").strip()
MARK = VER + "-visitor-sign-418"

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

if MARK in s:
    raise SystemExit("already applied: " + MARK)

# ---------------------------------------------------------------- 1. helpers, after _anon_new_sid
# The helpers go after the END of _anon_new_sid, never inside it. Anchoring on the def line plus
# its docstring and inserting there swallows the rest of the body: the function then returns None,
# _anon_sign(None) writes an empty cookie, and a visitor's memory is lost. A parse check cannot see
# that, which is why the self-check below calls the functions instead.
_DEF_NEW_SID = "def _anon_new_sid() -> str:"
if s.count(_DEF_NEW_SID) != 1:
    raise SystemExit("anchor _anon_new_sid matched %d times" % s.count(_DEF_NEW_SID))
_ls = s.splitlines(True)
_def_i = None
for _idx, _ln in enumerate(_ls):
    if _ln.startswith(_DEF_NEW_SID):
        _def_i = _idx
        break
if _def_i is None:
    raise SystemExit("could not locate the _anon_new_sid definition line")
_end_i = None
for _idx in range(_def_i + 1, len(_ls)):
    _ln = _ls[_idx]
    if not _ln.strip():
        continue
    if (len(_ln) - len(_ln.lstrip())) <= 0:
        _end_i = _idx
        break
if _end_i is None:
    raise SystemExit("could not find the end of the _anon_new_sid block")

HELPERS = '''

# {MARK} (infra, 2026-12-15): the visitor id was whatever the client sent, so the daily allowance
# reset by rotating the cookie. The id is signed now; an id minted before this change is accepted
# once when the store already knows it, and replaced by a signed cookie.
def _anon_sign(sid: str) -> str:
    """The cookie value for a visitor id: <id>.<16 hex-ish chars of HMAC>."""
    try:
        _sid = str(sid or "")[:120]
        _sec = _session_secret() or ""
        if not _sec or not _sid:
            return _sid
        return _sid + "." + _sign(_sec, "anon:" + _sid)[:16]
    except Exception:  # noqa: BLE001 - a cookie that cannot be signed is still a cookie
        return str(sid or "")[:120]


def _anon_verify(raw: str):
    """(id, state) where state is 'signed', 'legacy' or 'bad'."""
    try:
        _raw = str(raw or "").strip()[:200]
        if not _raw:
            return "", "bad"
        _sec = _session_secret() or ""
        if not _sec:
            return _raw[:120], "signed"
        if "." in _raw:
            _sid, _sig = _raw.rsplit(".", 1)
            if _sid and hmac.compare_digest(_sig, _sign(_sec, "anon:" + _sid)[:16]):
                return _sid[:120], "signed"
            return "", "bad"
        return _raw[:120], "legacy"
    except Exception:  # noqa: BLE001 - an unreadable cookie is not an identity
        return "", "bad"


def _anon_known(sid: str):
    """True when the store holds this visitor, False when it says no, None when it cannot say.

    Three signals, because losing a visitor's memory is the one outcome this patch must never
    cause: the guest message count, the tier key, and a row in omega_memory under "v:<id>".
    None means the store could not answer, and the caller then keeps the old id.
    """
    if not sid:
        return False
    try:
        n = _anon_msg_count(sid)
    except Exception:  # noqa: BLE001
        n = -1
    if n is None or int(n) < 0:
        return None
    if int(n) > 0:
        return True
    try:
        if str(_kv_get("tier:v:" + str(sid)[:118]) or "").strip():
            return True
    except Exception:  # noqa: BLE001
        return None
    try:
        r = _neon_sql("SELECT 1 AS x FROM omega_memory WHERE client_id=$1 LIMIT 1",
                      ["v:" + str(sid)[:118]])
    except Exception:  # noqa: BLE001
        return None
    if r is None:
        return None
    if (r.get("rows") or []):
        return True
    return False
'''
HELPERS = HELPERS.replace("{MARK}", MARK)
s = "".join(_ls[:_end_i]) + HELPERS + "".join(_ls[_end_i:])

# ---------------------------------------------------------------- 2. _anon_sid_of
OLD_SID_OF = '''def _anon_sid_of(request) -> str:
    try:
        return str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]
    except Exception:  # noqa: BLE001
        return ""
'''
NEW_SID_OF = '''def _anon_sid_of(request) -> str:
    """The visitor id for this request, signed ({MARK}).

    A signed id is used as-is. An unsigned id the store knows is accepted once and a signed
    replacement is issued, so no existing visitor loses their memory or their count. An
    unsigned id the store does not know, or a forged signature, is replaced by a fresh signed
    id. An unreadable store keeps the old id rather than losing a visitor's history.
    Resolved once per request: the charge site and the handler both call this.
    """
    try:
        done = str(getattr(request.state, "omega_anon_resolved", "") or "")
        if done:
            return done
    except Exception:  # noqa: BLE001
        pass
    try:
        raw = request.cookies.get(_ANON_COOKIE) or ""
        raw = str(raw).strip()
    except Exception:  # noqa: BLE001
        return ""
    sid, state = _anon_verify(raw)
    if state == "signed":
        out = sid
    elif state == "legacy" and sid:
        known = True
        try:
            known = _anon_known(sid)
        except Exception:  # noqa: BLE001 - an unreadable store keeps the old id
            known = None
        if known is not False:
            out = sid
            try:
                request.state.omega_anon_reissue = sid
            except Exception:  # noqa: BLE001
                pass
        else:
            out = _anon_new_sid()
            try:
                request.state.omega_anon_sid = out
                request.state.omega_anon_reissue = out
            except Exception:  # noqa: BLE001
                pass
    else:
        out = ""
        try:
            out = str(getattr(request.state, "omega_anon_sid", "") or "")
        except Exception:  # noqa: BLE001
            out = ""
        if not out:
            out = _anon_new_sid()
            try:
                request.state.omega_anon_sid = out
                if raw:
                    request.state.omega_anon_reissue = out
            except Exception:  # noqa: BLE001
                pass
    try:
        request.state.omega_anon_resolved = out
    except Exception:  # noqa: BLE001
        pass
    return out
'''
NEW_SID_OF = NEW_SID_OF.replace("{MARK}", MARK)
if s.count(OLD_SID_OF) != 1:
    raise SystemExit("anchor _anon_sid_of matched %d times" % s.count(OLD_SID_OF))
s = s.replace(OLD_SID_OF, NEW_SID_OF, 1)

# --------------------------------------- 3. the memory patch's _vsid line, and other direct reads
# 3.5.418: _vsid = _mem_vid(request) if _anon else str(request.cookies.get(_ANON_COOKIE) or "")...
# _mem_vid() keeps the branch it owns; only the cookie branch goes through the verifier.
_VSID_HEAD = "_vsid = _mem_vid(request) if _anon else"
_n = s.count(_VSID_HEAD)
if _n != 1:
    raise SystemExit("anchor _vsid (memory patch) matched %d times, expected 1" % _n)
_i = s.index(_VSID_HEAD)
_line_start = s.rfind("\n", 0, _i) + 1
_indent = s[_line_start:_i]
if _indent.strip():
    raise SystemExit("the _vsid line does not start its own line")
# Walk to the end of the whole conditional expression: from just after `else`, track bracket depth
# until it returns to zero at a line end. The 3.5.418 tree wraps the else branch onto a second
# line, so a single-line match would leave the continuation behind and break the file.
_j = _i + len(_VSID_HEAD)
_depth = 0
_k = _j
while _k < len(s):
    _ch = s[_k]
    if _ch in "([{":
        _depth += 1
    elif _ch in ")]}":
        _depth -= 1
    elif _ch == "\n" and _depth == 0:
        break
    _k += 1
if _k >= len(s):
    raise SystemExit("could not find the end of the _vsid expression")
_old_expr = s[_i:_k]
if "request.cookies.get(_ANON_COOKIE)" not in _old_expr:
    raise SystemExit("the _vsid expression does not read the cookie: %r" % _old_expr[:80])
_new_expr = ("_vsid = _mem_vid(request) if _anon else _anon_sid_of(request)")
s = s[:_i] + (
    "# " + MARK + ": _mem_vid() keeps its branch; the cookie branch is verified/signed.\n"
    + _indent
) + _new_expr + s[_k:]

# The charge site reads state-or-cookie across two lines. Route it through the verifier too, or a
# rotated cookie is still charged (and counted) under an id nobody verified.
_CHARGE_HEAD = '_vid_c = str(getattr(request.state, "omega_anon_sid", "") or'
_n = s.count(_CHARGE_HEAD)
if _n > 1:
    raise SystemExit("anchor _vid_c charge site matched %d times, expected 0 or 1" % _n)
if _n == 1:
    _i = s.index(_CHARGE_HEAD)
    _line_start = s.rfind("\n", 0, _i) + 1
    _indent = s[_line_start:_i]
    _j = _i + len(_CHARGE_HEAD)
    # the head itself opens str( and getattr(, so start the depth where the head leaves it
    _depth = (sum(1 for _c in _CHARGE_HEAD if _c in "([{")
              - sum(1 for _c in _CHARGE_HEAD if _c in ")]}"))
    _k = _j
    while _k < len(s):
        _ch = s[_k]
        if _ch in "([{":
            _depth += 1
        elif _ch in ")]}":
            _depth -= 1
        elif _ch == "\n" and _depth == 0:
            break
        _k += 1
    _span = s[_i:_k]
    if "request.cookies.get(_ANON_COOKIE)" not in _span:
        raise SystemExit("the _vid_c expression does not read the cookie: %r" % _span[:80])
    s = s[:_i] + (
        "_vid_c = (str(getattr(request.state, \"omega_anon_sid\", \"\") or \"\")\n"
        + _indent + "          or _anon_sid_of(request))"
    ) + s[_k:]

for pat in ('str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]',
            'str(request.cookies.get(_ANON_COOKIE) or "")'):
    s = s.replace(pat, '_anon_sid_of(request)')

# ---------------------------------------------------------------- 4. the middleware cookie set
# Locate the 3.5.418 minting call by shape, take its whole argument list (balanced parens, so a
# max_age expression with its own call is kept intact), sign the value it writes, and add a
# reissue branch above the statement that encloses it. No `elif` is needed: when a reissue is
# pending the request DID carry a cookie, so the original minting branch is already false.
_CALL = "resp.set_cookie(_ANON_COOKIE,"
_n = s.count(_CALL)
if _n != 1:
    raise SystemExit("anchor set_cookie(_ANON_COOKIE) matched %d times, expected 1" % _n)
_i = s.index(_CALL)
_j = _i + len("resp.set_cookie(")
_depth = 1
_k = _j
while _k < len(s) and _depth:
    if s[_k] == "(":
        _depth += 1
    elif s[_k] == ")":
        _depth -= 1
    _k += 1
if _depth:
    raise SystemExit("could not balance the set_cookie(_ANON_COOKIE) call")
_call_text = s[_i:_k]
_args = _call_text[len("resp.set_cookie("):-1]
_parts = _args.split(",", 2)
if len(_parts) < 2:
    raise SystemExit("could not read the arguments of set_cookie(_ANON_COOKIE)")
_name = _parts[0].strip()
_value = _parts[1].strip()
if _name != "_ANON_COOKIE" or not _value:
    raise SystemExit("unexpected set_cookie arguments: name=%r value=%r" % (_name, _value))
_reissue_call = _call_text.replace(_value, "_anon_sign(_reissue)", 1)
_signed_call = _call_text.replace(_value, "_anon_sign((%s) or _anon_new_sid())" % _value, 1)
s = s[:_i] + _signed_call + s[_k:]

_lines = s.splitlines(True)
_call_idx = s[: _i].count("\n")
_call_indent = len(_lines[_call_idx]) - len(_lines[_call_idx].lstrip())
_hdr = None
for _m_i in range(_call_idx - 1, -1, -1):
    _ln = _lines[_m_i]
    if not _ln.strip() or _ln.lstrip().startswith("#"):
        continue
    if (len(_ln) - len(_ln.lstrip())) < _call_indent:
        _hdr = _m_i
        break
if _hdr is None:
    raise SystemExit("could not find the statement enclosing set_cookie(_ANON_COOKIE)")
_hdr_line = _lines[_hdr]
_hdr_ind = len(_hdr_line) - len(_hdr_line.lstrip())
if not _hdr_line.lstrip().startswith("if "):
    raise SystemExit("the statement enclosing set_cookie(_ANON_COOKIE) is not an `if`: %r"
                     % _hdr_line.strip()[:60])
_pad = " " * _hdr_ind
BLOCK = (
    _pad + "# " + MARK + ": a legacy id the store knows, or a forged/unknown value that was\n"
    + _pad + "# replaced, gets its signed cookie here. An absent cookie still mints below.\n"
    + _pad + "_reissue = str(getattr(request.state, \"omega_anon_reissue\", \"\") or \"\")\n"
    + _pad + "_raw_v = str(request.cookies.get(_ANON_COOKIE) or \"\")\n"
    + _pad + "if not _reissue and _raw_v:\n"
    + _pad + "    try:\n"
    + _pad + "        _sid_v, _state_v = _anon_verify(_raw_v)\n"
    + _pad + "    except Exception:  # noqa: BLE001 - an unreadable cookie is not an identity\n"
    + _pad + "        _sid_v, _state_v = \"\", \"bad\"\n"
    + _pad + "    if _state_v != \"signed\":\n"
    + _pad + "        _reissue = _anon_sid_of(request) or _anon_new_sid()\n"
    + _pad + "if _reissue:\n"
    + _pad + "    " + _reissue_call.strip() + "\n"
)
s = "".join(_lines[:_hdr]) + BLOCK + "".join(_lines[_hdr:])

# Prove the result before touching the file: a patch that reports success and leaves a tree that
# does not parse is worse than one that refuses.
import ast  # noqa: PLC0415

try:
    _tree = ast.parse(s)
    compile(s, p, "exec")
except SyntaxError as exc:
    raise SystemExit("refusing to write: the patched tree does not parse (%s at line %s)"
                     % (exc.msg, exc.lineno))

# A parse check only proves the file is a file: a function whose body was swallowed still parses
# and returns None. Call them.
import hmac as _hmac_check  # noqa: PLC0415


def _src_of(_name):
    for _node in _tree.body:
        if isinstance(_node, ast.FunctionDef) and _node.name == _name:
            return ast.get_source_segment(s, _node)
    return None


_parts = [_src_of("_anon_new_sid"), _src_of("_anon_sign"), _src_of("_anon_verify"),
          _src_of("_anon_known"), _src_of("_anon_sid_of")]
if any(_x is None for _x in _parts):
    raise SystemExit("refusing to write: one of the visitor functions is missing from the result")
_g = {"hmac": _hmac_check}
exec("\n\n".join(_parts), _g)
_g["_session_secret"] = lambda: "selfcheck-secret"
_g["_sign"] = lambda _sec, _msg: _hmac_check.new(
    str(_sec).encode(), str(_msg).encode(), "sha256").hexdigest()
_g["_ANON_COOKIE"] = "_selfcheck_visitor"
_g["_anon_msg_count"] = lambda _sid: 1
_g["_kv_get"] = lambda _k: ""
_g["_neon_sql"] = lambda _q, _p: {"rows": []}


class _R:
    def __init__(self, _cookie=None):
        self.cookies = {} if _cookie is None else {"_selfcheck_visitor": _cookie}
        self.state = type("S", (), {})()


_sid = _g["_anon_new_sid"]()
if not isinstance(_sid, str) or not _sid:
    raise SystemExit("refusing to write: _anon_new_sid() returned %r - the insertion ate its body"
                     % (_sid,))
_cookie = _g["_anon_sign"](_sid)
if not isinstance(_cookie, str) or not _cookie or "." not in _cookie:
    raise SystemExit("refusing to write: _anon_sign() returned %r" % (_cookie,))
_back, _state = _g["_anon_verify"](_cookie)
if _back != _sid or _state != "signed":
    raise SystemExit("refusing to write: a signed cookie does not round-trip (%r, %r)"
                     % (_back, _state))
if _g["_anon_sid_of"](_R(_cookie)) != _sid:
    raise SystemExit("refusing to write: _anon_sid_of() did not return the signed id")
_fresh = _g["_anon_sid_of"](_R(None))
if not isinstance(_fresh, str) or not _fresh:
    raise SystemExit("refusing to write: _anon_sid_of() returned %r for a cookie-less request"
                     % (_fresh,))

open(p, "w", encoding="utf-8").write(s)
print("applied " + MARK + " (signed value: " + _value + "; reissue branch added; parses; _anon_new_sid/_anon_sign/_anon_sid_of exercised)")
