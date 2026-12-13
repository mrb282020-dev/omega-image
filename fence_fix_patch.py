p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '    if _body and not _body.endswith((".", "!", "\\u061f")):'
new = ('    # 3.5.300 (Main 01:52): a body that ends on a closing fence needs no full stop - the\n'
       '    # fence is the separator, and a stop after it broke _tidy_fences and glued the sentence.\n'
       '    if (_body and not _body.rstrip().endswith("```")\n'
       '            and not _body.endswith((".", "!", "\\u061f"))):')
assert s.count(old) == 1, 'anchor body stop'
s = s.replace(old, new, 1)

n = s.count('3.5.299')
if n:
    s = s.replace('3.5.299', '3.5.300')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('fence guard added, version bumped:', n)
