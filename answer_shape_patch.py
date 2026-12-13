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

n = s.count('3.5.295')
if n:
    s = s.replace('3.5.295', '3.5.296')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('answer shape rule added, version bumped:', n)
