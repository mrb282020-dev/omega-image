"""3.5.338: name the stages inside the front half, so the seconds are attributable.

Measured on 3.5.337 with the stage events: the stream opens at 0 ms by the app's own clock, the
answer leg starts at 3981-5748 ms, and the first token lands ~2 s after that. So 4 to 6 seconds
are spent between "the request is in the app" and "the answer leg begins", and the stage events
added in 3.5.337 only marked "core" at the end of it.

This patch adds a marker at each early gate - gate (queue + daily count), body (parse), hist
(conversation), pre (recall/memory/source map), fx (rate/translate) - plus plan. Nothing changes
behaviour: it is the same `_stage()` call the file already uses, so the next probe prints the
breakdown instead of a single 5-second block.

Applies after 3.5.337 (fix7_front_half.py).
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %s matched %d times, expected %d" % (tag, n, count))
    return s.replace(old, new)


# 1) the gate, once the turn dict exists
s = swap(
    '    _tok = _TURN.set(_turn)\n',
    '    _tok = _TURN.set(_turn)\n'
    '    _stage("gate")\n',
    "stage-gate")

# 2) the body, once it is parsed
s = swap(
    '        return JSONResponse({"error": "الرسالة لازم تكون نص."}, status_code=422)\n'
    '    msg = str(body.get("message") or "").strip()\n',
    '        return JSONResponse({"error": "الرسالة لازم تكون نص."}, status_code=422)\n'
    '    msg = str(body.get("message") or "").strip()\n'
    '    _stage("body")\n',
    "stage-body")

# 3) the conversation, before recall reads it
s = swap(
    '    if _mem_recall(msg):\n',
    '    _stage("hist")\n'
    '    if _mem_recall(msg):\n',
    "stage-hist")

# 4) before the planner decides anything
s = swap(
    '    _planned = None\n'
    '    if _auto_search and (_recap_ask(msg) or _mem_recall(msg)\n',
    '    _stage("pre")\n'
    '    _planned = None\n'
    '    if _auto_search and (_recap_ask(msg) or _mem_recall(msg)\n',
    "stage-pre")

# 5) the planner's own end, when it ran
s = swap(
    '            want_search = bool((_planned or {}).get("needs_search"))\n',
    '            want_search = bool((_planned or {}).get("needs_search"))\n'
    '            _stage("plan")\n',
    "stage-plan")

# 6) after the rate/translate legs, before the answer core
s = swap(
    '    try:\n'
    '        _trl = _translate_run(msg)\n',
    '    _stage("fx")\n'
    '    try:\n'
    '        _trl = _translate_run(msg)\n',
    "stage-fx")

s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.338"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.338 (front-half stage markers)")
