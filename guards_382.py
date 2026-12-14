"""3.5.382 (Main 19:43): the rules that must be true are enforced at the exit, not asked for.

Three runs of the same question disagreed: the how-first answer appeared on 3.5.375, vanished on
3.5.378, came back on 3.5.379, and was gone again on 3.5.380. A prompt rule the model applies
when it feels like it is not a rule. This patch moves the two parts that can be decided
mechanically onto the finished reply, where they cannot be skipped: a greeting opener is trimmed
to the first substantive sentence, and a block repeated inside one reply is deduplicated. The
how-to rewrite is not here: at the exit there are no steps to put first, so it needs a bounded
retry with a steps-only instruction and ships with its cost measured. A guard that cannot decide
leaves the answer alone.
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


HELPER = '# 3.5.382 (Main 19:43): two shapes the model keeps producing whatever the prompt says, taken\n# off the finished reply instead. Both are conservative: they only act when the answer is\n# clearly wrong, and they never empty a reply.\n_GREET_OPEN = _re.compile(\n    "^\\s*(?:يا\\s+)?(?:أهلا|أهلاً|منور|يا غالي|أهلاً بيك|أهلا بيك|يا صاحبي)", _re.I)\n\n\ndef _greet_trim(answer):\n    """Drop an opening greeting sentence, but never the whole reply."""\n    try:\n        a = str(answer or "")\n        if not a.strip():\n            return a\n        parts = _re.split("(?<=[.!؟\\n])\\s+", a.strip(), maxsplit=1)\n        if len(parts) != 2:\n            return a\n        first, rest = parts[0].strip(), parts[1].strip()\n        if len(first) > 40 or len(rest) < 12:\n            return a\n        if _GREET_OPEN.match(first):\n            try:\n                logging.getLogger("omega.webchat").warning(\n                    "greeting opener trimmed %s", _evt("greet_trim", "WC032"))\n            except Exception:  # noqa: BLE001\n                pass\n            return rest\n        return a\n    except Exception:  # noqa: BLE001 - a guard never fails a turn\n        return answer\n\n\ndef _dedupe_blocks(answer):\n    """Keep the first copy of any block that repeats inside the same reply."""\n    try:\n        a = str(answer or "")\n        if len(a) < 80:\n            return a\n        paras = _re.split("(?<=\\n)\\s*\\n", a)\n        seen, out = set(), []\n        for para in paras:\n            key = _re.sub("\\s+", " ", para).strip()\n            if len(key) >= 20:\n                if key in seen:\n                    try:\n                        logging.getLogger("omega.webchat").warning(\n                            "repeated block removed %s", _evt("dedupe_block", "WC033"))\n                    except Exception:  # noqa: BLE001\n                        pass\n                    continue\n                seen.add(key)\n            out.append(para)\n        a2 = _re.sub("\\n{3,}", "\\n\\n", "\\n\\n".join(out))\n        fences = _re.findall("```[a-zA-Z0-9]*\\n(.*?)```", a2, _re.S)\n        for body in fences:\n            if not body or len(body.strip()) < 40:\n                continue\n            n = a2.count(body)\n            if n > 1:\n                a2 = a2.replace(body, "", n - 1)\n        return a2\n    except Exception:  # noqa: BLE001\n        return answer\n\n\n'

s = swap("def _dg_guard(question, answer, has_source=False, history=None):",
         HELPER + "def _dg_guard(question, answer, has_source=False, history=None):",
         "dg guard def")

OLD = """            try:
                _dv = _dv_guard(_dg, _hist, _dg_src)"""
NEW = """            # 3.5.382: the two shapes the model keeps producing, taken off the finished reply.
            try:
                _dg = _greet_trim(_dg)
                _dg = _dedupe_blocks(_dg)
            except Exception:  # noqa: BLE001
                _guard_err("webchat:exit_shape")
            try:
                _dv = _dv_guard(_dg, _hist, _dg_src)"""
s = swap(OLD, NEW, "dv call")

OLD2 = """        hist = _dv_hist_pairs(history)
        if not hist:
            return a"""
NEW2 = """        hist = _dv_hist_pairs(history)
        try:
            logging.getLogger("omega.webchat").info(
                "date verbatim guard: hist_turns=" + str(len(list(history or [])))
                + " pairs=" + str(len(hist)) + " " + str(_evt("dv_seen", "WC034")))
        except Exception:  # noqa: BLE001
            pass
        if not hist:
            return a"""
s = swap(OLD2, NEW2, "dv diagnostic")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.382"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched " + str(nv) + " times")
io.open(p, "w", encoding="utf-8").write(s)
print("guards 3.5.382: greeting trim, block dedupe, date guard diagnostic")
