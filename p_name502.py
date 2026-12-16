"""3.5.502 (Main 15:28): the client's own name reaches the page.

The build spec for «مطعم فول وطعمية النيل» carried the name in its own `name` field, and the
page still shipped titled «صفحتك»: _cl_name_guarded only accepted a name that also appeared in
`_prompt`, and a build spec has no `_prompt` at all. The name is the client's own words, so a
spec that carries one keeps it - the category test stays for brief clauses mistaken for names.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

OLD = '        nm = _cl_name_stripped(nm) if nm else ""\n        kind = str(c.get("kind") or _cl_kind(c.get("_prompt") or "") or "")\n        if nm and _cl_name_in_prompt(nm, c.get("_prompt")) and not _cl_name_is_category(nm):\n            return nm\n'
NEW = '        nm = _cl_name_stripped(nm) if nm else ""\n        kind = str(c.get("kind") or _cl_kind(c.get("_prompt") or "") or "")\n        # 3.5.502 (Main 15:28): the client\'s own name was thrown away. A build spec carries the\n        # name the client typed, and there is no _prompt to check it against - so the test\n        # `_cl_name_in_prompt(nm, c.get("_prompt"))` failed and «مطعم فول وطعمية النيل» fell\n        # through to «صفحتك». The category test exists to reject a brief\'s clause mistaken for a\n        # name, not to discard a name the client\'s own spec carried.\n        if nm and not str(c.get("_prompt") or "").strip():\n            _w = _cl_name_words(nm)\n            if _w and not all(x in _CL_GENERIC_NAME for x in _w):\n                return nm\n        if nm and _cl_name_in_prompt(nm, c.get("_prompt")) and not _cl_name_is_category(nm):\n            return nm\n'

assert s.count(OLD) == 1, "name guard found %d times" % s.count(OLD)
assert s.count('VERSION = "3.5.501"') == 1, "version anchor missing"
s = s.replace(OLD, NEW)
s = s.replace('VERSION = "3.5.501"', 'VERSION = "3.5.502"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: a spec's own name is kept, version 3.5.502" % path)
