#!/usr/bin/env python3
"""fix28: a date the visitor gave is recalled even when the article differs.

Measured on live 3.5.399, twice, same result: visitor A said «اسمي كريم النجار وعندي امتحان كيمياء
٢٧ نوفمبر», then asked «امتى امتحان الكيمياء؟» and was told «مش لاقي التاريخ ده في اللي قلته» -
while the name turn echoed the whole sentence including the date, so the fact was in the history
the guard reads.

The predicate, evaluated directly:

    _is_date_ask("امتى امتحان الكيمياء؟")                       -> True
    _dv_pairs("... وعندي امتحان كيمياء ٢٧ نوفمبر")               -> True
    _recall_subject_hit("امتى امتحان الكيمياء؟", that sentence)  -> False

`_recall_subject_hit` keeps only the question's content terms and requires one of them to appear
in the sentence. The question says «الكيمياء», the visitor wrote «كيمياء». One definite article,
and the guard decides the sentence is about something else - so it returns the not-found line
even though it is holding the answer.

The fix compares both sides with the article stripped. The protection that made the check exist -
«امتى امتحان الكيمياء؟» must not be answered with the physics sentence - is kept and tested.
"""
import os
import sys

P = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = open(P, encoding="utf-8").read()
log = []


def die(msg):
    try:
        open("/tmp/fix28_error.txt", "w", encoding="utf-8").write(msg)
    except Exception:
        pass
    print("fix28 FAILED: %s" % msg)
    sys.exit(1)


if "_def_strip" in s:
    print("fix28 already applied (found _def_strip); nothing to do")
    sys.exit(0)
if "_recall_subject_hit" not in s:
    die("this tree has no _recall_subject_hit; apply where the date recall lives")


def sub1(needle, repl, label):
    global s
    n = s.count(needle)
    if n != 1:
        die("%s: anchor found %d times, wanted 1" % (label, n))
    s = s.replace(needle, repl)
    log.append(label)


sub1('''def _recall_subject_hit(msg, sent) -> bool:
    """The quoted sentence has to be about the subject the question names."""
    try:
        low = _rel_norm(str(msg or ""))
        sen = _rel_norm(str(sent or ""))
        skip = set(_rel_norm(w) for w in (_RD_ASK + _RD_SUBJECT))
        terms = [w for w in _content_terms(low) if len(w) >= 3 and w not in skip]
        if not terms:
            return True
        return any(w in sen for w in terms)
    except Exception:  # noqa: BLE001
        return True''',
     '''def _def_strip(word) -> str:
    """Drop a leading definite article, so «الكيمياء» and «كيمياء» are the same word.

    3.5.406 (Main 22:38): the question said «الكيمياء» and the visitor wrote «كيمياء», and one
    article was enough for the guard to decide the sentence was about something else - so it
    answered «مش لاقي التاريخ ده في اللي قلته» while holding the sentence that had the date.
    """
    try:
        w = str(word or "")
        return w[2:] if w.startswith("\\u0627\\u0644") and len(w) > 3 else w
    except Exception:  # noqa: BLE001
        return str(word or "")


def _recall_subject_hit(msg, sent) -> bool:
    """The quoted sentence has to be about the subject the question names."""
    try:
        low = _rel_norm(str(msg or ""))
        sen = _rel_norm(str(sent or ""))
        sen_bare = _def_strip(sen)
        skip = set(_rel_norm(w) for w in (_RD_ASK + _RD_SUBJECT))
        terms = [w for w in _content_terms(low) if len(w) >= 3 and w not in skip]
        if not terms:
            return True
        return any((w in sen) or (_def_strip(w) in sen_bare) for w in terms)
    except Exception:  # noqa: BLE001
        return True''', "subject hit with the article stripped")

import re as _re2

_m = _re2.search('^VERSION = "(\\d+)\\.(\\d+)\\.(\\d+)"', s, _re2.M)
if not _m:
    die("VERSION line not found")
_cur = tuple(int(x) for x in _m.groups())
_want = str(os.environ.get("OMEGA_PATCH_VERSION") or "3.5.406").strip()
_wt = tuple(int(x) for x in (_want.split(".") + ["0", "0", "0"])[:3])
if _cur < _wt:
    s = s[:_m.start()] + 'VERSION = "%s"' % _want + s[_m.end():]
    log.append("VERSION %s -> %s" % (".".join(map(str, _cur)), _want))

import ast
try:
    ast.parse(s)
except SyntaxError as exc:
    die("patched source does not parse: %s" % exc)

tmp = P + ".fix28.tmp"
open(tmp, "w", encoding="utf-8").write(s)
os.replace(tmp, P)
print("fix28 applied to %s (%d edits)" % (P, len(log)))
for _l in log:
    print("  -", _l)
