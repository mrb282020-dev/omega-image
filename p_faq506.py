"""3.5.506: the client's questions render, and the hours print once in the body."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

HELPER = 'def _cl_faq_from_brief(v) -> list:\n    """3.5.506 (Main 15:27): the client\'s own questions, when they arrived as text.\n\n    The renderer only accepted a list of {q, a} dicts, and a build spec carries the FAQ as the\n    client typed it - «بتوصلوا لحد فين؟ - داخل الحي بس.» - so `_cl_list` returned nothing and the\n    page shipped with no questions section at all. The text is the client\'s own words; this only\n    splits it, it never invents a question or an answer.\n    """\n    try:\n        if isinstance(v, list):\n            return [x for x in v if isinstance(x, dict)]\n        _t = " ".join(str(v or "").split())\n        if not _t:\n            return []\n        rows = []\n        for _part in _re.split(r"\\s*(?:\\n|\\||؛)\\s*", _t):\n            _p = _part.strip(" ،-")\n            if not _p:\n                continue\n            _q = _a = ""\n            _m = _re.match(r"^\\s*(?:س|سؤال)\\s*[:：]\\s*(.+?)\\s*(?:ج|جواب)\\s*[:：]\\s*(.+)$", _p)\n            if _m:\n                _q, _a = _m.group(1), _m.group(2)\n            elif " - " in _p:\n                _q, _a = _p.split(" - ", 1)\n            elif "؟" in _p:\n                _i = _p.index("؟") + 1\n                _q, _a = _p[:_i], _p[_i:]\n            if _q and _a:\n                _q = _q.strip(" ،-")\n                _a = _a.strip(" ،-")\n                if _q and _a:\n                    rows.append({"q": _q[:140], "a": _a[:400]})\n        return rows\n    except Exception:  # noqa: BLE001 - a question never costs the page\n        return []\n\n\n'

i = s.index('def _cl_render(c) -> str:')
s = s[:i] + HELPER + s[i:]

OLD_FAQ = """    _faq_rows = []
    for _it in _cl_list(c.get("faq"), 8):
"""
NEW_FAQ = """    _faq_rows = []
    # 3.5.506: a spec carries the FAQ as text; accept both shapes rather than drop the section.
    for _it in _cl_faq_from_brief(c.get("faq"))[:8]:
"""
assert s.count(OLD_FAQ) == 1
s = s.replace(OLD_FAQ, NEW_FAQ)

OLD_H = """    _cta_body = []
    if hours:
        _cta_body.append('<p>%s</p>' % _cl_esc(hours))
    if tel_href or addr:
"""
NEW_H = """    _cta_body = []
    # 3.5.506 (Main 15:27): the hours were printed in the hero (or the #hours section) and again
    # here, directly under it, so the page read the same sentence twice in a row. The footer
    # still carries them; the body carries them once.
    if tel_href or addr:
"""
assert s.count(OLD_H) == 1
s = s.replace(OLD_H, NEW_H)

assert s.count('VERSION = "3.5.505"') == 1
s = s.replace('VERSION = "3.5.505"', 'VERSION = "3.5.506"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
