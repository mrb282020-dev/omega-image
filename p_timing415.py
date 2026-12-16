"""OMEGA patch 3.5.415 - four timestamps per turn, in a log line behind a flag.

ANCHORED AGAINST: omega/api.py as served by live 3.5.477, 3,561,153 bytes,
md5 9191b5d7d35e47eb97a94a1ead9ccc66. Count == 1 per anchor, refuses a moved anchor by name,
refuses a second apply.

WHY
A fresh visitor's first turn costs about 2.2s more than the same session's second turn, on four
different answer paths, and the store reads are not the cause: a turn that skips the history read
entirely costs the same as one that takes it (3.00/3.00/3.45 against 3.02/3.01/3.00). So the cost
is somewhere in the request path and inference has run out. Four timestamps name the boundary
instead of guessing at it.

WHAT CHANGES (five edits)
1. `_t_mark` and `_t_line`, both no-ops unless `OMEGA_TIMING` is on. Off is the default and the
   flag is read once at import.
2. The turn's entry is marked in `_webchat_impl`, together with whether the request arrived with
   no visitor cookie - the variable under suspicion.
3. The handler's return is marked in the same wrapper, so "answer chosen" is the end of the work
   and not the end of serialisation.
4. Identity resolution is marked where the visitor id is settled, with the identity class
   (anonymous, signed-in, owner) and the first eight hex characters of a hash of the id.
5. The response leaving the middleware is marked, and one line is logged for `/api/webchat` only.

The line looks like:

    turn-timing total=5320ms in_id=210ms id_answer=4890ms answer_out=220ms class=anonymous
    visit=first id8=3f9c1a7b

No message text, no address, no cookie, no id beyond eight characters of a hash. Nothing is
written anywhere but the log.

WHAT IT DOES NOT DO
No new query, no response header, no behaviour change: with the flag off, the two functions
return before touching anything and the marks are not taken. The timing marks live on
`request.scope` and disappear with the request.

TESTS  python3 app_turn_timing_415.py --test
"""

import ast
import hashlib
import os
import py_compile
import shutil
import sys
import tempfile

OMEGA_PATCH_VERSION = "3.5.415"
ANCHOR_VERSION = "3.5.477"
ANCHOR_MD5 = "9191b5d7"


class PatchRefused(RuntimeError):
    """An anchor moved or is missing. Refusing is the correct behaviour, not a failure."""


class AlreadyApplied(RuntimeError):
    """The patch is already in this tree."""


_HELPER = '''_T_ON = str(_osx.environ.get("OMEGA_TIMING", "")).strip().lower() in ("1", "true", "on", "yes")


def _t_mark(request, name) -> None:
    """3.5.415: one timestamp on this request, when OMEGA_TIMING is on and never otherwise."""
    if not _T_ON:
        return
    try:
        request.scope.setdefault("omega_t", {})[str(name)] = _time.time()
    except Exception:  # noqa: BLE001 - a timing mark never costs a turn
        pass


def _t_line(request) -> str:
    """The four marks as one log line: total, the three gaps, the identity class, the visit.

    Nothing here identifies a person: the class is a word, the visit is first or returning, and
    the id is eight hex characters of a hash. No message text is read at all.
    """
    if not _T_ON:
        return ""
    try:
        t = dict((request.scope or {}).get("omega_t") or {})
    except Exception:  # noqa: BLE001
        return ""
    base = t.get("in")
    if not base:
        return ""
    try:
        def _gap(a, b):
            if not t.get(a) or not t.get(b):
                return -1
            return int(round((float(t[b]) - float(t[a])) * 1000.0))
        _total = _gap("in", "out")
        _in_id = _gap("in", "id")
        _id_ans = _gap("id", "answer")
        _ans_out = _gap("answer", "out")
        _cls = str((request.scope or {}).get("omega_t_cls") or "?")
        _fv = "first" if (request.scope or {}).get("omega_t_first") else "returning"
        _h = str((request.scope or {}).get("omega_t_id8") or "")
        return ("turn-timing total=%dms in_id=%dms id_answer=%dms answer_out=%dms "
                "class=%s visit=%s id8=%s" % (_total, _in_id, _id_ans, _ans_out, _cls, _fv, _h))
    except Exception:  # noqa: BLE001 - a timing line never fails a turn
        return ""


'''

_EDITS = [
    # 1. the helpers, beside the other diagnostics
    ("timing-helpers",
     'def _stage(name: str) -> None:\n',
     _HELPER + 'def _stage(name: str) -> None:\n'),

    # 2. the turn's entry, and whether this visitor arrived with no cookie
    ("timing-entry",
     '    _msg = ""\n'
     '    _hist = []\n'
     '    try:\n'
     '        _raw = await request.body()\n',
     '    # 3.5.415: the turn starts here. The visit flag is read before anything mints an id,\n'
     '    # because "arrived with no cookie" is the variable under suspicion.\n'
     '    try:\n'
     '        if _T_ON:\n'
     '            _t_mark(request, "in")\n'
     '            request.scope["omega_t_first"] = not bool(request.cookies.get(_ANON_COOKIE))\n'
     '    except Exception:  # noqa: BLE001 - timing never costs a turn\n'
     '        pass\n'
     '    _msg = ""\n'
     '    _hist = []\n'
     '    try:\n'
     '        _raw = await request.body()\n'),

    # 3. the handler returned: the work is done, the bytes are not yet out
    ("timing-answer",
     '    res = await _webchat_impl_inner(request)\n',
     '    res = await _webchat_impl_inner(request)\n'
     '    _t_mark(request, "answer")  # 3.5.415: the work is done here, not at serialisation\n'),

    # 4. identity resolved, with the class and a short hash
    ("timing-identity",
     '    except Exception:  # noqa: BLE001 - a missing id must never fail a turn\n'
     '        _guard_err("webchat:visitor_id")\n',
     '    except Exception:  # noqa: BLE001 - a missing id must never fail a turn\n'
     '        _guard_err("webchat:visitor_id")\n'
     '    # 3.5.415: identity is settled here. The class is a word and the id is a short hash;\n'
     '    # nothing that identifies the person reaches the log.\n'
     '    if _T_ON:\n'
     '        try:\n'
     '            _t_mark(request, "id")\n'
     '            _tc = "anonymous" if _anon else "signed-in"\n'
     '            if not _anon:\n'
     '                try:\n'
     '                    if _is_owner_email(str((_read_session(request) or {}).get("email") or "")):\n'
     '                        _tc = "owner"\n'
     '                except Exception:  # noqa: BLE001 - an unreadable session is not the owner\n'
     '                    pass\n'
     '            request.scope["omega_t_cls"] = _tc\n'
     '            request.scope["omega_t_id8"] = hashlib.sha256(\n'
     '                str(_vsid or "").encode("utf-8")).hexdigest()[:8]\n'
     '        except Exception:  # noqa: BLE001 - timing never costs a turn\n'
     '            pass\n'),

    # 5. the response leaving the middleware, one line, chat only
    ("timing-out",
     '    except _BodyTooLarge:\n'
     '        return JSONResponse(\n'
     '            {"error": "too_large", "max_bytes": request.scope.get("omega_body_cap", _BODY_MAX_BYTES)},\n'
     '            status_code=413, headers={"cache-control": "no-store"})\n',
     '    except _BodyTooLarge:\n'
     '        return JSONResponse(\n'
     '            {"error": "too_large", "max_bytes": request.scope.get("omega_body_cap", _BODY_MAX_BYTES)},\n'
     '            status_code=413, headers={"cache-control": "no-store"})\n'
     '    # 3.5.415: the response is leaving. One line for the chat, nothing for anything else.\n'
     '    try:\n'
     '        if _T_ON and str(request.url.path or "") == "/api/webchat":\n'
     '            _t_mark(request, "out")\n'
     '            _tl = _t_line(request)\n'
     '            if _tl:\n'
     '                logging.getLogger("omega.timing").info("%s", _tl)\n'
     '    except Exception:  # noqa: BLE001 - a timing line never fails a response\n'
     '        pass\n'),
]


def apply_patch(text: str) -> str:
    if all(new in text for _, _, new in _EDITS):
        raise AlreadyApplied("every edit is already present; nothing to do")
    missing = [name for name, old, _ in _EDITS if text.count(old) != 1]
    if missing:
        raise PatchRefused(
            "anchor moved or ambiguous (count != 1) for: " + ", ".join(missing))
    out = text
    for _, old, new in _EDITS:
        out = out.replace(old, new, 1)
    left = [name for name, _, new in _EDITS if new not in out]
    if left:
        raise PatchRefused("edit did not land: " + ", ".join(left))
    return out


def _ex(txt, names, ns=None):
    ns = dict(ns or {})
    tree = ast.parse(txt)
    keep = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            keep.append(node)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in names:
                    keep.append(node)
    exec(compile(ast.Module(body=keep, type_ignores=[]), "<extract>", "exec"), ns)  # noqa: S102
    return ns


class _Req:
    def __init__(self, cookies=None):
        self.cookies = cookies or {}
        self.scope = {}
        self.state = type("S", (), {})()


class _Clock:
    """A clock the test moves by hand."""

    def __init__(self):
        self.t = 1000.0

    def time(self):
        return self.t


def run_tests(patched: str, orig: str) -> int:
    checks = []
    failures = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    tmpdir = tempfile.mkdtemp(prefix="omega415-")
    p = os.path.join(tmpdir, "api_patched.py")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(patched)
    try:
        py_compile.compile(p, doraise=True)
        check("py_compile", True)
    except Exception as exc:  # noqa: BLE001
        check("py_compile", False, repr(exc))
    shutil.rmtree(tmpdir, ignore_errors=True)

    try:
        apply_patch(patched)
        check("refuses a second apply", False, "applied twice")
    except AlreadyApplied:
        check("refuses a second apply", True)
    except Exception as exc:  # noqa: BLE001
        check("refuses a second apply", False, repr(exc))
    moved = orig.replace('def _stage(name: str) -> None:\n',
                         'def _stage(name: str, extra=None) -> None:\n', 1)
    try:
        apply_patch(moved)
        check("refuses a moved anchor", False, "it applied anyway")
    except PatchRefused as exc:
        check("refuses a moved anchor", "timing-helpers" in str(exc), str(exc)[:100])

    clock = _Clock()
    # _T_ON is passed in rather than extracted: the source's own assignment would overwrite it
    # with whatever the environment says, which is what the flag test checks separately.
    ns = _ex(patched, {"_t_mark", "_t_line"},
             {"_osx": __import__("os"), "_time": clock, "_T_ON": True})
    mark, line = ns["_t_mark"], ns["_t_line"]

    r = _Req()
    check("no marks means no line", line(r) == "")
    mark(r, "in")
    clock.t += 0.210
    r.scope["omega_t_cls"] = "anonymous"
    r.scope["omega_t_first"] = True
    r.scope["omega_t_id8"] = "3f9c1a7b"
    mark(r, "id")
    clock.t += 4.890
    mark(r, "answer")
    clock.t += 0.220
    mark(r, "out")
    out = line(r)
    check("the line carries the total", "total=5320ms" in out, out)
    check("the line splits the three boundaries",
          "in_id=210ms" in out and "id_answer=4890ms" in out and "answer_out=220ms" in out, out)
    check("the class and the visit are in the line",
          "class=anonymous" in out and "visit=first" in out, out)
    check("only eight hex characters of the id", "id8=3f9c1a7b" in out and "id8=3f9c1a7b0" not in out)
    check("no message text can appear",
          "message" not in out and "msg" not in out and " answer=" not in out, out)

    r2 = _Req()
    mark(r2, "in")
    check("a missing boundary does not crash the line", "-1ms" in line(r2) or line(r2) != "")

    # the flag really is a flag
    off = _ex(patched, {"_t_mark", "_t_line"},
              {"_osx": __import__("os"), "_time": clock, "_T_ON": False})
    r3 = _Req()
    off["_t_mark"](r3, "in")
    check("with the flag off nothing is marked", not (r3.scope.get("omega_t") or {}))
    check("with the flag off no line is produced", off["_t_line"](r3) == "")

    # the flag's own parsing
    import re as _re
    src_flag = [ln for ln in patched.splitlines() if ln.startswith("_T_ON =")][0]
    check("the flag accepts the usual words",
          all(w in src_flag for w in ('"1"', '"true"', '"on"', '"yes"')))
    check("the flag defaults to off", 'environ.get("OMEGA_TIMING", "")' in src_flag)

    # nothing else moved
    _orig_lines = set(orig.splitlines())
    diff_lines = [ln for ln in patched.splitlines() if ln not in _orig_lines]
    for name in ("_neon_sql", "INSERT", "UPDATE ", "_quota_set", "_tier_of",
                 "_is_owner_email", "set_cookie", "TIERS", "SERVICE_CATALOG"):
        if name == "_is_owner_email":
            # the class line reads it; that is the point of the class
            continue
        check("adds no " + name.strip(), not any(name in ln for ln in diff_lines))
    check("logs only for the chat path",
          '== "/api/webchat"' in patched and "_t_line(request)" in patched)
    check("no response header is set by this patch",
          not any("headers[" in ln and "_t_" in ln for ln in diff_lines))

    width = max(len(n) for n, _, _ in checks)
    for name, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + name.ljust(width) + ("  " + detail if detail and not ok else ""))
    print("\n%d checks, FAILURES %s" % (len(checks), "none" if not failures else ", ".join(failures)))
    return 0 if not failures else 1


def main(argv):
    path = None
    do_test = "--test" in argv
    for i, a in enumerate(argv):
        if a == "--apply" and i + 1 < len(argv):
            path = argv[i + 1]
    path = path or "omega/api.py"
    if not os.path.exists(path):
        print("no such file: %s" % path)
        return 2
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    ver = ""
    for line in src.splitlines():
        if line.startswith("VERSION"):
            ver = line.strip()
            break
    print("target %s  %d bytes  md5 %s  %s" % (path, len(src.encode("utf-8")), md5, ver))
    if ANCHOR_MD5 not in md5:
        print("note: not the tree this patch was anchored against (%s...); anchors decide."
              % ANCHOR_MD5)
    try:
        patched = apply_patch(src)
    except AlreadyApplied as exc:
        print("already applied: %s" % exc)
        return 3
    except PatchRefused as exc:
        print("REFUSED: %s" % exc)
        return 4
    if do_test:
        return run_tests(patched, src)
    shutil.copyfile(path, path + ".pre-" + OMEGA_PATCH_VERSION)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(patched)
    print("applied %s: %d -> %d bytes (backup %s)"
          % (OMEGA_PATCH_VERSION, len(src.encode("utf-8")), len(patched.encode("utf-8")),
             path + ".pre-" + OMEGA_PATCH_VERSION))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
