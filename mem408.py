#!/usr/bin/env python3
"""3.5.408: three small memory defects, each measured on a fresh visitor on live 3.5.407.

Case A. «اسمي كريم» then «اسمي إيه؟»  -> «اسمك كريم.»   (works today)
Case B. «اسمي كريم وامتحان الفيزياء يوم 27 ديسمبر» then «اسمي إيه؟»
        -> «أهلاً يا كريم.» then the date guard's refusal. The name was stored as
        «كريم وامتحان الفيزياء يوم 27 ديسمبر» because _mem_extract's name pattern
        swallows the rest of an unpunctuated sentence, so the recall no longer matches.
Case C. «افتكر إن اسمي كريم» -> «لسه معنديش اسمك محفوظ. تحب أكتبه إيه؟» and the next
        turn answered «اسمك كريم.» So the fact was stored and the same reply denied it.

What this patch changes, and nothing else:
  1. _mem_clean cuts a captured value at a conjunction that starts a new clause, so
     «كريم وامتحان الفيزياء…» stores «كريم», while a conjunction followed by a single
     word (a two-part name such as «محمد وائل») is left alone.
  2. A question about the visitor's own stored facts never reaches the source or date
     guard, so a memory miss can no longer be reported as a sourcing failure.
  3. A reply that saved a fact this turn may not also claim it has nothing: when it
     would, the reply becomes the visitor's own words, in the wording already approved
     for this («زي ما قلت: «…»»).

Idempotent on _MEM408.
"""
import ast
import re
import os
import sys

P = os.environ.get("OMEGA_API", "/app/omega/api.py")
VER = os.environ.get("OMEGA_PATCH_VERSION", "3.5.408")
MARK = "_MEM408"

s = open(P, encoding="utf-8").read()
if MARK in s:
    print("3.5.408 already applied (found %s); nothing to do" % MARK)
    sys.exit(0)

log = []


def sub(old, new, label, count=1):
    global s
    if s.count(old) < count:
        print("3.5.408 REFUSED at %s: anchor found %d times, wanted %d"
              % (label, s.count(old), count))
        sys.exit(2)
    s = s.replace(old, new, count)
    log.append(label)


# 1. the conjunction cut ------------------------------------------------------------
sub('''def _mem_clean(v: str) -> str:
    t = str(v or "").strip().strip(".!?؟،,\\"' ").strip()
    t = _MEM_CUT.split(t)[0].strip().strip(".!?؟،,\\"' ").strip()
    return t[:120]''',
    '''_MEM408 = 1


# 3.5.408: «اسمي كريم وامتحان الفيزياء يوم 27 ديسمبر» stored the whole clause as the name,
# because a conjunction was not a boundary unless it was one of the verbs already listed.
# A conjunction followed by more than one word starts a new clause; one followed by a single
# word is part of the name («محمد وائل»), so it is left alone.
_MEM_CLAUSE_CUT = re.compile(r"\\s+و(?=\\S+\\s)")


def _mem_clean(v: str) -> str:
    t = str(v or "").strip().strip(".!?؟،,\\"' ").strip()
    t = _MEM_CUT.split(t)[0].strip().strip(".!?؟،,\\"' ").strip()
    t = _MEM_CLAUSE_CUT.split(t)[0].strip().strip(".!?؟،,\\"' ").strip()
    return t[:120]''', "conjunction cut")

# 2. a question about the visitor's own facts never reaches the guards --------------
sub('''def _dg_guard(question, answer, has_source=False, history=None):''',
    '''_MEM_ASK_PATS = (
    r"\\bاسمي\\b", r"\\bإيه اسمي\\b", r"\\bايه اسمي\\b", r"\\bافتكر(?:لي|ت)?\\s+إيه\\b",
    r"\\bفاكر(?:لي)?\\s+إيه\\b", r"\\bبتفتكر\\s+إيه\\b", r"\\bإيه اللي فاكره\\b",
    r"\\bwhat(?:'s| is) my name\\b", r"\\bwhat do you remember\\b",
)


def _mem_ask(msg) -> bool:
    """True when the visitor is asking what this conversation already knows about them."""
    try:
        t = str(msg or "").strip()
        if not t or len(t) > 120:
            return False
        return any(re.search(p, t, re.I) for p in _MEM_ASK_PATS)
    except Exception:  # noqa: BLE001 - an unreadable question is not a memory question
        return False


def _dg_guard(question, answer, has_source=False, history=None):''', "memory ask helper")

sub('''    try:
        q = _dg_norm(question)
        a = str(answer or "")
        if not a.strip():
            return a''',
    '''    try:
        # 3.5.408: «اسمي إيه؟» is answered from the store or not at all. A miss is not a
        # sourcing failure, and this guard turned one into «معنديش المعلومة دي من مصدر أثق فيه».
        if _mem_ask(question):
            return answer
        q = _dg_norm(question)
        a = str(answer or "")
        if not a.strip():
            return a''', "memory ask exemption")

# 3. a reply that saved a fact may not deny it --------------------------------------
sub('''                if _mf:
                    if _mem_save(_turn.get("sub"), _mf):''',
    '''                if _mf:
                    _saved_n = _mem_save(_turn.get("sub"), _mf)
                    if _saved_n:
                        # 3.5.408: the same reply that stored the fact told the visitor
                        # «لسه معنديش اسمك محفوظ». A stored fact is never denied in the
                        # breath that stores it; the visitor's own words are the answer.
                        try:
                            _ans_now = str((resp or {}).get("answer") or "")
                            if (_ans_now and (_DG_LINE in _ans_now or _NO_SOURCE_LINE in _ans_now
                                              or "لسه معنديش" in _ans_now)):
                                resp["answer"] = "زي ما قلت: «%s»" % str(_turn.get("msg") or "")[:300]
                        except Exception:  # noqa: BLE001 - the answer still goes out
                            pass
                    if _saved_n:''', "no denial after save")

_m = re.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, re.M)
if not _m:
    print("3.5.408 REFUSED: VERSION line not found")
    sys.exit(2)
_want = VER.strip()
if s.count('VERSION = "%s"' % _want) == 0:
    s = s[:_m.start()] + 'VERSION = "%s"' % _want + s[_m.end():]
    log.append("VERSION -> %s" % _want)

try:
    ast.parse(s)
except SyntaxError as exc:
    print("3.5.408 REFUSED: patched source does not parse: %s" % exc)
    sys.exit(2)

open(P, "w", encoding="utf-8").write(s)
print("3.5.408 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
