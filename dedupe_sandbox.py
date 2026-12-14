"""3.5.309: the sandbox proof paragraph is appended once, never twice.

Measured on 3.5.307, answer to «أهلاً، عايز أتعلم البرمجة، أبدأ منين؟»:
the same sentence and the same fenced output appeared twice at the end of the reply
("شغّلته على ساندبوكس مجاني دلوقتي، وطلع:" + the block, then again).

Both places that append that paragraph now refuse to append it to an answer that already
carries it, so whichever runs second is a no-op. Nothing about splitting, caching or the
answer text itself is touched.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.308"', 'VERSION = "3.5.309"', "version")

# 1. _script_proof: never add the proof to an answer that already has one
old1 = (
    'def _script_proof(msg: str, ans: str) -> str:\n'
    '    """Run a short generated python script on the free runner and say what it actually printed."""\n'
    '    low = (msg or "").lower()\n'
)
new1 = (
    'def _script_proof(msg: str, ans: str) -> str:\n'
    '    """Run a short generated python script on the free runner and say what it actually printed."""\n'
    '    # 3.5.309: this ran over an answer that already carried the proof and the visitor read\n'
    '    # the same paragraph twice. One proof per answer.\n'
    '    if "\u0634\u063a\u0651\u0644\u062a\u0647 \u0639\u0644\u0649 \u0633\u0627\u0646\u062f\u0628\u0648\u0643\u0633 \u0645\u062c\u0627\u0646\u064a" in str(ans or ""):\n'
    '        return ans\n'
    '    low = (msg or "").lower()\n'
)
s = swap(old1, new1, "script_proof")

# 2. _code_run_and_prove: same guard, same reason
old2 = (
    'def _code_run_and_prove(msg: str, ans: str) -> str:\n'
    '    """Run a compiling block and report what it actually printed, in place of a claim."""\n'
    '    code = _code_fence_code(ans)\n'
)
new2 = (
    'def _code_run_and_prove(msg: str, ans: str) -> str:\n'
    '    """Run a compiling block and report what it actually printed, in place of a claim."""\n'
    '    # 3.5.309: one proof per answer, whichever path appends it.\n'
    '    if "\u0634\u063a\u0651\u0644\u062a\u0647 \u0639\u0644\u0649 \u0633\u0627\u0646\u062f\u0628\u0648\u0643\u0633 \u0645\u062c\u0627\u0646\u064a" in str(ans or ""):\n'
    '        return ans\n'
    '    code = _code_fence_code(ans)\n'
)
s = swap(old2, new2, "code_run_and_prove")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
