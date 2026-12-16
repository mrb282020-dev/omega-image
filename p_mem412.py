"""OMEGA patch 3.5.412 - «افتكرني إيه؟» answers with the store itself.

ANCHORED AGAINST: omega/api.py as served by live 3.5.477, 3,561,153 bytes,
md5 9191b5d7d35e47eb97a94a1ead9ccc66. Re-cut from the 399 anchor set: 3.5.439 and the memory
build moved the recall block, so the hook now anchors on `if _mem_recall(_rmsg):`. Anchors are checked for count == 1 and the patch
refuses, naming the edit, if one moved. It also refuses a second apply. It touches no text
that 410 or 411 edit, so the three can land in any order.

WHY
Recall exists today and it is topic-gated: `_mem_recall` only fires when the sentence carries
one of a fixed list of topic words (اسم، بحب، شغلي، بيتي ...). «افتكرني إيه؟» carries none of
them, so the one question a person asks when they want to know whether a character is really
paying attention falls through to the model. And when recall does fire, it prints the values
with no age at all: «فاكر عنك: …» presents a fact from three weeks ago as current, which is the
one thing a memory must never do.

WHAT CHANGES (two edits)
1. `_mem_show(msg)` recognises the question itself, in both directions of phrasing, and refuses
   anything that is an instruction to save («افتكر إن …»), so the write path is untouched.
2. `_mem_show_answer(request, msg, body)` answers it before the topic-gated recall: it resolves
   the same identity the memory uses, reads key, value and `updated`, and prints the rows
   verbatim with how long ago each was written. A row older than 30 days is marked old. A row
   whose date cannot be read says so instead of guessing. An empty store says it is empty, and a
   store that could not be read says it could not be read rather than claiming to be empty.

READ ONLY, PROVEN NOT ASSERTED
The added lines contain no `_mem_save`, no `_run_budgeted`, no model call, and no `await`: the
handler is a plain function, and a test fails if a future edit makes it a coroutine or adds a
write. It spends no model turn and no tool call, so it cannot invent a memory.

WHAT IT DOES NOT DO
It does not change what is stored, when it is stored, or the recall path that answers topic
questions. It adds no table and no column: `omega_memory` already carries `updated`.

TESTS  python3 app_memory_report_412.py --test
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

OMEGA_PATCH_VERSION = "3.5.412"
ANCHOR_VERSION = "3.5.399"
ANCHOR_MD5 = "9191b5d7"


class PatchRefused(RuntimeError):
    """An anchor moved or is missing. Refusing is the correct behaviour, not a failure."""


class AlreadyApplied(RuntimeError):
    """The patch is already in this tree."""


_HELPER = '''_MEM_SHOW = ("افتكرني ايه", "افتكرني إيه", "انت فاكر عني ايه", "انت فاكر عني إيه",
             "فاكر عني ايه", "فاكر عني إيه", "بتفتكر عني ايه", "بتفتكر عني إيه",
             "انت عارف عني ايه", "انت عارف عني إيه", "ذاكرتك عني", "اللي انت فاكره عني",
             "اللي فاكره عني", "what do you remember about me", "what do you know about me")
_MEM_REPORT_MAX = 12
_MEM_OLD_DAYS = 30.0


def _mem_show(msg) -> bool:
    """3.5.412: true for "show me what you remember about me", false for everything else.

    A sentence that tells us to remember something is an instruction to write, never a
    question about the store, so it is refused here exactly as _mem_recall refuses it.
    """
    m = " ".join(str(msg or "").strip().lower().split())
    if not m or len(m) > 80:
        return False
    if _mem_remember(m):
        return False
    return any(w in m for w in _MEM_SHOW)


def _mem_age_days(updated):
    """How many days ago a row was written, or None when the store did not say."""
    if updated is None:
        return None
    try:
        if hasattr(updated, "timestamp"):
            ts = float(updated.timestamp())
        else:
            s = str(updated).strip()
            ts = float(_time.mktime(_time.strptime(s[:19], "%Y-%m-%d %H:%M:%S")))
        d = (_time.time() - ts) / 86400.0
        return d if d >= 0 else 0.0
    except Exception:  # noqa: BLE001 - an unreadable date is said, never guessed at
        return None


def _mem_plural(n, one, two, few, many) -> str:
    """Arabic counts: 1, 2, 3-10 and 11 and up each take a different word."""
    n = int(n)
    if n <= 1:
        return one
    if n == 2:
        return two
    if n <= 10:
        return "%d %s" % (n, few)
    return "%d %s" % (n, many)


def _mem_age_label(days) -> str:
    """The age in the words a person would use. Unknown stays unknown."""
    if days is None:
        return "مش عارف تاريخها"
    if days < 1:
        return "النهاردة"
    if days < 2:
        return "امبارح"
    if days < 14:
        return "قبل " + _mem_plural(days, "يوم", "يومين", "أيام", "يوم")
    if days < 60:
        return "قبل " + _mem_plural(days / 7.0, "أسبوع", "أسبوعين", "أسابيع", "أسبوع")
    return "قبل " + _mem_plural(days / 30.0, "شهر", "شهرين", "شهور", "شهر")


def _mem_report_rows(client_id):
    """(key, value, updated) newest first. [] is genuinely empty, None means unreadable."""
    if not _MEM_ON:
        return None
    if not str(client_id or "").strip():
        return []
    if not _mem_ddl():
        return None
    try:
        r = _neon_sql("SELECT key, value, updated FROM omega_memory WHERE client_id=$1 "
                      "ORDER BY updated DESC LIMIT %d" % (_MEM_REPORT_MAX + 1),
                      [str(client_id)[:120]])
    except Exception:  # noqa: BLE001 - an unreadable store is reported, never guessed at
        return None
    if r is None:
        return None
    return [(row.get("key"), row.get("value"), row.get("updated"))
            for row in (r.get("rows") or []) if row.get("key")]


def _mem_report_text(rows, more=False) -> str:
    """The store in its own words, with the age of every row. No interpretation."""
    seen = []
    lines = []
    for _r in list(rows or []):
        try:
            _k, _v, _upd = _r[0], _r[1], _r[2]
        except Exception:  # noqa: BLE001
            continue
        val = " ".join(str(_v or "").split())
        if len(val) < 2 or val in seen:
            continue
        seen.append(val)
        days = _mem_age_days(_upd)
        note = _mem_age_label(days)
        if days is not None and days >= _MEM_OLD_DAYS:
            note += "، قديم وممكن يكون اتغير"
        lines.append("- %s (حفظتها %s)" % (val, note))
    if not lines:
        return ("معنديش حاجة محفوظة عنك لسه. اللي بتقوله كحاجة بتخصك — اسمك، شغلك، حاجة "
                "بتحبها — باحفظه، وتقدر تسألني «افتكرني إيه؟» في أي وقت تشوف اللي عندي.")
    parts = ["دي الحاجات المحفوظة عندي عنك بالنص، %d:" % len(lines)] + lines
    if more:
        parts.append("- وفي غيرها كمان، دي آخر %d بس." % len(lines))
    parts += ["", "لو حاجة منها غلط أو قديمة قولّي أغيّرها. ومفيش هنا حاجة مش مكتوبة عندي."]
    return "\\n".join(parts)


def _mem_show_answer(request, msg, body=None):
    """3.5.412: the memory question answered from the store. Read only, no model call."""
    if not _mem_show(msg):
        return None
    cid = ""
    try:
        cid = str(_mem_ident(request, body)[0] or "")[:120]
    except Exception:  # noqa: BLE001 - no identity is an honest empty answer
        cid = ""
    rows = _mem_report_rows(cid)
    if rows is None:
        return {"answer": "مش قادر أقرأ اللي محفوظ عندي دلوقتي. مش هقولك حاجة من دماغي — "
                          "جرّب تسألني تاني بعد شوية.",
                "sources": [], "seconds": 0, "memory_report": -1}
    more = len(rows) > _MEM_REPORT_MAX
    shown = rows[:_MEM_REPORT_MAX]
    return {"answer": _mem_report_text(shown, more=more), "sources": [], "seconds": 0,
            "memory_report": len(shown)}


'''

_EDITS = [
    # 1. the reader, above _mem_recall
    ("memory-report-helper",
     'def _mem_recall(msg) -> bool:\n'
     '    """True for "do you remember ..." questions: they are answered from the store, never the web."""\n',
     _HELPER +
     'def _mem_recall(msg) -> bool:\n'
     '    """True for "do you remember ..." questions: they are answered from the store, never the web."""\n'),

    # 2. the hook, before the topic-gated recall
    ("memory-report-hook",
     '    _stage("hist")\n'
     '    if _mem_recall(_rmsg):\n',
     '    _stage("hist")\n'
     '    # 3.5.412 (Main 22:52): the memory question gets the store itself, with the age of\n'
     '    # every row, before the topic-gated recall below. Read only: no model turn, no write.\n'
     '    _ms0 = _mem_show_answer(request, msg, body)\n'
     '    if _ms0:\n'
     '        return _ms0\n'
     '    if _mem_recall(_rmsg):\n'),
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


def run_tests(patched: str, orig: str) -> int:
    checks = []
    failures = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    tmpdir = tempfile.mkdtemp(prefix="omega412-")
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
    moved = orig.replace('    _stage("hist")\n    if _mem_recall(_rmsg):\n',
                         '    _stage("hist")\n    if _mem_recall(_rmsg) or True:\n', 1)
    try:
        apply_patch(moved)
        check("refuses a moved anchor", False, "it applied anyway")
    except PatchRefused as exc:
        check("refuses a moved anchor", "memory-report-hook" in str(exc), str(exc)[:120])

    # the question detector
    env = {"re": re, "hashlib": hashlib, "_time": _time,
           "_MEM_ON": True, "_neon_sql": None, "_mem_ddl": lambda: True,
           "_mem_ident": lambda r, b=None: ("v:test", ""),
           "_mem_remember": lambda m: "x" if "افتكر إن" in str(m) else ""}
    ns = _ex(patched, {"_MEM_SHOW", "_MEM_REPORT_MAX", "_MEM_OLD_DAYS", "_mem_show",
                       "_mem_age_days", "_mem_age_label", "_mem_plural", "_mem_report_rows",
                       "_mem_report_text", "_mem_show_answer"}, env)
    show = ns["_mem_show"]
    check("catches «افتكرني إيه؟»", show("افتكرني إيه؟") is True)
    check("catches the long form", show("انت فاكر عني ايه") is True)
    check("catches English", show("what do you remember about me") is True)
    check("refuses a save instruction", show("افتكر إن اسمي كريم") is False)
    check("refuses an unrelated question", show("بكام اللوجو؟") is False)
    check("refuses a long message", show("افتكرني ايه " + "و" * 90) is False)

    # the age language
    lab = ns["_mem_age_label"]
    check("today", lab(0.2) == "النهاردة", lab(0.2))
    check("yesterday", lab(1.4) == "امبارح", lab(1.4))
    check("days", lab(5.2) == "قبل 5 أيام", lab(5.2))
    check("two days", lab(2.4) == "قبل يومين", lab(2.4))
    check("weeks", lab(20.0) == "قبل أسبوعين", lab(20.0))
    check("months", lab(95.0) == "قبل 3 شهور", lab(95.0))
    check("a year of days", lab(400.0) == "قبل 13 شهر", lab(400.0))
    check("unknown stays unknown", lab(None) == "مش عارف تاريخها")

    # the text
    txt = ns["_mem_report_text"]
    empty = txt([])
    check("an empty store says it is empty", "معنديش حاجة محفوظة" in empty)
    now = _dt.datetime.now(_dt.timezone.utc)
    old = now - _dt.timedelta(days=40)
    body_txt = txt([("name", "كريم", now), ("like:tea", "بحب الشاي", old)])
    check("prints the values verbatim", "كريم" in body_txt and "بحب الشاي" in body_txt)
    check("marks an old row as old", "قديم" in body_txt)
    check("an unreadable date is said", "مش عارف تاريخها" in txt([("k", "قيمة", None)]))
    check("dedupes the same value twice", txt([("a", "بحب الشاي", now),
                                               ("b", "بحب الشاي", now)]).count("بحب الشاي") == 1)
    check("says it is verbatim, not inferred", "بالنص" in body_txt and "مش مكتوبة" in body_txt)

    # the answer, against a stub store
    def answer(rows, ident=("v:test", "")):
        e = dict(env)
        e["_neon_sql"] = lambda sql, params: {"rows": [
            {"key": k, "value": v, "updated": u} for k, v, u in rows]}
        e["_mem_ident"] = lambda r, b=None: ident
        n = _ex(patched, {"_MEM_SHOW", "_MEM_REPORT_MAX", "_MEM_OLD_DAYS", "_mem_show",
                          "_mem_age_days", "_mem_age_label", "_mem_plural", "_mem_report_rows",
                          "_mem_report_text", "_mem_show_answer"}, e)
        return n["_mem_show_answer"](_Req(), "افتكرني إيه؟", {})

    a = answer([("name", "كريم", now)])
    check("answers with no sources", a and a.get("sources") == [])
    check("answers in zero seconds", a and a.get("seconds") == 0)
    check("counts what it showed", a and a.get("memory_report") == 1)
    check("the answer carries the value", a and "كريم" in a["answer"])

    e2 = dict(env)
    e2["_neon_sql"] = lambda sql, params: None
    n2 = _ex(patched, {"_MEM_SHOW", "_MEM_REPORT_MAX", "_MEM_OLD_DAYS", "_mem_show",
                       "_mem_age_days", "_mem_age_label", "_mem_plural", "_mem_report_rows",
                       "_mem_report_text", "_mem_show_answer"}, e2)
    a2 = n2["_mem_show_answer"](_Req(), "افتكرني إيه؟", {})
    check("an unreadable store is not called empty",
          "مش قادر أقرأ" in a2["answer"] and "معنديش" not in a2["answer"], a2["answer"][:40])

    # read only, proven from the source rather than asserted
    _orig_lines = set(orig.splitlines())
    diff_lines = [ln for ln in patched.splitlines() if ln not in _orig_lines]
    for name in ("_mem_save", "_run_budgeted", "await ", "_quota_set", "_tier_of",
                 "_is_owner_email", "_owner_ok", "set_cookie", "ANON_TURN_WINDOW",
                 "TIERS", "SERVICE_CATALOG"):
        check("does not touch " + name.strip(), not any(name in ln for ln in diff_lines))
    check("the recall call keeps its own argument",
          "if _mem_recall(_rmsg):" in patched and "if _mem_recall(msg):" not in patched)
    check("the handler is not a coroutine",
          not __import__("asyncio").iscoroutinefunction(ns["_mem_show_answer"]))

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
