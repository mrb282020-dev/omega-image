"""3.5.337: short chat turns skip the planner model call, and a streamed turn reports its stages.

Measured on 3.5.335: /api/webchat/stream sends headers in 1.8-6.8s and the first text at
6.2-7.0s. The front half is the cost now. The biggest avoidable piece is that every turn where
the visitor has not touched the search toggle runs _plan_search - a model call with up to an 8s
budget - before the answer leg is even asked. A 20-character greeting does not need it.

What this patch does:
  1. a short conversational message (<= 60 chars, no digit, no plan/price/news/attribute/how-to
     ask, no live check) skips the planner entirely: the default plan (no search) is used, the
     answer leg starts immediately;
  2. every stage the turn passes through is pushed to the stream as a "stage" event with its
     elapsed milliseconds, and an "open" stage is sent as soon as the stream starts - so the
     next measurement names the stage that costs the seconds instead of guessing.

Applies after 3.5.336 (fix6_stream_json.py).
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


# 1) the planner is skipped for a short conversational turn --------------------------------
s = swap(
    '    if _auto_search:\n'
    '        # The visitor has not touched the search toggle: let the planner decide whether\n'
    '        # this question needs live sources, so prices and news do not get a refusal.\n'
    '        try:\n',
    '    # 3.5.337: a short conversational turn does not need the planner\'s model call. The\n'
    '    # planner is the first thing every untoggled turn paid for (up to 8s), before the\n'
    '    # answer leg was even asked. Anything that might need a live source keeps it.\n'
    '    try:\n'
    '        _qmsg = str(msg or "").strip()\n'
    '        _quick_turn = bool(_qmsg) and len(_qmsg) <= 60 \\\n'
    '            and not _needs_live_check(_qmsg) and not _plan_ask(_qmsg) \\\n'
    '            and not _price_word(_qmsg) and not _ei_news(_qmsg, None) \\\n'
    '            and not _attr_kind(_qmsg) and not _howto_ask(_qmsg) \\\n'
    '            and not _re.search(r"\\d", _qmsg)\n'
    '    except Exception:  # noqa: BLE001 - an unknown turn keeps the planner\n'
    '        _quick_turn = False\n'
    '    if _auto_search and _quick_turn:\n'
    '        _auto_search = False\n'
    '        _planned = dict(_CHAT_PLAN)\n'
    '        try:\n'
    '            _t4q = _TURN.get()\n'
    '            if isinstance(_t4q, dict):\n'
    '                _t4q["t_plan"] = _time.time()\n'
    '                _t4q["quick_turn"] = True\n'
    '        except Exception:  # noqa: BLE001 - timing never costs a reply\n'
    '            pass\n'
    '    if _auto_search:\n'
    '        # The visitor has not touched the search toggle: let the planner decide whether\n'
    '        # this question needs live sources, so prices and news do not get a refusal.\n'
    '        try:\n',
    "quick-turn")

# 2) stage events on the stream -------------------------------------------------------------
s = swap(
    'def _stage(name: str) -> None:\n'
    '    """Where the request was when it ran out of time. Read by the busy log line."""\n'
    '    _BUSY_LOG["stage"] = name\n'
    '    try:\n'
    '        _tt = _TURN.get()\n'
    '        if isinstance(_tt, dict):\n'
    '            _tt.setdefault("stages", []).append((name, _time.time()))\n'
    '    except Exception:  # noqa: BLE001 - a stage note never costs a reply\n'
    '        pass\n',
    'def _stage(name: str) -> None:\n'
    '    """Where the request was when it ran out of time. Read by the busy log line.\n'
    '\n'
    '    3.5.337: a streamed turn also reports each stage to the page, with the milliseconds\n'
    '    since the request arrived, so the wait is attributable instead of felt.\n'
    '    """\n'
    '    _BUSY_LOG["stage"] = name\n'
    '    try:\n'
    '        _tt = _TURN.get()\n'
    '        if isinstance(_tt, dict):\n'
    '            _tt.setdefault("stages", []).append((name, _time.time()))\n'
    '            _sk = _tt.get("stream")\n'
    '            if isinstance(_sk, dict) and _sk.get("q") is not None:\n'
    '                _t0s = float(_tt.get("t_req") or 0.0) or \\\n'
    '                    float(((_tt.get("stages") or [("", _time.time())])[0][1]))\n'
    '                try:\n'
    '                    _sk["loop"].call_soon_threadsafe(\n'
    '                        _sk["q"].put_nowait,\n'
    '                        {"t": "stage", "n": name,\n'
    '                         "ms": int((_time.time() - _t0s) * 1000)})\n'
    '                except Exception:  # noqa: BLE001 - a stage never costs a reply\n'
    '                    pass\n'
    '    except Exception:  # noqa: BLE001 - a stage note never costs a reply\n'
    '        pass\n',
    "stage-events")

s = swap(
    '    _turn = {}\n'
    '    try:\n'
    '        _turn["stream"] = _stream_sink()\n',
    '    _turn = {}\n'
    '    _turn["t_req"] = _t0\n'
    '    try:\n'
    '        _turn["stream"] = _stream_sink()\n',
    "turn-t0")

s = swap(
    '    async def _events():\n'
    '        yield ": omega\\n\\n"\n',
    '    async def _events():\n'
    '        yield ": omega\\n\\n"\n'
    '        yield "data: " + json.dumps({"t": "stage", "n": "open", "ms": 0}) + "\\n\\n"\n',
    "open-stage")

s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.337"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.337 (quick turn + stage timings)")
