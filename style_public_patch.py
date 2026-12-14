p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''            _body = {"status": _body.get("status"), "service": _body.get("service"),
                     "version": _body.get("version")}'''
new = '''            # 3.5.302 (Main 01:06): the two style fields are public on purpose. An outside agent
            # needs to see that the style rules changed, and they say nothing about the inside.
            _body = {"status": _body.get("status"), "service": _body.get("service"),
                     "version": _body.get("version"),
                     "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N}'''
assert s.count(old) == 1, 'anchor public health'
s = s.replace(old, new, 1)

n = s.count('3.5.301')
if n:
    s = s.replace('3.5.301', '3.5.302')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('public style fields, version bumped:', n)
