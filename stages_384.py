"""3.5.384 (Main 20:30): the invisible tail block, and the nested fence the dedupe missed.

Two things from the last measurements.

1. The slow-turn log gives the stage list, and it has a hole: after polish_done the next mark
   is impl_done 13.4 seconds later, with nothing in between. That block is bigger than the model
   call and it cannot be aimed at until it has marks. This patch adds them at the boundary
   checks, before the history write, and just before the reply is handed back.

2. The block dedupe missed A's shape: the same fenced block printed three times, two copies
   nested inside another fence. The previous version removed a repeated body but left the
   fences around it, and a nested fence is not a fence to a non-greedy match. This one finds
   every fenced segment with its span and drops the whole segment when its content has already
   appeared, which handles adjacent, nested and repeated-inside-own-fence alike.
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


OLD_DEDUPE = "".join([
    "        a2 = _re.sub(\"\\n{3,}\", \"\\n\\n\", \"\\n\\n\".join(out))\n",
    "        fences = _re.findall(\"```[a-zA-Z0-9]*\\n(.*?)```\", a2, _re.S)\n",
    "        for body in fences:\n",
    "            if not body or len(body.strip()) < 40:\n",
    "                continue\n",
    "            n = a2.count(body)\n",
    "            if n > 1:\n",
    "                a2 = a2.replace(body, \"\", n - 1)\n",
    "        return a2",
])
NEW_DEDUPE = '''        a2 = _re.sub("\\n{3,}", "\\n\\n", "\\n\\n".join(out))
        # 3.5.384 (Main 20:30): a fenced block that repeats, including one nested inside
        # another fence. Whole segments are dropped, not just their bodies, so no empty
        # fences are left behind.
        try:
            seen_bodies, cuts = set(), []
            for _m in _re.finditer("```[a-zA-Z0-9]*\\n(.*?)```", a2, _re.S):
                body = _re.sub("\\s+", " ", _m.group(1) or "").strip()
                if len(body) < 12:
                    continue
                if body in seen_bodies:
                    cuts.append((_m.start(), _m.end()))
                    try:
                        logging.getLogger("omega.webchat").warning(
                            "repeated fenced block removed %s", _evt("dedupe_fence", "WC035"))
                    except Exception:  # noqa: BLE001
                        pass
                else:
                    seen_bodies.add(body)
            for _st, _en in reversed(cuts):
                a2 = a2[:_st] + a2[_en:]
        except Exception:  # noqa: BLE001 - the paragraph pass above already ran
            pass
        return _re.sub("\\n{3,}", "\\n\\n", a2).strip()'''
s = swap(OLD_DEDUPE, NEW_DEDUPE, "dedupe fences")

OLD_STAGE = '''        try:
            _fin_txt = str(answer or "")
            _fin_short = _visible_len(_fin_txt) < 220'''
NEW_STAGE = '''        _stage("boundary")  # 3.5.384: the marks that were missing from the tail
        try:
            _fin_txt = str(answer or "")
            _fin_short = _visible_len(_fin_txt) < 220'''
s = swap(OLD_STAGE, NEW_STAGE, "boundary stage")

OLD_RET = '''        # 3.4.818 (Main 04:38): the client measured 9.9s for a reply the news legs built in
        # 2.2s. The whole request is timed here so the gap is a number, not a guess.'''
NEW_RET = '''        _stage("pre_return")  # 3.5.384: what is left between the boundary and the handback
        # 3.4.818 (Main 04:38): the client measured 9.9s for a reply the news legs built in
        # 2.2s. The whole request is timed here so the gap is a number, not a guess.'''
s = swap(OLD_RET, NEW_RET, "pre_return stage")



# ---- 3.5.384 (Main 20:30): the guard and the model must read the same conversation ----------
TURN_HIST = '''# 3.5.384: one conversation, read the same way by the guards and the model. The request
# body carries a history list, but it arrives empty on the real page, while the model reads the
# server-side turn state. Two components believing different things about one conversation is
# the reason the date guard never had the date it was supposed to carry.
def _turn_history(history=None):
    try:
        if history:
            return history
    except Exception:  # noqa: BLE001
        pass
    try:
        h = getattr(_TL, "history", None)
        if h:
            return h
    except Exception:  # noqa: BLE001
        pass
    try:
        return (_TURN.get() or {}).get("history") or []
    except Exception:  # noqa: BLE001
        return []


'''

s = swap("def _dv_guard(answer, history, has_source=False):",
         TURN_HIST + "def _dv_guard(answer, history, has_source=False):", "turn history")

s = swap('''def _dv_guard(answer, history, has_source=False):
    """Carry the visitor's own month onto a date in the reply, and never invent one."""
    try:''', '''def _dv_guard(answer, history, has_source=False):
    """Carry the visitor's own month onto a date in the reply, and never invent one."""
    try:
        history = _turn_history(history)''', "dv_guard body")

s = swap('''def _recall_ask(msg, history=None) -> bool:
    """True when the question is about a detail the loaded conversation already holds."""
    try:''', '''def _recall_ask(msg, history=None) -> bool:
    """True when the question is about a detail the loaded conversation already holds."""
    try:
        history = _turn_history(history)''', "recall body")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.384"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("stages 3.5.384: tail marks, nested fence dedupe, one history for guards and model")
