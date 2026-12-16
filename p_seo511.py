"""3.5.511: a built page always has a description, once, and it is never the brief."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

HELPER = 'def _cl_page_desc(c, name, tag) -> str:\n    """3.5.511 (Main 17:04): the page always has a description, and it is never the brief.\n\n    3.5.503 stopped the brief being used as the tagline, which was right - but the head only\n    wrote a description when a tagline existed, so exactly the pages whose tagline was blanked\n    shipped with no meta description, no og:description and no twitter:description at all. The\n    order here is the client\'s own words first: the tagline, then their about line, and only\n    when both are absent a plain line from the name and the trade. The brief itself is never a\n    description, and a value equal to it is treated as absent.\n    """\n    try:\n        _brief = " ".join(str(c.get("_prompt") or "").split())\n        _t = " ".join(str(tag or "").split())\n        if _t and _t != _brief:\n            return _t[:160]\n        _a = " ".join(str(c.get("about") or "").split())\n        if _a and _a != _brief:\n            return _a[:160]\n        _kind = _CL_KIND_AR.get(str(c.get("kind") or ""), "")\n        _nm = " ".join(str(name or "").split())\n        if _nm and _kind:\n            return ("%s — %s" % (_nm, _kind))[:160]\n        return _nm[:160]\n    except Exception:  # noqa: BLE001 - a missing description never costs the page\n        return ""\n\n\n'

i = s.index('def _cl_render(c) -> str:')
s = s[:i] + HELPER + s[i:]

OLD_HEAD = """    out = ['<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">',
           '<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">',
           '<title>%s</title>' % _cl_esc(name)]
    if tag:
        out.append('<meta name=\"description\" content=\"%s\">' % _cl_esc(tag))"""
NEW_HEAD = """    out = ['<!DOCTYPE html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">',
           '<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">',
           '<title>%s</title>' % _cl_esc(name)]
    # 3.5.511: one description, written once, present even when the tagline was blanked.
    _desc = _cl_page_desc(c, name, tag)
    if _desc:
        out.append('<meta name=\"description\" content=\"%s\">' % _cl_esc(_desc))"""
assert s.count(OLD_HEAD) == 1
s = s.replace(OLD_HEAD, NEW_HEAD)

OLD_OG = """    if tag:
        out.append('<meta property=\"og:description\" content=\"%s\">' % _cl_esc(tag))"""
NEW_OG = """    if _desc:
        out.append('<meta property=\"og:description\" content=\"%s\">' % _cl_esc(_desc))"""
assert s.count(OLD_OG) == 1
s = s.replace(OLD_OG, NEW_OG)

OLD_TW = """    if tag:
        out.append('<meta name=\"twitter:description\" content=\"%s\">'
                   % _cl_esc(tag))"""
NEW_TW = """    if _desc:
        out.append('<meta name=\"twitter:description\" content=\"%s\">'
                   % _cl_esc(_desc))"""
assert s.count(OLD_TW) == 1
s = s.replace(OLD_TW, NEW_TW)

assert s.count('VERSION = "3.5.510"') == 1
s = s.replace('VERSION = "3.5.510"', 'VERSION = "3.5.511"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
