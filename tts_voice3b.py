"""3.5.325: only the edge leg is remembered.

Measured on 3.5.324: shakir fell to the gemini leg once (the edge leg was dry for that
request), and the gemini clip was then stored in the memo under the key for shakir. Every
later request for shakir in that hour got the same gemini audio back, so the character kept
a voice nobody asked for. Gemini speaks one fixed voice (Kore), so a gemini clip under a
named character is always the wrong audio. The memo now records an edge clip only; a
fallback is spoken once and retried next time.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


# The exact prior version is not assumed: the build cache can leave an earlier layer's
# value in place, so the line is matched by shape and must match exactly once.
s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.325"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '        _TTS_MEMO[_ckey] = (wav, mime, _leg)\n',
    '        if _leg == "edge":   # 3.5.325: only the voice asked for is remembered\n'
    '            _TTS_MEMO[_ckey] = (wav, mime, _leg)\n',
    "memo-edge-only",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.325")
