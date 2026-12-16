"""3.5.500 (Main 15:05): the dry gate must not outlive the cooling that set it.

One real provider failure at 12:58:57 set a 120-second gate, and the next three plain
questions were answered with the gave-up line in 1.77-2.21s, leg=/ and cooling_models=0,
because the gate was trusted without looking at the providers again. _pool_dry() now
re-checks the state the gate stands for, and WC040 carries the gate's remaining seconds so
the two numbers can never disagree again.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

OLD = 'def _pool_dry() -> bool:\n    """True when the gate is on, or every pool member and both single-key legs are cooling."""\n    now = _time.time()\n    if float(_DRY_GATE["until"] or 0.0) > now:\n        return True\n    try:\n        st = _POOL.get("state") or {}\n        if st and all(float(v.get("down_until") or 0.0) > now for v in st.values()):\n            if (float(_PROV.get("gemini_down_until") or 0.0) > now\n                    and float(_PROV.get("groq_down_until") or 0.0) > now):\n                _dry_gate_set(120.0, "pool and legs cooling")\n                return True\n    except Exception:  # noqa: BLE001 - a health guess must never cost an answer\n        _guard_err("dry_gate")\n    return False\n'
NEW = 'def _pool_cooling(now: float) -> bool:\n    """3.5.500 (Main 15:05): the state the dry gate stands for, checked on its own.\n\n    The gate used to be trusted for its full 120 seconds without looking at the providers\n    again. Measured on 3.5.498: one real failure at 12:58:57 set the gate, and the next three\n    plain questions at 13:00:47, 13:00:52 and 13:00:56 were answered with the gave-up line in\n    1.77-2.21s, leg=/ and cooling_models=0 - the cooldowns had expired while the gate had not.\n    """\n    try:\n        st = _POOL.get("state") or {}\n        if st and all(float(v.get("down_until") or 0.0) > now for v in st.values()):\n            if (float(_PROV.get("gemini_down_until") or 0.0) > now\n                    and float(_PROV.get("groq_down_until") or 0.0) > now):\n                return True\n    except Exception:  # noqa: BLE001 - a health guess must never cost an answer\n        _guard_err("dry_gate")\n        return False\n    return False\n\n\ndef _pool_dry() -> bool:\n    """True when the gate is on and its condition still holds, or every leg is cooling."""\n    now = _time.time()\n    if float(_DRY_GATE["until"] or 0.0) > now:\n        # 3.5.500: re-check instead of trusting the clock. A gate that outlives the cooling it\n        # was set for is the product telling a customer it could not answer, with no leg tried.\n        if _pool_cooling(now):\n            return True\n        _DRY_GATE["until"] = 0.0\n        _DRY_GATE["cleared"] = now\n        return False\n    if _pool_cooling(now):\n        _dry_gate_set(120.0, "pool and legs cooling")\n        return True\n    return False\n'
OLD_LOG = '        logging.getLogger("omega.webchat").warning(\n            "gave_up why=%s spent=%.2fs stage=%s leg=%s/%s cooling_models=%d %s",'
NEW_LOG = '        _gate_left = max(0, int(round(float(_DRY_GATE.get("until") or 0.0) - _now)))\n        logging.getLogger("omega.webchat").warning(\n            "gave_up why=%s spent=%.2fs stage=%s leg=%s/%s cooling_models=%d dry_gate_s=%d %s",'
OLD_ARGS = '            _cooling, _evt("gave_up", "WC040"))'
NEW_ARGS = '            _cooling, _gate_left, _evt("gave_up", "WC040"))'

assert s.count(OLD) == 1, "pool_dry body found %d times" % s.count(OLD)
assert s.count(OLD_LOG) == 1, "wc040 line found %d times" % s.count(OLD_LOG)
assert s.count(OLD_ARGS) == 1, "wc040 args found %d times" % s.count(OLD_ARGS)
assert s.count('VERSION = "3.5.499"') == 1, "version anchor missing"

s = s.replace(OLD, NEW).replace(OLD_LOG, NEW_LOG).replace(OLD_ARGS, NEW_ARGS)
s = s.replace('VERSION = "3.5.499"', 'VERSION = "3.5.500"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: dry gate re-checks, version 3.5.500" % path)
