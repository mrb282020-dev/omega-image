"""3.5.380 (Main 18:51, first in queue): answer from the conversation the visitor is in.

Measured on 3.5.377 by the core-fixes agent and again by Main: a follow-up whose answer the
visitor gave earlier - their exam is on 27 November - came back as «مفيش عندي المعلومة دي من
مصدر موثوق», and one such question was answered about a different country's exam calendar.

The answering path was not ignoring the history: _conv_block() puts the last turns in front of
the model and says the visitor's own details are part of the answer. What removed the answer was
the date guard. It drops any sentence carrying a date when the question carries none, and a
follow-up like «ومعاد الامتحان؟» carries none, so the sentence holding «27 نوفمبر» was deleted,
the reply fell through to a refusal, and the no-source net re-answered it as a general question.
Same shape as the news regression in 3.5.376: the guard cannot see that the date it is deleting
came from the visitor's own words.

This patch gives the guard the history it was missing. A date or day word that appears in the
conversation is a supplied detail, not an invented one, and the sentence keeps it.
"""
import io
import os
import re

p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new, 1)


HELPER = '''# 3.5.380 (Main 18:51): a date the visitor gave earlier in this conversation is not an
# invented date. The guard deleted «امتحانك 27 نوفمبر» on a follow-up that carried no date of
# its own, and the turn fell through to a refusal or to a general answer about another
# country's exams. The visitor's own words are the source for their own detail.
def _dg_hist_ok(sent, history):
    """True when the date or day word in this sentence came from the conversation."""
    try:
        if not history:
            return False
        bits = []
        for h in list(history)[-12:]:
            if isinstance(h, dict):
                bits.append(str(h.get("text") or ""))
            else:
                bits.append(str(h or ""))
        hist = _dg_norm(" ".join(bits))
        if not hist:
            return False
        for pat in tuple(_DG_DATE_PATS) + tuple(_DG_DAY_PATS):
            for m in pat.finditer(sent):
                tok = _dg_norm(m.group(0))
                if tok and tok in hist:
                    return True
        return False
    except Exception:  # noqa: BLE001 - a guard that errors never keeps a date
        return False


'''

s = swap("def _dg_guard(question, answer, has_source=False):",
         HELPER + "def _dg_guard(question, answer, has_source=False, history=None):",
         "dg_guard def")

OLD = '''            if (not has_source and not q_has_date and not _DG_ISO.search(sent)
                    and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t)):
                bad = True
            if not bad and not q_has_days and _dg_hit(_DG_DAY_PATS, t):
                bad = True'''
NEW = '''            if (not has_source and not q_has_date and not _DG_ISO.search(sent)
                    and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t)
                    and not _dg_hist_ok(sent, history)):
                bad = True
            # 3.5.380: the same rule for a day word, and the same exception: «امتحاني بكرة»
            # said by the visitor is a supplied day, not a guess.
            if (not bad and not q_has_days and _dg_hit(_DG_DAY_PATS, t)
                    and not _dg_hist_ok(sent, history)):
                bad = True'''
s = swap(OLD, NEW, "dg date rule")

OLD2 = '''    _msg = ""
    try:
        _raw = await request.body()
        _j = json.loads(_raw.decode("utf-8", "ignore") or "{}")
        if isinstance(_j, dict):
            _msg = str(_j.get("message") or "")
        _LAST_MSG[0] = _msg'''
NEW2 = '''    _msg = ""
    _hist = []
    try:
        _raw = await request.body()
        _j = json.loads(_raw.decode("utf-8", "ignore") or "{}")
        if isinstance(_j, dict):
            _msg = str(_j.get("message") or "")
            # 3.5.380: the guard needs the same conversation the model was given.
            _h = _j.get("history")
            if isinstance(_h, list):
                _hist = _h
        _LAST_MSG[0] = _msg'''
s = swap(OLD2, NEW2, "wrapper body")

s = swap('            _dg = _dg_guard(_msg, res["answer"], _dg_src)',
         '            _dg = _dg_guard(_msg, res["answer"], _dg_src, _hist)',
         "dg call")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.380"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched %d times" % nv)
io.open(p, "w", encoding="utf-8").write(s)
print("routing 3.5.380: a date the visitor gave is not an invented date")
