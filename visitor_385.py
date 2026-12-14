"""3.5.385 (Main 20:46): a guard reads only what the visitor said.

3.5.384 gave the guards the server-side turn history so the date would be available at all. It
made the date worse: five runs on it produced «27 ديسمبر» twice, an unrelated country's exam
calendar once, and a refusal once, against 2 of 3 correct on 3.5.383. The reason is circularity.
The server-side history includes the assistant's own earlier replies, `_dv_guard` takes the first
day/month pair it sees for a day, and so a wrong month the assistant produced once becomes the
source for the next reply's month.

Main's rule, and it is the right one: a guard may take facts from visitor turns only. Never from
an assistant turn, never from a previous reply, whatever label the history carries.

This patch filters at the single place the guards read history, so every guard inherits it: the
date guard, the day-word rule and the recall test all see the visitor's own words and nothing the
assistant wrote.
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


OLD = '''def _turn_history(history=None):
    try:
        if history:
            return history'''
NEW = '''def _visitor_turns(turns):
    """Only what the visitor typed. 3.5.385 (Main 20:46): an assistant reply is not a source."""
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
    except Exception:  # noqa: BLE001 - an unreadable turn is simply not used
        return []
    return out


def _turn_history(history=None):
    try:
        if history:
            return _visitor_turns(history)'''
s = swap(OLD, NEW, "turn history filter")

OLD2 = '''    try:
        h = getattr(_TL, "history", None)
        if h:
            return h'''
NEW2 = '''    try:
        h = getattr(_TL, "history", None)
        if h:
            return _visitor_turns(h)'''
s = swap(OLD2, NEW2, "TL history filter")

OLD3 = '''    try:
        return (_TURN.get() or {}).get("history") or []'''
NEW3 = '''    try:
        return _visitor_turns((_TURN.get() or {}).get("history") or [])'''
s = swap(OLD3, NEW3, "turn dict filter")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.385"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("visitor 3.5.385: guards read visitor turns only")
