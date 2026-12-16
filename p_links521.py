"""3.5.521: a reply cannot carry the visitor's words out in an image or a link (Main 21:59, fix 2).

Server side: _links_clean runs in _final_clean, the last pass over every reply. Client side: the
renderer draws only our own /img/ pictures. Notes are the other half (p_notes521.py).
"""
import io
import os
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
block = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "block521.py"),
                encoding="utf-8").read()


def one(old, new, what):
    global s
    n = s.count(old)
    assert n == 1, "%s: expected 1, found %d" % (what, n)
    s = s.replace(old, new, 1)


one('def _final_clean(ans, msg="", srcs=None):', block + 'def _final_clean(ans, msg="", srcs=None):', "helper anchor")
one("        a = _fst('_strip_markers', _strip_markers(str(ans or \"\")))\n",
    "        a = _fst('_strip_markers', _strip_markers(str(ans or \"\")))\n"
    "        a = _fst('_links_clean', _links_clean(a, srcs))\n", "hook")
# the renderer: an image is ours (/img/…) or it is not drawn
one(r"((?:\/img\/[0-9a-f]+\.(?:jpg|png|svg))|(?:https?:\/\/[^\s)]+))\)/g,",
    r"((?:\/img\/[0-9a-f]+\.(?:jpg|png|svg)))\)/g,", "renderer image rule")

assert s.count('VERSION = "3.5.520"') == 1
s = s.replace('VERSION = "3.5.520"', 'VERSION = "3.5.521"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
