"""OMEGA 3.5.479 - release stamp for 414 (the batched preamble).

Applied by the Dockerfile after p_414.py. It refuses anything but the approved patch output,
gives 414's one new swallowed exception a log line (our CI guard forbids new ones), stamps
VERSION, and gates the fallback by running it.
"""
import ast, hashlib, sys

WANT_SIZE = 3564156
WANT_MD5 = "33666c48d3b309a6d25080648f7841d4"
PATH = sys.argv[1] if len(sys.argv) > 1 else "/app/omega/api.py"

raw = open(PATH, "rb").read()
if len(raw) != WANT_SIZE or hashlib.md5(raw).hexdigest() != WANT_MD5:
    sys.exit(f"REFUSED p3a479: 414 output is {len(raw)} b md5 {hashlib.md5(raw).hexdigest()}, "
             f"expected {WANT_SIZE} b {WANT_MD5}")
s = raw.decode("utf-8")
lines = s.splitlines(keepends=True)
tree = ast.parse(s)
hit = None
for n in ast.walk(tree):
    if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
        if "return int(pp[0])" in lines[n.lineno - 2]:
            hit = n.body[0].lineno
if hit is None:
    sys.exit("REFUSED p3a479: 414's _pre_count swallow not found (expected exactly one)")
cur = lines[hit - 1]
indent = cur[:len(cur) - len(cur.lstrip())]
lines[hit - 1] = indent + 'logging.getLogger("omega.memory").debug("pre-count stash unreadable", exc_info=True)\n'
s = "".join(lines)
left = sum(1 for n in ast.walk(ast.parse(s))
           if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass))
if left != 441:
    sys.exit(f"REFUSED p3a479: api.py has {left} swallowed exceptions, expected 441")

n = s.count('VERSION = "3.5.477"')
if n != 1:
    sys.exit(f'REFUSED p3a479: found {n} occurrences of VERSION = "3.5.477" (expected 1)')
s = s.replace('VERSION = "3.5.477"', 'VERSION = "3.5.479"')
open(PATH, "w", encoding="utf-8").write(s)

tree = ast.parse(s)
def blk(name):
    for x in tree.body:
        if isinstance(x, ast.FunctionDef) and x.name == name:
            return "\n".join(s.splitlines()[x.lineno - 1:x.end_lineno])
    return None

class Req:
    def __init__(self, scope): self.scope = scope

ns = {"_anon_msg_count": lambda k: 7, "logging": __import__("logging")}
exec(blk("_pre_count"), ns)
pc = ns["_pre_count"]
if pc(Req({"omega_pre_count": (5, "k1")}), "k1") != 5:
    sys.exit("REFUSED p3a479: _pre_count ignored a stash for the same key")
if pc(Req({"omega_pre_count": ("5", "k2")}), "k1") != 7:
    sys.exit("REFUSED p3a479: _pre_count used a stash belonging to another key")
if pc(Req({}), "k1") != 7:
    sys.exit("REFUSED p3a479: _pre_count did not fall back to the single read")
if pc(Req({"omega_pre_count": ("notanint", "k1")}), "k1") != 7:
    sys.exit("REFUSED p3a479: _pre_count did not fall back on an unreadable count")

raw = s.encode("utf-8")
print(f"p3a479: stamped 3.5.479  {len(raw)} bytes  md5 {hashlib.md5(raw).hexdigest()}")
print("p3a479: _pre_count fallback gate passed on 4 cases")
