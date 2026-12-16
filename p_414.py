"""OMEGA patch 3.5.414 - the preamble's two reads become one round trip.

ANCHORED AGAINST: omega/api.py as served by live 3.5.477, 3,561,153 bytes,
md5 9191b5d7d35e47eb97a94a1ead9ccc66. Count == 1 per anchor, refuses a moved anchor by name,
refuses a second apply. Independent of 410-413: it touches neither the memory view, nor the
personality page, nor the identity resolver.

WHY
A canned turn costs 3.08s of server time, identical to two decimals across three fresh sessions
and across four different answer paths, so the cost is the preamble and not the answer. The
preamble makes exactly two sequential reads before an answer can be chosen:
`_hist_load(_me_sub, _hist_sid)` and `_anon_msg_count(_akey)`. Both are single-row reads from
different tables, so they can be one statement:

    WITH h AS (SELECT v FROM omega_kv WHERE k = $1),
         c AS (SELECT COALESCE(SUM(n),0) AS n FROM omega_anon_messages
               WHERE client_id = $2 AND day = $3::date)
    SELECT (SELECT v FROM h) AS hist, (SELECT n FROM c) AS n

That always returns exactly one row: an empty history is a NULL, a visitor with no messages is a
0, and neither turns into a failed turn. The count is stashed on the request for the allowance
block three hundred lines later, which falls back to `_anon_msg_count` when the stash is absent
or belongs to a different key - so a turn that never ran the history read behaves exactly as it
does today.

WHAT CHANGES (four edits)
1. `_preamble_read(hk, akey, day)` runs the statement and returns (history_raw, count), or None
   when it could not run, so every caller keeps a fallback.
2. `_pre_count(request, akey)` returns the stashed count only when the key matches, and otherwise
   makes the single read it made before.
3. `_hist_load` takes an optional `raw`, so the batched value is parsed by the same function that
   parses it today; every other caller is unchanged.
4. The history site runs the batch and stashes (count, key); the allowance site calls `_pre_count`.

WHAT IT DOES NOT DO
It adds no query and removes none of the writes. It does not run on a turn that already carries
history from the browser: that turn skips the history read, so it also skips the batch and keeps
the single allowance read. It changes no result shape: `history` is the same list, `_dur` the same
int.

TESTS  python3 app_preamble_batch_414.py --test
"""

import ast
import hashlib
import json
import os
import py_compile
import shutil
import sys
import tempfile

OMEGA_PATCH_VERSION = "3.5.414"
ANCHOR_VERSION = "3.5.477"
ANCHOR_MD5 = "9191b5d7"


class PatchRefused(RuntimeError):
    """An anchor moved or is missing. Refusing is the correct behaviour, not a failure."""


class AlreadyApplied(RuntimeError):
    """The patch is already in this tree."""


_HELPER = '''def _preamble_read(hk, akey, day):
    """3.5.414: the history row and the allowance count in one round trip.

    The two reads sat three hundred lines apart on the turn path and cost a full round trip
    each. One statement with two CTEs returns both, and returns exactly one row even when
    either side has nothing: an empty history is NULL, a visitor with no messages is 0, and
    neither becomes a failed turn.

    Returns (history_raw, count), or None when the statement could not run, so every caller
    keeps the single reads it used before.
    """
    if not str(hk or "").strip():
        return None
    try:
        if not _tool_ddl():
            return None
        r = _neon_sql(
            "WITH h AS (SELECT v FROM omega_kv WHERE k = $1), "
            "c AS (SELECT COALESCE(SUM(n),0) AS n FROM omega_anon_messages "
            "WHERE client_id = $2 AND day = $3::date) "
            "SELECT (SELECT v FROM h) AS hist, (SELECT n FROM c) AS n",
            [str(hk)[:200], str(akey or "")[:120], str(day)])
    except Exception:  # noqa: BLE001 - the batch never breaks a turn
        _guard_err("_preamble_read")
        return None
    if r is None:
        return None
    rows = r.get("rows") or []
    if not rows:
        return None
    row = rows[0] or {}
    try:
        _n = row.get("n")
        cnt = int(_n) if _n is not None else 0
    except Exception:  # noqa: BLE001 - an unreadable count falls back to the single read
        return None
    return (str(row.get("hist") or ""), cnt)


def _pre_count(request, akey) -> int:
    """3.5.414: the count from the batched read, or a single read when there is none."""
    try:
        pp = (request.scope or {}).get("omega_pre_count")
    except Exception:  # noqa: BLE001
        pp = None
    if isinstance(pp, tuple) and len(pp) == 2 and str(pp[1]) == str(akey):
        try:
            return int(pp[0])
        except Exception:  # noqa: BLE001
            pass
    return _anon_msg_count(akey)


'''

_EDITS = [
    # 1. the batch and its reader, above the history loader
    ("preamble-helpers",
     'def _hist_load(sub: str, sid: str = "") -> list:\n',
     _HELPER + 'def _hist_load(sub: str, sid: str = "", raw=None) -> list:\n'),

    # 2. the loader accepts a value it did not fetch
    ("hist-load-raw",
     '    _hk_l = _hist_key(sub, sid)\n'
     '    try:\n'
     '        raw = _kv_get(_hk_l)\n',
     '    _hk_l = _hist_key(sub, sid)\n'
     '    try:\n'
     '        # 3.5.414: the batched read may already hold this value; only fetch when it does\n'
     '        # not, so the two callers share one parser and one shape.\n'
     '        if raw is None:\n'
     '            raw = _kv_get(_hk_l)\n'),

    # 3. the history site batches and stashes the count
    ("hist-site-batch",
     '            history = _hist_load(_me_sub, _hist_sid)\n',
     '            # 3.5.414: one round trip for the history row and the allowance count. The\n'
     '            # count is stashed for the allowance block below, which falls back to its own\n'
     '            # read when this turn never reached here.\n'
     '            _sid_anon0 = str(_vsid or "").strip()[:120]\n'
     '            _akey0 = ("s:" + _sid_anon0) if _sid_anon0 else "ip:" + str(ip)\n'
     '            _pre = _preamble_read(_hist_key(_me_sub, _hist_sid), _akey0, _tool_day())\n'
     '            if _pre is not None:\n'
     '                request.scope["omega_pre_count"] = (int(_pre[1]), _akey0)\n'
     '                history = _hist_load(_me_sub, _hist_sid, raw=_pre[0])\n'
     '            else:\n'
     '                history = _hist_load(_me_sub, _hist_sid)\n'),

    # 4. the allowance site prefers the stash
    ("allowance-site",
     '                _dur = _anon_msg_count(_akey)\n',
     '                # 3.5.414: the count already came back with the history read; the single\n'
     '                # read only runs when that batch did not happen for this key.\n'
     '                _dur = _pre_count(request, _akey)\n'),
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
    def __init__(self):
        self.scope = {}
        self.state = type("S", (), {})()


def run_tests(patched: str, orig: str) -> int:
    checks = []
    failures = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    tmpdir = tempfile.mkdtemp(prefix="omega414-")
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
    moved = orig.replace('def _hist_load(sub: str, sid: str = "") -> list:\n',
                         'def _hist_load(sub: str, sid: str = "", x=None) -> list:\n', 1)
    try:
        apply_patch(moved)
        check("refuses a moved anchor", False, "it applied anyway")
    except PatchRefused as exc:
        check("refuses a moved anchor", "preamble-helpers" in str(exc), str(exc)[:100])

    # the batched read itself
    def batch(rows, ddl=True, raises=False):
        calls = []

        def sql(q, params=None):
            calls.append((q, params))
            if raises:
                raise RuntimeError("down")
            return {"rows": rows}
        ns = _ex(patched, {"_preamble_read"},
                 {"_neon_sql": sql, "_tool_ddl": lambda: ddl, "_guard_err": lambda *a: None})
        return ns["_preamble_read"]("hist:k", "s:abc", "2026-12-16"), calls

    out, calls = batch([{"hist": '[{"role":"me","text":"hi"}]', "n": 4}])
    check("returns both values", out == ('[{"role":"me","text":"hi"}]', 4), str(out))
    check("one statement, one call", len(calls) == 1, str(len(calls)))
    check("the statement reads both tables",
          "omega_kv" in calls[0][0] and "omega_anon_messages" in calls[0][0])
    check("it is a single WITH statement", calls[0][0].strip().startswith("WITH h AS"))

    out, _ = batch([{"hist": None, "n": None}])
    check("an empty history is a value, not a failure", out == ("", 0), str(out))
    out, _ = batch([{"hist": "x", "n": "7"}])
    check("a string count parses", out == ("x", 7), str(out))
    out, _ = batch(None, ddl=False)
    check("no ddl means fall back", out is None)
    out, _ = batch([], ddl=True)
    check("no rows means fall back", out is None)
    out, _ = batch([], raises=True)
    check("an exception means fall back", out is None)
    ns = _ex(patched, {"_preamble_read"},
             {"_neon_sql": lambda q, p=None: {"rows": [{"hist": "", "n": 0}]},
              "_tool_ddl": lambda: True, "_guard_err": lambda *a: None})
    check("an empty key never queries", ns["_preamble_read"]("", "s:a", "2026-12-16") is None)

    # the loader parses a value it did not fetch, and never calls the store
    def load(raw):
        def boom(_k):
            raise AssertionError("_kv_get must not run when raw is given")
        ns = _ex(patched, {"_hist_load"},
                 {"_kv_get": boom, "_hist_key": lambda s, d: "hist:" + str(s),
                  "_guard_err": lambda *a: None, "_sd_hist": lambda *a: None,
                  "_HIST_CHARS": 4000, "_HIST_TURNS": 20, "json": json,
                  "logging": __import__("logging")})
        return ns["_hist_load"]("v:1", "sid1", raw=raw)

    got = load(json.dumps([{"role": "me", "text": "hello"}, {"role": "ai", "text": "hi"}]))
    check("the loader parses the batched value", len(got) == 2, str(got)[:80])
    check("an empty batched value is empty history", load("") == [])

    # the count reader prefers the stash and falls back on a mismatch
    def count(scope):
        calls = []
        ns = _ex(patched, {"_pre_count"},
                 {"_anon_msg_count": lambda k: (calls.append(k) or 9)})
        r = _Req()
        r.scope = dict(scope)
        return ns["_pre_count"](r, "s:abc"), calls

    v, calls = count({"omega_pre_count": (5, "s:abc")})
    check("the stash wins when the key matches", v == 5 and not calls, str((v, calls)))
    v, calls = count({"omega_pre_count": (5, "s:other")})
    check("a different key falls back", v == 9 and calls == ["s:abc"], str((v, calls)))
    v, calls = count({})
    check("no stash falls back", v == 9 and calls == ["s:abc"])
    v, calls = count({"omega_pre_count": "junk"})
    check("a malformed stash falls back", v == 9 and calls == ["s:abc"])

    # the turn path: nothing added for a turn that already has history
    check("the batch only runs in the history branch",
          patched.count("_preamble_read(") == 2)  # the def and the one call site
    check("the allowance site calls the reader",
          "_dur = _pre_count(request, _akey)" in patched)
    check("no bare _anon_msg_count left at that site",
          "_dur = _anon_msg_count(_akey)" not in patched)

    _orig_lines = set(orig.splitlines())
    diff_lines = [ln for ln in patched.splitlines() if ln not in _orig_lines]
    for name in ("_quota_set", "_tier_of", "_is_owner_email", "_owner_ok", "set_cookie",
                 "TIERS", "SERVICE_CATALOG", "_mem_save", "_run_budgeted"):
        check("does not touch " + name, not any(name in ln for ln in diff_lines))
    check("adds no INSERT or UPDATE",
          not any(("INSERT" in ln or "UPDATE " in ln) for ln in diff_lines))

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
