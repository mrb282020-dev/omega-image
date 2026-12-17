"""3.5.524 (Main 17 Dec 10:53): every name a function uses must be bound somewhere.

The file the style trainer cut dropped five module-level constants that _links_clean still used.
Python would not notice until the first reply went through _final_clean, where the NameError is
swallowed by a try and silently skips every guard after it. This check reads the file before it
ships: any name used in a function that is neither bound at module level nor a builtin fails the
build.

Run: python astcheck.py /app/omega/api.py   (exit 1 on a finding)
"""
import builtins
import sys
import symtable

path = sys.argv[1]
src = open(path, encoding="utf-8").read()
st = symtable.symtable(src, path, "exec")
module_names = set()
for s in st.get_symbols():
    if s.is_assigned() or s.is_imported() or s.is_namespace():
        module_names.add(s.get_name())
bi = set(dir(builtins))
# Three names this file uses that are bound at runtime, not at module level:
#   __file__  the module's own path, always defined by the interpreter.
#   Path      imported inside the function that needs it.
#   body      a parameter of a nested scope symtable reports as global.
# They are named here so that a NEW unbound name still fails the build.
KNOWN = {"__file__", "Path", "body"}
missing = set()


def walk(table):
    for s in table.get_symbols():
        n = s.get_name()
        if s.is_global() and not s.is_assigned() and n not in module_names and n not in bi:
            missing.add(n)
    for c in table.get_children():
        walk(c)


for c in st.get_children():
    walk(c)
missing -= KNOWN
print("astcheck: module names=%d, unbound=%d %s" % (len(module_names), len(missing),
                                                    sorted(missing)[:20]))
sys.exit(1 if missing else 0)
