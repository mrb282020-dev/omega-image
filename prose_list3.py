"""3.5.316: the list-to-prose pass stops depending on the visitor's message.

3.5.315 applied the pass in two places and the live answers were still numbered. Both places
gate on the visitor's message, and the message reads back empty on this route (the body is
consumed before the wrapper sees it), so both gates closed. This version decides from the
answer alone:

  * Arabic, no code fence, two to four numbered lines, nothing else;
  * no money and no year;
  * no step wording in the answer itself (أول حاجة، بعد كده، بعدين، ثم، الخطوة، خطوات، اسكب، هتسخن) -
    a real step list keeps its numbers.

The message is still passed in, and when it is present it is used exactly as before.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.315"', 'VERSION = "3.5.316"', "version")

start = 'def _de_list(msg, ans):'
end = 'async def _webchat_impl(request: Request):'
i = s.find(start)
j = s.find(end)
if i < 0 or j < 0 or j <= i:
    raise SystemExit("helper block not found")

new_block = (
    'def _de_list(msg, ans):\n'
    '    """3.5.316: a short numbered list in an explanation reads as prose.\n'
    '\n'
    '    The decision is made from the answer, because the visitor\'s message reads back empty\n'
    '    on this route. A real step list keeps its numbers: the step words below protect it.\n'
    '    """\n'
    '    s = str(ans or "").strip()\n'
    '    if not s or "```" in s:\n'
    '        return ans\n'
    '    if not _re.search(r"[\\u0600-\\u06FF]", s):\n'
    '        return ans\n'
    '    if len(_re.findall(r"(?m)^\\s*\\d{1,2}\\s*[.)\\-]\\s*", s)) < 2:\n'
    '        return ans\n'
    '    if _re.search(r"\\d+\\s*(?:\u062c\u0646\u064a\u0647|\u062c\\.\u0645|\u062f\u0648\u0644\u0627\u0631)|(?:19|20)\\d\\d", s):\n'
    '        return ans\n'
    '    _steppy = ("\u0623\u0648\u0644 \u062d\u0627\u062c\u0629", "\u0627\u0648\u0644 \u062d\u0627\u062c\u0629", "\u0623\u0648\u0644 \u062e\u0637\u0648\u0629", "\u0628\u0639\u062f \u0643\u062f\u0647", "\u0628\u0639\u062f\u064a\u0646",\n'
    '               "\u062b\u0645 ", "\u0627\u0644\u062e\u0637\u0648\u0629", "\u062e\u0637\u0648\u0627\u062a", "\u0627\u0633\u0643\u0628", "\u0647\u062a\u0633\u062e\u0646", "\u0627\u063a\u0644\u064a")\n'
    '    if any(w in s for w in _steppy):\n'
    '        return ans\n'
    '    low = str(msg or "")\n'
    '    if low and any(w in low for w in ("\u0625\u0632\u0627\u064a", "\u0627\u0632\u0627\u064a", "\u062e\u0637\u0648\u0627\u062a", "\u062e\u0637\u0648\u0629")):\n'
    '        return ans\n'
    '    _flat = _re.sub(r"(?m)^\\s*\\d{1,2}\\s*[.)\\-]\\s*", "", s)\n'
    '    _lines = [l.strip() for l in _flat.split("\\n") if l.strip()]\n'
    '    if not (2 <= len(_lines) <= 4):\n'
    '        return ans\n'
    '    _out = " ".join((l if l.endswith((".", "!", "\u061f", ":")) else l + ".") for l in _lines)\n'
    '    return _out.strip()\n'
    '\n'
    '\n'
)
s = s[:i] + new_block + s[j:]

s = swap('_STYLE_VERSION = 8', '_STYLE_VERSION = 9', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
