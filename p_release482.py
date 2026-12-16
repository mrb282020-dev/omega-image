"""Validate and stamp the timing-only release after the reviewed 415 patch."""
import ast
from hashlib import md5
from pathlib import Path
import sys

p = Path(sys.argv[1])
b = p.read_bytes()
assert (len(b), md5(b).hexdigest()) == (3579435, '259fb9fd92c39996a6620f8eddf40045'), '415 output differs from verified 3.5.481 composition'
s = b.decode('utf-8')
lines = s.splitlines(keepends=True)
expected = {
    'a timing line never fails a response': 1,
    'timing never costs a turn': 2,
    'an unreadable session is not the owner': 1,
    'a timing mark never costs a turn': 1,
}
actual = dict.fromkeys(expected, 0)
for node in ast.walk(ast.parse(s)):
    if not (isinstance(node, ast.ExceptHandler) and len(node.body) == 1 and isinstance(node.body[0], ast.Pass)):
        continue
    marker = lines[node.lineno - 1].strip().partition(' - ')[2]
    if marker not in expected:
        continue
    idx = node.body[0].lineno - 1
    indent = lines[idx][:len(lines[idx]) - len(lines[idx].lstrip())]
    if marker == 'a timing mark never costs a turn':
        lines[idx] = indent + 'return\n'
    elif marker == 'an unreadable session is not the owner':
        lines[idx] = indent + '_tc = "signed-in"\n'
    else:
        lines[idx] = indent + 'logging.getLogger("omega.timing").debug("timing sample skipped")\n'
    actual[marker] += 1
assert actual == expected, actual
s = ''.join(lines)
old = 'VERSION = "3.5.481"'
assert s.count(old) == 1
s = s.replace(old, 'VERSION = "3.5.482"', 1)
ast.parse(s)
p.write_bytes(s.encode('utf8'))
print('3.5.482 api.py:', p.stat().st_size, md5(p.read_bytes()).hexdigest())
