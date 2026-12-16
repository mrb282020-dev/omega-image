"""3.5.503 (Main 15:28): the brief is never printed as the line under the h1.

A build spec carries no `_prompt`, and the 3.4.641 guard blanks a brief-derived tagline only by
comparing it with `_prompt` - so on page 0906ed77270cb035 the instruction itself became the
description and the paragraph under the h1 («اعمل مطعم، وتوصيل داخل الحي، المنتجات والأسعار زي
ما هي بالظبط...»). The same guard now also judges a tagline on its own words when there is no
prompt to compare against, and the spec's own `desc` wins outright.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

OLD_GUARD = '    try:\n        _pn = " ".join(str(c.get("_prompt") or "").split())\n        _tn = " ".join(str(tag or "").split())\n        if _pn and _tn and (_tn == _pn or _pn in _tn\n                            or (_tn in _pn and len(_tn) >= max(12, int(0.6 * len(_pn))))):\n            tag = ""\n    except Exception:  # noqa: BLE001 - a guard never costs the page\n        pass\n'
NEW_GUARD = '    try:\n        _pn = " ".join(str(c.get("_prompt") or "").split())\n        _tn = " ".join(str(tag or "").split())\n        if _pn and _tn and (_tn == _pn or _pn in _tn\n                            or (_tn in _pn and len(_tn) >= max(12, int(0.6 * len(_pn))))):\n            tag = ""\n        elif _tn and not _pn:\n            # 3.5.503 (Main 15:28): a build spec carries no _prompt, so the guard above never\n            # fired and the brief itself was printed as the line under the h1 - page\n            # 0906ed77270cb035 reads «اعمل مطعم، وتوصيل داخل الحي، المنتجات والأسعار زي ما هي\n            # بالظبط...». With no prompt to compare against, judge the tagline on its own words:\n            # an instruction is never copy.\n            _ds = " ".join(str(c.get("desc") or "").split())\n            if _tn == _ds or _cl_tag_is_instruction(_tn):\n                tag = ""\n    except Exception:  # noqa: BLE001 - a guard never costs the page\n        pass\n'
HELPER = 'def _cl_tag_is_instruction(t) -> str:\n    """True when a page\'s tagline is the client\'s instruction rather than a description.\n\n    3.5.503 (Main 15:28): the guard that blanks a brief-derived tagline compares it with\n    `_prompt`, and a build spec has no `_prompt` at all, so the brief reached the page as the\n    line under the h1. These are the words a client uses to ask for a page, never words a\n    customer should read on one.\n    """\n    _t = " ".join(str(t or "").split())\n    if not _t:\n        return False\n    for _w in ("اعمل", "اعملي", "اعمللي", "صمم", "صممي", "ابني", "ابنلي", "انشئ", "أنشئ",\n               "جهز", "جهزلي", "عايز", "عاوز", "محتاج", "ممكن تعمل", "زي ما هي", "زي ما هو",\n               "بالظبط", "أسئلة شائعة:", "المنتجات والأسعار"):\n        if _w in _t:\n            return True\n    return False\n\n\n'
ANCHOR = "def _cl_render(c) -> str:"

assert s.count(OLD_GUARD) == 1, "tag guard found %d times" % s.count(OLD_GUARD)
assert s.count(ANCHOR) == 1, "_cl_render anchor missing"
assert s.count('VERSION = "3.5.502"') == 1, "version anchor missing"
s = s.replace(OLD_GUARD, NEW_GUARD)
i = s.index(ANCHOR)
s = s[:i] + HELPER + s[i:]
s = s.replace('VERSION = "3.5.502"', 'VERSION = "3.5.503"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: brief is never copy, version 3.5.503" % path)
