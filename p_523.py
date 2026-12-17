"""3.5.523: the memory report's two markers and its swallowed closing line, and 410/411.

Main 09:13 today, four items, all stacked for the January image:

1. The closing line of the memory report ran onto the last row. The report string already has a
   blank line before the tail; the page renderer glued the next line onto the last list item
   whenever no blank line survived. Fixed in the renderer: a line is only joined to the item
   above it when that item ends mid-sentence.
2. Each row carried a dash and a number. The number stays (it is what «امسح 2» names), the dash
   goes, and the renderer's ordered-list branch already drops the number it draws itself.
3. /personality and /api/style-pref answered 302/401 to a guest. Both are the visitor's own
   setting, kept under the visitor id the chat already mints, so they open to a guest the same
   way the chat does.
"""
import io
import os
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()


def one(old, new, what):
    global s
    n = s.count(old)
    assert n == 1, "%s: expected 1, found %d" % (what, n)
    s = s.replace(old, new, 1)


# 1. the renderer: a complete list item never swallows the line under it
one("    var out=[], inCode=false, code=[], inList=false, listTag='', lastLi=-1, gap=false;",
    "    var out=[], inCode=false, code=[], inList=false, listTag='', lastLi=-1, gap=false, lastRaw='';",
    "md declaration")
one("        out.push('<li>'+inline(li ? li[1] : oli[2])+'</li>');\n"
    "        lastLi = out.length-1;",
    "        out.push('<li>'+inline(li ? li[1] : oli[2])+'</li>');\n"
    "        lastLi = out.length-1;\n"
    "        lastRaw = (li ? li[1] : oli[2]);",
    "md item")
one("      if(inList && !gap && line.trim()){\n"
    "        out[lastLi] = out[lastLi].replace(/<\\/li>$/, ' '+inline(line.trim())+'</li>');\n"
    "        return;\n"
    "      }",
    "      /* 3.5.523 (Main 09:13, item 1): only an item that ends mid-sentence takes the next\n"
    "         line. A finished item - one that ends on a full stop, a bracket or a colon - lets\n"
    "         the line below it start its own paragraph, so a closing line is never swallowed. */\n"
    "      if(inList && !gap && line.trim() && !/[.!?\u061f:)\\]\u00bb\"]$/.test(lastRaw)){\n"
    "        lastRaw = lastRaw ? (lastRaw + ' ' + line.trim()) : line.trim();\n"
    "        out[lastLi] = out[lastLi].replace(/<\\/li>$/, ' '+inline(line.trim())+'</li>');\n"
    "        return;\n"
    "      }",
    "md continuation")

# 2. the rows: the number, never the dash as well
one('            out.append("- %d. %s" % (i, ln[2:]))',
    '            out.append("%d. %s" % (i, ln[2:]))',
    "row marker")
one('    """Prefix the first n value lines with their number, and leave every other line alone."""',
    '    """Prefix the first n value lines with their number, and leave every other line alone.\n\n'
    '    3.5.523 (Main 09:13, item 2): the number is the marker. The dash went with it, so a row\n'
    '    reads «1. ...» and not «- 1. ...». The renderer draws a real ordered list from it.\n'
    '    """',
    "row docstring")

# 3. 410/411: the guest door for the reply-style page and its row store
one('    "/omega-logo.png", "/apple-touch-icon.png", "/bot/demo",\n',
    '    "/omega-logo.png", "/apple-touch-icon.png", "/bot/demo",\n'
    '    # 3.5.523 (410): a guest opens the reply-style page before any cookie exists, so the\n'
    '    # address ceiling must not refuse that first visit.\n'
    '    "/personality",\n',
    "first visit")

one('                 "/", "/chat", "/api/webchat", "/api/webchat/stream",\n',
    '                 "/", "/chat", "/api/webchat", "/api/webchat/stream",\n'
    '                 # 3.5.523 (Main 09:13, 410/411): the reply-style page and its API are the\n'
    '                 # visitor\'s own settings, kept under the visitor id the chat already mints.\n'
    '                 # They sat behind the session gate, so a guest got /login and no rows.\n'
    '                 "/personality", "/api/style-pref",\n',
    "public list")
one('    ("GET", "/api/style-pref"): ("session", 120),',
    '    ("GET", "/api/style-pref"): ("public", 60),', "acl get style")
one('    ("GET", "/personality"): ("session", 120),',
    '    ("GET", "/personality"): ("public", 120),', "acl personality")
one('    ("POST", "/api/style-pref"): ("session", 120),',
    '    ("POST", "/api/style-pref"): ("public", 30),', "acl post style")
_old_id = ('        sess = _read_session(request) or {}\n'
           '        sub = str(sess.get("sub") or "").strip()\n'
           '        if not sub:\n'
           '            return JSONResponse({"error": "login_required", "login": "/login"}, '
           'status_code=401)\n')
_new_id = ('        # 3.5.523 (410/411): the signed-in subject, or the visitor id the chat mints. Same\n'
           '        # row store, same validation; only the identity is allowed to be a guest\'s.\n'
           '        sub = str(_mem_ident(request)[0] or "").strip()\n'
           '        if not sub:\n'
           '            return JSONResponse({"error": "login_required", "login": "/login"}, '
           'status_code=401)\n')
assert s.count(_old_id) == 2, "identity block: %d" % s.count(_old_id)
s = s.replace(_old_id, _new_id)
n = s.count('        sub = str(_mem_ident(request)[0] or "").strip()')
assert n == 2, "identity replacements: %d" % n

assert s.count('VERSION = "3.5.522"') == 1
s = s.replace('VERSION = "3.5.522"', 'VERSION = "3.5.523"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
