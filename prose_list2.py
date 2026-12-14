"""3.5.315: the list-to-prose pass, simplified and given a second place to run.

3.5.314 added _de_list and one call in _webchat_impl. The function converts correctly when run
by hand on the exact live answers, but the live replies after 3.5.314 were still numbered, so
either that call never ran or it threw. Rather than guess, this version:

  * replaces the function with a smaller one - strip the markers with one regex, join the
    lines - so there is much less that can throw;
  * remembers the visitor's message in _LAST_MSG so the HTTP handler can use it;
  * applies the pass a second time in the /api/webchat handler, right after the tail-marker
    tidy-up, so a failure in the first place still leaves a working second one.

Same exclusions as before: steps, options, code, money, dates, English.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.314"', 'VERSION = "3.5.315"', "version")

# 1. replace the whole helper with the smaller one
start = 'def _de_list(msg, ans):'
end = 'async def _webchat_impl(request: Request):'
i = s.find(start)
j = s.find(end)
if i < 0 or j < 0 or j <= i:
    raise SystemExit("helper block not found")
old_block = s[i:j]
if old_block.count('_de_list') < 1:
    raise SystemExit("helper block looks wrong")

new_block = (
    '_LAST_MSG = [""]\n'
    '\n'
    '\n'
    'def _de_list(msg, ans):\n'
    '    """3.5.315: a short numbered list in an explanation reads as prose.\n'
    '\n'
    '    Deliberately small: one regex takes the markers off, the lines become one paragraph.\n'
    '    Never for steps, options, code, money, dates or English.\n'
    '    """\n'
    '    s = str(ans or "").strip()\n'
    '    if not s or "```" in s:\n'
    '        return ans\n'
    '    if not _re.search(r"[\\u0600-\\u06FF]", s):\n'
    '        return ans\n'
    '    low = str(msg or "")\n'
    '    if not low:\n'
    '        return ans\n'
    '    _steps = ("\u0625\u0632\u0627\u064a", "\u0627\u0632\u0627\u064a", "\u062e\u0637\u0648\u0627\u062a", "\u062e\u0637\u0648\u0629", "\u0623\u0639\u0645\u0644", "\u0627\u0639\u0645\u0644",\n'
    '              "\u0623\u0637\u0628\u062e", "\u0627\u0637\u0628\u062e", "\u0623\u062d\u0636\u0631", "\u0627\u062d\u0636\u0631", "\u0637\u0631\u064a\u0642\u0629 \u0623\u0639\u0645\u0644")\n'
    '    if any(w in low for w in _steps):\n'
    '        return ans\n'
    '    _why = ("\u0627\u0634\u0631\u062d", "\u0625\u064a\u0647 \u0647\u0648", "\u0627\u064a\u0647 \u0647\u0648", "\u0625\u064a\u0647 \u0627\u0644\u0641\u0631\u0642",\n'
    '            "\u0627\u064a\u0647 \u0627\u0644\u0641\u0631\u0642", "\u064a\u0639\u0646\u064a \u0625\u064a\u0647", "\u064a\u0639\u0646\u0649 \u0627\u064a\u0647", "\u0628\u0628\u0633\u0627\u0637\u0629", "\u0639\u0631\u0641\u0646\u064a",\n'
    '            "\u0625\u064a\u0647 \u0645\u0639\u0646\u0649", "\u0627\u064a\u0647 \u0645\u0639\u0646\u0649")\n'
    '    if not any(w in low for w in _why):\n'
    '        return ans\n'
    '    if _re.search(r"\\d+\\s*(?:\u062c\u0646\u064a\u0647|\u062c\\.\u0645|\u062f\u0648\u0644\u0627\u0631)|(?:19|20)\\d\\d", s):\n'
    '        return ans\n'
    '    if len(_re.findall(r"(?m)^\\s*\\d{1,2}\\s*[.)\\-]\\s*", s)) < 2:\n'
    '        return ans\n'
    '    _flat = _re.sub(r"(?m)^\\s*\\d{1,2}\\s*[.)\\-]\\s*", "", s)\n'
    '    _lines = [l.strip() for l in _flat.split("\\n") if l.strip()]\n'
    '    if not _lines:\n'
    '        return ans\n'
    '    _out = " ".join((l if l.endswith((".", "!", "\u061f", ":")) else l + ".") for l in _lines)\n'
    '    return _out.strip()\n'
    '\n'
    '\n'
)
s = s[:i] + new_block + s[j:]

# 2. remember the message where the handler can read it
old_msg = (
    '        if isinstance(_j, dict):\n'
    '            _msg = str(_j.get("message") or "")\n'
)
new_msg = old_msg + '        _LAST_MSG[0] = _msg\n'
s = swap(old_msg, new_msg, "remember-msg")

# 3. a second place to apply it, in the handler, after the tail tidy-up
old_h = (
    '            if isinstance(resp, dict) and isinstance(resp.get("answer"), str):\n'
    '                resp["answer"] = _strip_tail_marker(resp["answer"])\n'
    '        except Exception:  # noqa: BLE001 - a reply is never lost to a tidy-up\n'
    '            pass\n'
)
new_h = (
    '            if isinstance(resp, dict) and isinstance(resp.get("answer"), str):\n'
    '                resp["answer"] = _strip_tail_marker(resp["answer"])\n'
    '                # 3.5.315: second chance for the list-to-prose pass, right where the answer\n'
    '                # leaves the route.\n'
    '                try:\n'
    '                    resp["answer"] = _de_list(_LAST_MSG[0], resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
    '        except Exception:  # noqa: BLE001 - a reply is never lost to a tidy-up\n'
    '            pass\n'
)
s = swap(old_h, new_h, "handler-hook")

s = swap('_STYLE_VERSION = 7', '_STYLE_VERSION = 8', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
