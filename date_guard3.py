"""3.5.365: a sourced answer is recognised even when the sources arrive later in the turn.

Main (14 Dec 16:12) reported a sourced price being deleted by the guard while its citation
card stayed. 3.5.364 made the guard keep a number when the turn carries a source, but it read
`res["sources"]`, and on the source path the answer is built by `_tool_reply` with an empty
sources list; the cards are attached further out. So the guard still saw "no source" and still
deleted the price.

This makes the test look at what the turn actually has: the sources list, a citation marker in
the answer itself ([1], [2] ...), or a tool that by definition answers from sources
(source_map / web_search). A date or countdown the visitor never gave is still removed either
way; only the number rule gets the wider source test.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.365"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '            _dg = _dg_guard(_msg, res["answer"], bool(res.get("sources")))\n',
    '            # 3.5.365 (Main 16:12): the cards are attached further out than this wrapper,\n'
    '            # and the source path builds its answer with an empty list, so "no source" was\n'
    '            # the wrong test. A citation in the text or a source-bearing tool counts too.\n'
    '            _dg_src = (bool(res.get("sources"))\n'
    '                       or bool(_re.search(r"\\[\\d{1,2}\\]", str(res.get("answer") or "")))\n'
    '                       or str(res.get("tool") or "") in ("source_map", "web_search", "search",\n'
    '                                                         "news", "wiki"))\n'
    '            _dg = _dg_guard(_msg, res["answer"], _dg_src)\n',
    "dg3-source",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.365 (sourced answers survive the guard on the source path too)")
