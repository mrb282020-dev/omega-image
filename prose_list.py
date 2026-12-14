"""3.5.314: a short numbered list in an explanation becomes plain sentences.

Three prompt attempts (3.5.311 house style, 3.5.312 last word in the prompt, 3.5.313 the
missing default shape rule) shortened the answers and made them more Egyptian, but the numbered
list survived all three. This is the deterministic pass instead: when the visitor asked for an
explanation, and the answer is a short numbered list, the numbers come off and the items become
sentences.

It never touches: a step list (the visitor asked how to do something), a list of options, an
answer with code, an answer carrying money or a year, or an English answer.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.313"', 'VERSION = "3.5.314"', "version")

helper = (
    'def _de_list(msg, ans):\n'
    '    """3.5.314: a short numbered list in an explanation reads as prose.\n'
    '\n'
    '    Only for an Arabic explanation with two to four numbered items, and never for steps,\n'
    '    options, code, money or dates. The words are the model\'s own; only the markers go.\n'
    '    """\n'
    '    try:\n'
    '        s = str(ans or "").strip()\n'
    '        if not s or "```" in s or not _re.search(r"[\\u0600-\\u06FF]", s):\n'
    '            return ans\n'
    '        lines = [l.strip() for l in s.split("\\n") if l.strip()]\n'
    '        if not (2 <= len(lines) <= 4):\n'
    '            return ans\n'
    '        items = []\n'
    '        for l in lines:\n'
    '            m = _re.match(r"^(\\d{1,2})\\s*[.)\\-]\\s*(.+)$", l)\n'
    '            if not m:\n'
    '                return ans\n'
    '            items.append(m.group(2).strip())\n'
    '        low = str(msg or "")\n'
    '        if any(w in low for w in ("\u0625\u0632\u0627\u064a", "\u0627\u0632\u0627\u064a", "\u062e\u0637\u0648\u0627\u062a", "\u062e\u0637\u0648\u0629", "\u0623\u0639\u0645\u0644", "\u0627\u0639\u0645\u0644",\n'
    '                                  "\u0623\u0637\u0628\u062e", "\u0627\u0637\u0628\u062e", "\u0623\u062d\u0636\u0631", "\u0627\u062d\u0636\u0631", "\u0623\u0639\u0645\u0644\u0647\u0627")):\n'
    '            return ans\n'
    '        if not any(w in low for w in ("\u0627\u0634\u0631\u062d", "\u0625\u064a\u0647 \u0647\u0648", "\u0627\u064a\u0647 \u0647\u0648", "\u0625\u064a\u0647 \u0627\u0644\u0641\u0631\u0642", "\u0627\u064a\u0647 \u0627\u0644\u0641\u0631\u0642",\n'
    '                                     "\u064a\u0639\u0646\u064a \u0625\u064a\u0647", "\u064a\u0639\u0646\u0649 \u0627\u064a\u0647", "\u0628\u0628\u0633\u0627\u0637\u0629", "\u0639\u0631\u0641\u0646\u064a", "\u0625\u064a\u0647 \u0645\u0639\u0646\u0649")):\n'
    '            return ans\n'
    '        if _re.search(r"\\d+\\s*(?:\u062c\u0646\u064a\u0647|\u062c\\.\u0645|\u062f\u0648\u0644\u0627\u0631)|(?:19|20)\\d\\d", s):\n'
    '            return ans\n'
    '        return " ".join((i if i.endswith(("." , "!", "\u061f", ":")) else i + ".") for i in items)\n'
    '    except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '        return ans\n'
    '\n'
    '\n'
)
s = swap('async def _webchat_impl(request: Request):\n', helper + 'async def _webchat_impl(request: Request):\n', "helper")

old_hook = (
    '            if str(_n or "").strip() and str(_n).strip() != _a.strip():\n'
    '                res = dict(res)\n'
    '                res["answer"] = _n\n'
    '                res["sources"] = []\n'
    '                res["estimate"] = True\n'
)
new_hook = old_hook + (
    '            _p = _de_list(_msg, res.get("answer") or "")\n'
    '            if _p and str(_p) != str(res.get("answer") or ""):\n'
    '                res = dict(res)\n'
    '                res["answer"] = _p\n'
)
s = swap(old_hook, new_hook, "hook")

s = swap('_STYLE_VERSION = 6', '_STYLE_VERSION = 7', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
