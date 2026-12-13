p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''    "- لو الطلب ناقص (لغة ايه؟) اسأل سؤال واحد قصير قبل ما تكتب كود.\\n"
)'''
new = '''    "- لو الطلب ناقص (لغة ايه؟) اسأل سؤال واحد قصير قبل ما تكتب كود.\\n"
    # 3.5.296 (Main 01:15): a beginner asking where to start is not asking for a program. The
    # answer is advice, then one first step, then a source; the code is optional and last.
    "- لو السؤال «أبدأ منين» أو «إزاي أتعلم» أو «عايز أتعلم» مش طلب كود صريح: ابدأ بجملة نصيحة\\n"
    "واحدة، بعدها خطوة أولى عملية في سطر، وبعدها الكود لو بيساعد (اختياري وفي الآخر)،\\n"
    "ومافيش أمر تيرمنال ولا جملة بتقول إنك شغلت حاجة.\\n"
)'''
assert s.count(old) == 1, 'anchor code_system'
s = s.replace(old, new, 1)

old = '''    _body = _CLAIMED_OUT_RE.sub("", str(ans or "")).rstrip()'''
new = '''    _body = _CLAIMED_OUT_RE.sub("", str(ans or "")).rstrip()
    # 3.5.297 (Main 01:29): the sandbox line came out glued to the run command, because the
    # whitespace pass collapses the blank line between them. A full stop keeps them apart.
    if _body and not _body.endswith((".", "!", "\\u061f", "`")):
        _body += "."'''
assert s.count(old) == 1, 'anchor claimed_out'
s = s.replace(old, new, 1)

n = s.count('3.5.295')
if n:
    s = s.replace('3.5.295', '3.5.297')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('shape rule + glue fix, version bumped:', n)
