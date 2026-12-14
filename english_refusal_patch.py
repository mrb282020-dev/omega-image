p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''_NOSOURCE_RE = _re.compile(
    r"(مش\\s*لاقي|مش\\s*لاقيه|مالقيت|معرفش|مش\\s*عارف|مش\\s*متأكد|مش\\s*هأكد|مش\\s*هأكده|"
    r"مش\\s*عندي\\s*معلومات|لا\\s*أمتلك\\s*معلومات|مش\\s*قادر\\s*أجيب|مش\\s*قادر\\s*أتأكد)")'''
new = '''_NOSOURCE_RE = _re.compile(
    r"(مش\\s*لاقي|مش\\s*لاقيه|مالقيت|معرفش|مش\\s*عارف|مش\\s*متأكد|مش\\s*هأكد|مش\\s*هأكده|"
    r"مش\\s*عندي\\s*معلومات|لا\\s*أمتلك\\s*معلومات|مش\\s*قادر\\s*أجيب|مش\\s*قادر\\s*أتأكد"
    # 3.5.305 (Main 03:02): the same dead end in English. The net only saw Arabic, so
    # «what is the capital of France?» shipped "I couldn't find a source for that answer."
    # while the Arabic question was answered. The English wording is caught now.
    r"|couldn'?t\\s+find\\s+a\\s+source|can'?t\\s+find\\s+a\\s+source|"
    r"don'?t\\s+have\\s+(?:a\\s+)?source|no\\s+reliable\\s+source|"
    r"unable\\s+to\\s+find\\s+a\\s+source|i\\s+don'?t\\s+know)", _re.I)'''
assert s.count(old) == 1, 'anchor nosource'
s = s.replace(old, new, 1)

old = '''            "ممنوع «بضع» و«أرقام مرتفعة» و«غالبًا» بدل الرقم.")'''
new = '''            "ممنوع «بضع» و«أرقام مرتفعة» و«غالبًا» بدل الرقم. "
            # 3.5.305: the reply is in the language of the question, so an English question
            # never comes back in Arabic.
            "لغة الرد هي لغة السؤال: سؤال إنجليزي يتجاوب إنجليزي، وسؤال عربي يتجاوب مصري.")'''
assert s.count(old) == 1, 'anchor knowledge sys'
s = s.replace(old, new, 1)

n = s.count('3.5.304')
if n:
    s = s.replace('3.5.304', '3.5.305')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('english dead end caught, version bumped:', n)
