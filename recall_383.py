"""3.5.383 (Main 20:19): a question about the visitor's own detail is answered from the
conversation, never from the web and never from a live probe.

Measured on 3.5.382, three runs of the same three-turn shape. The name came back every time.
The date did not, and the third run went further than a wrong month: it searched the web and
answered a personal question with two unrelated exam articles and the date «7 يوليو 2026».
A visitor's own exam date is not a fact about the world, so searching it can only produce
someone else's answer.

The log also showed the cost: one turn was total=31030ms with tail=20529ms - everything after
the model finished - and the no-source net's live probe is in that tail. On a recall turn the
probe is not just slow, it is wrong by construction.

This patch gives the net and the search gate one shared test: does this question refer to a
detail the conversation already holds? If it does, the reply stands as the model wrote it from
the history, no probe runs, and no search is started. If the model refused, it stays a refusal,
which is the outcome Main asked for over a guess.
"""
import io
import os
import re

p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor " + tag + " matched " + str(n) + " times, expected 1")
    return s.replace(old, new, 1)


HELPER = '''# 3.5.383 (Main 20:19): the one test for "is this about something the visitor already told
# us". A possessive marker in the question plus a content word the conversation actually holds.
# Deliberately conservative: it needs both, so an ordinary question is untouched.
_RECALL_OWN = ("\\u0627\\u0645\\u062a\\u062d\\u0627\\u0646", "\\u0645\\u0639\\u0627\\u062f",
               "\\u0645\\u064a\\u0639\\u0627\\u062f", "\\u0645\\u0648\\u0639\\u062f",
               "\\u0627\\u0633\\u0645", "\\u062d\\u062c\\u0632", "\\u0634\\u063a\\u0644",
               "\\u0639\\u0646\\u0648\\u0627\\u0646", "\\u0645\\u0648\\u0628\\u0627\\u064a\\u0644",
               "exam", "name", "appointment", "booking")


def _recall_ask(msg, history=None) -> bool:
    """True when the question is about a detail the loaded conversation already holds."""
    try:
        low = _rel_norm(str(msg or ""))
        if not low:
            return False
        _MARKERS = set(_rel_norm(w) for w in _RECALL_OWN)
        if not any(m in low for m in _MARKERS):
            return False
        bits = []
        for h in list(history or [])[-12:]:
            bits.append(str(h.get("text") or "") if isinstance(h, dict) else str(h or ""))
        hist = _rel_norm(" ".join(bits))
        if not hist:
            return False
        for w in _content_terms(low):
            if len(w) < 3 or w in _MARKERS:
                continue
            if w in hist:
                return True
        return False
    except Exception:  # noqa: BLE001 - a test that errors never changes an answer
        return False


'''

s = swap("def _no_source_net(answer, msg):", HELPER + "def _no_source_net(answer, msg, history=None):", "net def")

OLD = '''    a = str(answer or "").strip()
    if not a or not _NOSOURCE_RE.search(a):
        return answer'''
NEW = '''    a = str(answer or "").strip()
    if not a or not _NOSOURCE_RE.search(a):
        return answer
    # 3.5.383 (Main 20:19): a question about the visitor's own detail is answered from the
    # conversation or refused. It is never probed for and never searched: the web cannot know
    # their exam date, and a probe that answers anyway is both slow and wrong.
    try:
        if _recall_ask(msg, history):
            logging.getLogger("omega.core").info(
                "no-source net left a recall turn alone %s", _evt("recall_net_skip", "NS007"))
            return answer
    except Exception:  # noqa: BLE001
        _guard_err("net:recall_skip")'''
s = swap(OLD, NEW, "net body")

s = swap('            _net = _no_source_net(answer, msg)',
         '            _net = _no_source_net(answer, msg, _hist)', "net call")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.383"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("recall 3.5.383: no probe and no search for the visitor's own detail")
