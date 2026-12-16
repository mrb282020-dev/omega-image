"""3.5.522: a reply that repeats a long stretch of our own instructions is not sent (Main 22:17).

12 consecutive words of the rule text, the price list excluded and anything the visitor typed
excluded. Once: regenerate. Twice: the standing refusal. Everything else is untouched. The same
check runs in _final_clean as a last net for the paths that cannot regenerate.
"""
import io
import os
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
block = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "block522.py"),
                encoding="utf-8").read()

hook_old = "        a = _fst('_links_clean', _links_clean(a, srcs))\n"
assert s.count(hook_old) == 1, "hook: %d" % s.count(hook_old)
s = s.replace(hook_old, hook_old + "        a = _fst('_leak_guard', _leak_guard(a, msg))\n", 1)
assert s.count("# --- 3.5.522 prompt leak begin ---") == 0
s = s.rstrip("\n") + "\n" + block
assert s.count('VERSION = "3.5.521"') == 1
s = s.replace('VERSION = "3.5.521"', 'VERSION = "3.5.522"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
