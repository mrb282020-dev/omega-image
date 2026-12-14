p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '@app.get("/health")\ndef health(request: Request):'
new = '''# 3.5.301 (Main 01:06): the style rules are versioned, so an outside agent can tell they changed
# without reading the code. _STYLE_VERSION goes up whenever a rule is added or changed, and
# _STYLE_RULES_N is how many rules are loaded. Nothing else about them leaves the server.
_STYLE_RULES = ("code_first_line", "beginner_shape", "sandbox_separator")
_STYLE_VERSION = 3
_STYLE_RULES_N = len(_STYLE_RULES)


@app.get("/health")
def health(request: Request):'''
assert s.count(old) == 1, 'anchor health'
s = s.replace(old, new, 1)

old = '''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,'''
new = '''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,
            "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N,'''
assert s.count(old) == 1, 'anchor health body'
s = s.replace(old, new, 1)

n = s.count('3.5.300')
if n:
    s = s.replace('3.5.300', '3.5.301')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('style fields added, version bumped:', n)
