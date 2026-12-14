"""3.5.386 (Main 21:03): the date is quoted from the visitor, not generated around.

Five runs on 3.5.385: 0 of 5 carried the date - two bare «يوم 27», two refusals, one wrong
month. The guard approach is finished. Main's rule 2: stop repairing the model's reply and build
the answer from the visitor's own sentence, because the date is a string they typed.

Main's wording, used exactly, nothing around it:
  زي ما قلت: «{جملة الزائر}»
and when the visitor's turns hold no date at all:
  مش لاقي التاريخ ده في اللي قلته.

A quoted sentence cannot invent a month. Nothing is derived, nothing is stamped with today's
date, and the assistant's own turns are never read as a source.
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


HELPER = '''# 3.5.386 (Main 21:03): the visitor's own sentence, quoted. Main's wording, nothing added.
_RD_LEAD = "زي ما قلت: «"
_RD_NONE = "مش لاقي التاريخ ده في اللي قلته."
_RD_ASK = ("امتى", "امتي", "متى", "وقت", "تاريخ", "when")
_RD_SUBJECT = ("امتحان", "معاد", "ميعاد", "موعد", "حجز", "مقابلة", "سفر", "exam", "appointment",
               "booking", "flight")


def _visitor_turns(turns):
    """Only what the visitor typed: an assistant reply is never a source (Main 20:46)."""
    out = []
    try:
        for h in list(turns or []):
            if isinstance(h, dict):
                role = str(h.get("role") or "").strip().lower()
                if role in ("ai", "assistant", "model", "bot"):
                    continue
                out.append(h)
            else:
                out.append(h)
    except Exception:  # noqa: BLE001
        return []
    return out


def _recall_turns(history=None):
    """The visitor's turns, from the body when it has them and the turn state otherwise."""
    try:
        if history:
            return _visitor_turns(history)
    except Exception:  # noqa: BLE001
        pass
    try:
        h = getattr(_TL, "history", None)
        if h:
            return _visitor_turns(h)
    except Exception:  # noqa: BLE001
        pass
    try:
        return _visitor_turns((_TURN.get() or {}).get("history") or [])
    except Exception:  # noqa: BLE001
        return []


def _is_date_ask(msg) -> bool:
    """A question about a date the visitor may already have given."""
    try:
        low = _rel_norm(str(msg or ""))
        if not low:
            return False
        if not any(_rel_norm(w) in low for w in _RD_ASK):
            return False
        return any(_rel_norm(w) in low for w in _RD_SUBJECT)
    except Exception:  # noqa: BLE001
        return False


def _recall_subject_hit(msg, sent) -> bool:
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
        return True


def _recall_date_answer(msg, history=None) -> str:
    """The visitor's own sentence with the date, quoted. Empty when the turn is not that ask."""
    try:
        if not _is_date_ask(msg):
            return ""
        turns = _recall_turns(history)
        for h in reversed(list(turns)):
            text = str(h.get("text") or "") if isinstance(h, dict) else str(h or "")
            if not text.strip():
                continue
            for sent in _re.split(r"(?<=[.!\\u061f\\n])\\s+", text.strip()):
                if not _dv_pairs(sent):
                    continue
                # 3.5.386: the sentence must be about what was asked. «امتى امتحان الكيمياء؟»
                # does not get answered with the physics sentence.
                if not _recall_subject_hit(msg, sent):
                    continue
                return _RD_LEAD + " ".join(sent.split()).strip() + "\\u00bb"
        return _RD_NONE
    except Exception:  # noqa: BLE001 - a reader never costs a reply
        return ""


'''

# 3.5.386: the image chain may already carry _visitor_turns from an earlier step, and the
# boot check refuses duplicate top-level definitions. Define it only when it is missing.
if "def _visitor_turns(" in s:
    _i = HELPER.index("def _visitor_turns(")
    _j = HELPER.index("def _recall_turns(")
    HELPER = HELPER[:_i] + HELPER[_j:]

s = swap("def _dv_guard(answer, history, has_source=False):",
         HELPER + "def _dv_guard(answer, history, has_source=False):", "recall helper")

OLD = '''            try:
                _dv = _dv_guard(_dg, _hist, _dg_src)'''
NEW = '''            # 3.5.386 (Main 21:03): a date the visitor gave is their sentence, quoted. It
            # replaces whatever the reply said about it, because a quote cannot invent a month.
            try:
                _rq = _recall_date_answer(_msg, _hist)
                if _rq:
                    _dg = _rq
            except Exception:  # noqa: BLE001
                _guard_err("webchat:recall_date")
            try:
                _dv = _dv_guard(_dg, _hist, _dg_src)'''
s = swap(OLD, NEW, "recall answer")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.386"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("recall date 3.5.386: the visitor's own sentence, quoted")
