"""3.5.507: the pool fallback spends the caller's clock, not the walk's floor."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

OLD = """    try:
        txt = _pool_answer(system, prompt, timeout, max_tokens)
    except Exception as exc:  # noqa: BLE001 - never raise from the fallback
        _guard_err("_groq_answer:2876")"""

NEW = """    try:
%s    except Exception as exc:  # noqa: BLE001 - never raise from the fallback
        _guard_err("_groq_answer:2876")"""

assert s.count(OLD) == 1
s = s.replace(OLD, NEW % "        # 3.5.507 (Main 15:27): the caller's clock, not the walk's floor. A caller that gives this\n        # fallback three seconds got six: _pool_answer plans max(min(timeout*1.5, 10), 6), so a 3s\n        # leg was silently doubled and the pool was the leg that hung 19.30s on a 3s timeout. The\n        # budget is the same number the caller already named; it can only shorten a walk that was\n        # given less than six seconds, never raise one.\n        txt = _pool_answer(system, prompt, timeout, max_tokens, budget=timeout)\n")

assert s.count('VERSION = "3.5.506"') == 1
s = s.replace('VERSION = "3.5.506"', 'VERSION = "3.5.507"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
