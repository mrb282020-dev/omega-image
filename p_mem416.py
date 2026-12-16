"""OMEGA patch 3.5.416 - the memory question is answered before the reminder path.

REQUIRES 3.5.412 and 3.5.413 (it moves the block they added). Anchored against
omega/api.py 3.5.477 (3,561,153 bytes, md5 9191b5d7d35e47eb97a94a1ead9ccc66) with 412, 413, 414
and 415 applied, which is what the queue holds when this lands. Refuses on a tree without 412.

WHY - measured on the served 3.5.478, not theorised
`_is_reminder_request` returns **True** for «افتكرني إيه؟». Its pattern `افتكر+ني` matches the
memory question as a reminder, so the reminder-first block answers «فكرني امتى؟ قولي مثلاً:
فكرني بعد ساعة أروح الجيم» and returns before 412's hook is ever reached. That is why the hook
fires for «امسح 1» (not a reminder) and not for the memory question, and why `_mem_show` returns
True when it is handed the string in isolation: the string is right, the order is wrong.

`msg` is not normalised. Line 37800 is `msg = str(body.get("message") or "").strip()` and nothing
between it and the hook rewrites it, so the earlier hypothesis about a normaliser was wrong and
this patch does not need an instrument to prove a string.

WHAT CHANGES (two edits)
1. The delete and memory hooks move above the reminder-first block, so a memory question is
   answered by the memory and a real reminder is still answered by the reminder.
2. The block they leave behind is removed, so there is exactly one call site for each and the pair
   cannot drift.

WHY THIS IS SAFE FOR REMINDERS
`_mem_show` matches a fixed list of memory phrasings and nothing else. «فكرني بعد ساعة أروح الجيم»
is not in it, so it falls through to the reminder exactly as before; a test asserts that.

TESTS  python3 app_memory_order_416.py --test
"""

import ast
import hashlib
import os
import py_compile
import re
import shutil
import sys
import tempfile

OMEGA_PATCH_VERSION = "3.5.416"
ANCHOR_VERSION = "3.5.477 + 412 + 413 + 414 + 415"
ANCHOR_MD5 = "9191b5d7"


class PatchRefused(RuntimeError):
    """An anchor moved or is missing. Refusing is the correct behaviour, not a failure."""


class AlreadyApplied(RuntimeError):
    """The patch is already in this tree."""


_HOOKS = '''    # 3.5.416 (Main 09:32): the memory question and the delete are answered before the reminder
    # path, because _is_reminder_request claims «افتكرني إيه؟»: its pattern reads «افتكرني» as a
    # reminder word, so the reminder replied «فكرني امتى؟» and the memory hook below never ran.
    # A memory question is not a reminder. A real reminder still reaches the reminder path, and
    # both hooks read the same `msg`, so the pair cannot drift apart.
    _md0 = _mem_delete_answer(request, msg, body)
    if _md0:
        return _md0
    _ms0 = _mem_show_answer(request, msg, body)
    if _ms0:
        return _ms0
'''

_OLD_BLOCK = '''    _stage("hist")
    # 3.5.412 (Main 22:52): the memory question gets the store itself, with the age of
    # every row, before the topic-gated recall below. Read only: no model turn, no write.
    # 3.5.413: «امسح 2» removes the row the visitor was just shown, before the report
    # and before the reminder parser can claim the sentence.
    _md0 = _mem_delete_answer(request, msg, body)
    if _md0:
        return _md0
    _ms0 = _mem_show_answer(request, msg, body)
    if _ms0:
        return _ms0
    if _mem_recall(_rmsg):
'''

_NEW_BLOCK = '''    _stage("hist")
    if _mem_recall(_rmsg):
'''

_EDITS = [
    # 1. take the hooks out of the recall block
    ("remove-old-hooks", _OLD_BLOCK, _NEW_BLOCK),

    # 2. put them above the reminder path
    ("hooks-before-reminder",
     '    if not _ft and _is_reminder_request(_rmsg):\n'
     '        try:\n'
     '            _rans, _rrec = _make_reminder(_read_session(request), msg)\n',
     _HOOKS +
     '    if not _ft and _is_reminder_request(_rmsg):\n'
     '        try:\n'
     '            _rans, _rrec = _make_reminder(_read_session(request), msg)\n'),
]


def apply_patch(text: str) -> str:
    if all(new in text for _, _, new in _EDITS):
        raise AlreadyApplied("every edit is already present; nothing to do")
    missing = [name for name, old, _ in _EDITS if text.count(old) != 1]
    if missing:
        raise PatchRefused(
            "anchor moved or ambiguous (count != 1) for: " + ", ".join(missing) +
            " (this patch needs 3.5.412 and 3.5.413 applied first)")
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


def run_tests(patched: str, orig: str) -> int:
    checks = []
    failures = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    tmpdir = tempfile.mkdtemp(prefix="omega416-")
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
    moved = orig.replace('    if not _ft and _is_reminder_request(_rmsg):\n',
                         '    if not _ft and _is_reminder_request(_rmsg) or False:\n', 1)
    try:
        apply_patch(moved)
        check("refuses a moved anchor", False, "it applied anyway")
    except PatchRefused as exc:
        check("refuses a moved anchor", "hooks-before-reminder" in str(exc), str(exc)[:100])

    # the ordering, which is the whole patch
    i_show = patched.index("_ms0 = _mem_show_answer(request, msg, body)")
    i_rem = patched.index("if not _ft and _is_reminder_request(_rmsg):")
    check("the memory hook runs before the reminder path", i_show < i_rem,
          "%d vs %d" % (i_show, i_rem))
    check("exactly one call site for the memory hook",
          patched.count("_ms0 = _mem_show_answer(request, msg, body)") == 1)
    check("exactly one call site for the delete hook",
          patched.count("_md0 = _mem_delete_answer(request, msg, body)") == 1)
    check("both hooks read the same msg",
          "_md0 = _mem_delete_answer(request, msg, body)" in patched
          and "_ms0 = _mem_show_answer(request, msg, body)" in patched)

    # the question is now answered by the memory, and a real reminder is not
    ns = _ex(patched, {"_MEM_SHOW", "_mem_show", "_MEM_REMEMBER", "_mem_remember"})
    show = ns["_mem_show"]
    check("«افتكرني إيه؟» is a memory question", show("افتكرني إيه؟") is True)
    check("a real reminder is not a memory question",
          show("فكرني بعد ساعة أروح الجيم") is False)
    check("a delete is not a memory question", show("امسح 1") is False)

    # every phrase in the list still matches, plain, punctuated and alef-folded, so a future
    # normaliser on this path cannot break the pair silently
    phrases = ns["_MEM_SHOW"]
    folds = (("", ""), ("؟", ""), ("!", ""), ("،", ""),
             ("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"))
    bad = []
    for ph in phrases:
        for a, b in folds:
            cand = ph.replace(a, b) if a else ph
            for suffix in ("", "؟"):
                if not show(cand + suffix):
                    bad.append(cand + suffix)
    check("every phrase matches plain, punctuated and folded", not bad, str(bad[:4]))
    check("the reminder words are untouched",
          "def _is_reminder_request" in patched)

    _orig_lines = set(orig.splitlines())
    diff_lines = [ln for ln in patched.splitlines() if ln not in _orig_lines]
    for name in ("_quota_set", "_tier_of", "_is_owner_email", "set_cookie", "TIERS",
                 "SERVICE_CATALOG", "_neon_sql", "_mem_save"):
        check("does not touch " + name, not any(name in ln for ln in diff_lines))
    check("the patch only moves code and adds comments",
          sum(1 for ln in diff_lines if ln.strip().startswith("#") or ln.strip().startswith('_m')
              or ln.strip().startswith("if ") or ln.strip().startswith("return")
              or ln.strip().startswith("_stage")) == len(diff_lines))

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
