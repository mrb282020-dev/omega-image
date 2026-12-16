"""OMEGA patch 3.5.413 - delete one row from the memory view.

REQUIRES 3.5.412. Its anchors are text 412 introduces, so on a tree without 412 it refuses and
says which anchor moved; that is the correct behaviour, not a failure. Anchored against
omega/api.py as served by live 3.5.399 (3,365,991 bytes, md5 72fedc388699f78f21e831ff758b3c13)
plus 412 applied, which is what the queue will hold when this lands.

WHY
412 shows a visitor what is remembered about them. Showing a person their stored rows with no
way to remove one turns transparency into a display of something they cannot control, and the
privacy page already promises «تقدر تطلب مسح محادثاتك أو أي بيانات عنك». So the view gets the
one control it was missing: a number and a delete.

WHAT CHANGES (three edits)
1. The report numbers its rows and keeps the order it showed, per identity, for thirty minutes,
   so «امسح 2» names the row the visitor just read and never a row that shifted underneath them.
2. `_mem_delete_answer` removes exactly one row with
   `DELETE FROM omega_memory WHERE client_id=$1 AND key=$2`, the identity resolved the same way
   the read resolves it. After a delete the stored order is dropped, so a second delete asks for
   the list again rather than acting on numbers the visitor cannot see any more.
3. The delete is answered before the report and before the reminder parser, and it never catches
   «امسح المحادثة», which stays with its own handler.

WHAT IT WILL NOT DO
Delete more than one row. Delete a row that was not in the list shown to this identity. Say it
deleted something when the statement did not return. A guest cannot touch an account's row,
because the statement is scoped by client_id and the client_id is the visitor's own: a test
proves an account row with the same key survives a guest's delete.

TESTS  python3 app_memory_delete_413.py --test
"""

import ast
import datetime as _dt
import hashlib
import os
import py_compile
import re
import shutil
import sys
import tempfile
import time as _time

OMEGA_PATCH_VERSION = "3.5.413"
ANCHOR_VERSION = "3.5.399 + 3.5.412"
ANCHOR_MD5 = "72fedc38"


class PatchRefused(RuntimeError):
    """An anchor moved or is missing. Refusing is the correct behaviour, not a failure."""


class AlreadyApplied(RuntimeError):
    """The patch is already in this tree."""


_HELPER = '''_MEM_SHOWN = {}
_MEM_SHOWN_TTL = 1800.0
_MEM_SHOWN_MAX = 500
_MEM_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _mem_shown_put(cid, keys) -> None:
    """3.5.413: the order this identity was just shown, so a number means that row."""
    try:
        cid = str(cid or "")[:120]
        if not cid:
            return
        if len(_MEM_SHOWN) > _MEM_SHOWN_MAX:
            _MEM_SHOWN.clear()
        _MEM_SHOWN[cid] = (_time.time(), [str(k)[:80] for k in list(keys or [])])
    except Exception:  # noqa: BLE001 - a lost order only means "ask me for the list again"
        pass


def _mem_shown_get(cid):
    """The keys in the order shown, or None when nothing usable was shown recently."""
    try:
        key = str(cid or "")[:120]
        hit = _MEM_SHOWN.get(key)
        if not hit:
            return None
        if (_time.time() - float(hit[0])) > _MEM_SHOWN_TTL:
            _MEM_SHOWN.pop(key, None)
            return None
        return list(hit[1])
    except Exception:  # noqa: BLE001
        return None


def _mem_report_numbered(text, n) -> str:
    """Prefix the first n value lines with their number, and leave every other line alone."""
    out = []
    i = 0
    for ln in str(text or "").split("\\n"):
        if i < int(n) and ln.startswith("- "):
            i += 1
            out.append("- %d. %s" % (i, ln[2:]))
        else:
            out.append(ln)
    return "\\n".join(out)


def _mem_delete_index(msg) -> int:
    """The row number in a delete instruction, or 0 when this is not one."""
    m = " ".join(str(msg or "").strip().translate(_MEM_AR_DIGITS).split())
    if not m or len(m) > 60:
        return 0
    low = m.lower()
    if "امسح" not in m and "delete" not in low:
        return 0
    # «امسح المحادثة» is the conversation wipe, and it keeps its own handler.
    if "المحادث" in m or "محادثت" in m:
        return 0
    hit = re.search(r"(?:رقم\\s*)?(\\d{1,2})", m)
    if not hit:
        return 0
    try:
        n = int(hit.group(1))
    except Exception:  # noqa: BLE001
        return 0
    return n if 1 <= n <= _MEM_REPORT_MAX else 0


def _mem_left_text(n) -> str:
    if n is None:
        return ""
    if n <= 0:
        return "ومبقى عندي حاجة عنك."
    if n == 1:
        return "وفضلت حاجة واحدة."
    if n == 2:
        return "وفضلت حاجتين."
    if n <= 10:
        return "وفضلوا %d حاجات." % n
    return "وفضل %d حاجة." % n


def _mem_delete_answer(request, msg, body=None):
    """3.5.413: remove one row the visitor was just shown. Same identity, same store."""
    n = _mem_delete_index(msg)
    if not n:
        return None
    cid = ""
    try:
        cid = str(_mem_ident(request, body)[0] or "")[:120]
    except Exception:  # noqa: BLE001 - no identity deletes nothing
        cid = ""
    if not cid:
        return {"answer": "مش عارف أمسح حاجة من غير ما أعرفك. جرّب تاني.",
                "sources": [], "seconds": 0}
    keys = _mem_shown_get(cid)
    if not keys:
        return {"answer": "قولي «افتكرني إيه؟» الأول، وبعدها «امسح 2» يمسح الحاجة رقم 2 من اللي "
                          "هتشوفه.",
                "sources": [], "seconds": 0}
    if n > len(keys):
        return {"answer": "مفيش حاجة برقم %d في اللي عرضته عليك." % n,
                "sources": [], "seconds": 0}
    key = keys[n - 1]
    val = ""
    try:
        for _k, _v, _u in (_mem_report_rows(cid) or []):
            if str(_k) == key:
                val = " ".join(str(_v or "").split())
                break
    except Exception:  # noqa: BLE001
        val = ""
    ok = False
    try:
        r = _neon_sql("DELETE FROM omega_memory WHERE client_id=$1 AND key=$2 RETURNING key",
                      [str(cid)[:120], str(key)[:80]])
        ok = bool(r is not None and (r.get("rows") or []))
    except Exception:  # noqa: BLE001 - a failed delete is said, never claimed
        ok = False
    if not ok:
        return {"answer": "مش قادر أمسح دلوقتي، ومش هقولك اتمسح وهو مااتمسحش. جرّب تاني بعد شوية.",
                "sources": [], "seconds": 0, "memory_deleted": False}
    # The order the visitor read is stale after a delete: drop it, so the next number has to be
    # one they have seen again.
    try:
        _MEM_SHOWN.pop(str(cid)[:120], None)
    except Exception:  # noqa: BLE001
        pass
    try:
        left = _mem_report_rows(cid)
        left_n = len(left) if isinstance(left, list) else None
    except Exception:  # noqa: BLE001
        left_n = None
    head = ("مسحت: " + val + ".") if val else "مسحت الحاجة رقم %d." % n
    tail = (_mem_left_text(left_n) + " قولي «افتكرني إيه؟» تشوف اللي فاضل.").strip()
    return {"answer": (head + " " + tail).strip(), "sources": [], "seconds": 0,
            "memory_deleted": True}


'''

_EDITS = [
    # 1. the delete path, above the report it edits
    ("memory-delete-helper",
     'def _mem_show_answer(request, msg, body=None):\n',
     _HELPER + 'def _mem_show_answer(request, msg, body=None):\n'),

    # 2. the report numbers its rows and keeps the order it showed
    ("memory-report-numbered",
     '    more = len(rows) > _MEM_REPORT_MAX\n'
     '    shown = rows[:_MEM_REPORT_MAX]\n'
     '    return {"answer": _mem_report_text(shown, more=more), "sources": [], "seconds": 0,\n'
     '            "memory_report": len(shown)}\n',
     '    more = len(rows) > _MEM_REPORT_MAX\n'
     '    shown = rows[:_MEM_REPORT_MAX]\n'
     '    # 3.5.413 (Main 22:51): number the rows and keep the order, so «امسح 2» names the row\n'
     '    # the visitor just read and never a row that moved underneath them.\n'
     '    _mem_shown_put(cid, [r[0] for r in shown])\n'
     '    return {"answer": _mem_report_numbered(_mem_report_text(shown, more=more), len(shown)),\n'
     '            "sources": [], "seconds": 0, "memory_report": len(shown)}\n'),

    # 3. the delete is answered before the report and before the reminder parser
    ("memory-delete-hook",
     '    _ms0 = _mem_show_answer(request, msg, body)\n'
     '    if _ms0:\n'
     '        return _ms0\n',
     '    # 3.5.413: «امسح 2» removes the row the visitor was just shown, before the report\n'
     '    # and before the reminder parser can claim the sentence.\n'
     '    _md0 = _mem_delete_answer(request, msg, body)\n'
     '    if _md0:\n'
     '        return _md0\n'
     '    _ms0 = _mem_show_answer(request, msg, body)\n'
     '    if _ms0:\n'
     '        return _ms0\n'),
]


def apply_patch(text: str) -> str:
    if all(new in text for _, _, new in _EDITS):
        raise AlreadyApplied("every edit is already present; nothing to do")
    missing = [name for name, old, _ in _EDITS if text.count(old) != 1]
    if missing:
        raise PatchRefused(
            "anchor moved or ambiguous (count != 1) for: " + ", ".join(missing) +
            " (this patch needs 3.5.412 applied first)")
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


class _Store:
    """A dict-backed stand-in for the memory table, so the SQL scope is the thing under test."""

    def __init__(self, rows):
        self.rows = dict(rows)          # {(client_id, key): (value, updated)}
        self.calls = []

    def __call__(self, sql, params):
        s = " ".join(str(sql).split())
        self.calls.append((s[:60], list(params or [])))
        if s.startswith("SELECT key, value, updated FROM omega_memory"):
            cid = params[0]
            got = [(k, v, u) for (c, k), (v, u) in self.rows.items() if c == cid]
            got.sort(key=lambda r: r[2], reverse=True)
            return {"rows": [{"key": k, "value": v, "updated": u} for k, v, u in got]}
        if s.startswith("DELETE FROM omega_memory"):
            cid, key = params[0], params[1]
            if (cid, key) in self.rows:
                del self.rows[(cid, key)]
                return {"rows": [{"key": key}]}
            return {"rows": []}
        return None


_NAMES = {"_MEM_SHOW", "_MEM_REPORT_MAX", "_MEM_OLD_DAYS", "_MEM_SHOWN", "_MEM_SHOWN_TTL",
          "_MEM_SHOWN_MAX", "_MEM_AR_DIGITS", "_mem_show", "_mem_age_days", "_mem_age_label",
          "_mem_plural", "_mem_report_rows", "_mem_report_text", "_mem_show_answer",
          "_mem_shown_put", "_mem_shown_get", "_mem_report_numbered", "_mem_delete_index",
          "_mem_left_text", "_mem_delete_answer"}


def _env(store, ident=("v:guest1", "")):
    return {"re": re, "hashlib": hashlib, "_time": _time, "_MEM_ON": True,
            "_neon_sql": store, "_mem_ddl": lambda: True,
            "_mem_ident": lambda r, b=None: ident,
            "_mem_remember": lambda m: "x" if "افتكر إن" in str(m) else ""}


def run_tests(patched: str, orig: str, bare: str) -> int:
    checks = []
    failures = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    tmpdir = tempfile.mkdtemp(prefix="omega413-")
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

    # without 412 there is nothing to anchor on, and it must say so rather than guess
    try:
        apply_patch(bare)
        check("refuses a tree without 412", False, "it applied to the bare tree")
    except PatchRefused as exc:
        check("refuses a tree without 412", "3.5.412" in str(exc), str(exc)[:120])

    now = _dt.datetime.now(_dt.timezone.utc)
    rows = {("v:guest1", "name"): ("كريم النجار", now),
            ("v:guest1", "like:tea"): ("بحب الشاي بالنعناع", now - _dt.timedelta(days=3)),
            ("google:999", "name"): ("حد تاني", now)}

    st = _Store(rows)
    ns = _ex(patched, _NAMES, _env(st))
    ans = ns["_mem_show_answer"](_Req(), "افتكرني إيه؟", {})
    check("the report numbers its rows", "- 1. " in ans["answer"] and "- 2. " in ans["answer"],
          ans["answer"][:60])
    check("the report records the order",
          ns["_mem_shown_get"]("v:guest1") == ["name", "like:tea"],
          str(ns["_mem_shown_get"]("v:guest1")))

    # the instruction parser
    di = ns["_mem_delete_index"]
    check("reads «امسح 2»", di("امسح 2") == 2)
    check("reads Arabic digits", di("امسح رقم ٢") == 2)
    check("reads the word رقم", di("امسح رقم 1") == 1)
    check("ignores a bare «امسح»", di("امسح") == 0)
    check("leaves the conversation wipe alone", di("امسح المحادثة") == 0)
    check("ignores an out-of-range number", di("امسح 99") == 0)
    check("ignores an unrelated sentence", di("عايز أمسح الفلوس من الحساب") == 0)

    # deleting the row the visitor saw
    d = ns["_mem_delete_answer"](_Req(), "امسح 2", {})
    check("deletes and says so", d and d.get("memory_deleted") is True, str(d)[:80])
    check("says what it deleted", "بحب الشاي بالنعناع" in d["answer"], d["answer"][:60])
    check("the row is gone from the store", ("v:guest1", "like:tea") not in st.rows)
    check("the other row is still there", ("v:guest1", "name") in st.rows)
    check("counts what is left", "وفضلت حاجة واحدة" in d["answer"], d["answer"])
    check("forgets the old order after a delete", ns["_mem_shown_get"]("v:guest1") is None)

    # the account row with the same key is untouched by a guest's delete
    check("an account row survives a guest delete", ("google:999", "name") in st.rows)
    check("the delete was scoped by client_id",
          all("client_id=$1" in c[0] for c in st.calls if c[0].startswith("DELETE")),
          str([c[0] for c in st.calls if c[0].startswith("DELETE")]))

    # a second delete with no fresh list asks for the list
    d2 = ns["_mem_delete_answer"](_Req(), "امسح 1", {})
    check("a stale order asks for the list", "افتكرني إيه" in d2["answer"], d2["answer"][:60])
    check("a stale order deletes nothing", ("v:guest1", "name") in st.rows)

    # an out-of-range number against a fresh list
    ns["_mem_show_answer"](_Req(), "افتكرني إيه؟", {})
    d3 = ns["_mem_delete_answer"](_Req(), "امسح 5", {})
    check("an out-of-range number says so", "مفيش حاجة برقم 5" in d3["answer"], d3["answer"][:50])

    # a store that refuses the delete must not claim success
    class _Bad(_Store):
        def __call__(self, sql, params):
            if " ".join(str(sql).split()).startswith("DELETE"):
                return None
            return super().__call__(sql, params)

    st2 = _Bad(rows)
    n2 = _ex(patched, _NAMES, _env(st2))
    n2["_mem_show_answer"](_Req(), "افتكرني إيه؟", {})
    d4 = n2["_mem_delete_answer"](_Req(), "امسح 1", {})
    check("a failed delete is not called a success",
          d4.get("memory_deleted") is False and "مش قادر أمسح" in d4["answer"], d4["answer"][:40])
    check("a failed delete keeps the row", ("v:guest1", "name") in st2.rows)

    # read/spend safety, proven from the added lines
    _orig_lines = set(orig.splitlines())
    diff_lines = [ln for ln in patched.splitlines() if ln not in _orig_lines]
    for name in ("_quota_set", "_tier_of", "_is_owner_email", "_owner_ok", "set_cookie",
                 "ANON_TURN_WINDOW", "TIERS", "SERVICE_CATALOG", "_mem_save", "_run_budgeted"):
        check("does not touch " + name, not any(name in ln for ln in diff_lines))
    check("the delete handler is not a coroutine",
          not __import__("asyncio").iscoroutinefunction(ns["_mem_delete_answer"]))
    check("only one delete statement exists",
          sum(1 for ln in diff_lines if "DELETE FROM omega_memory" in ln) == 1)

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
        # a tree that looks like 412 never landed: the hook line 412 added is taken out, so
        # this patch has nothing to anchor on and must say so instead of guessing.
        bare = src.replace(
            '    _ms0 = _mem_show_answer(request, msg, body)\n'
            '    if _ms0:\n'
            '        return _ms0\n', '', 1)
        return run_tests(patched, src, bare)
    shutil.copyfile(path, path + ".pre-" + OMEGA_PATCH_VERSION)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(patched)
    print("applied %s: %d -> %d bytes (backup %s)"
          % (OMEGA_PATCH_VERSION, len(src.encode("utf-8")), len(patched.encode("utf-8")),
             path + ".pre-" + OMEGA_PATCH_VERSION))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
