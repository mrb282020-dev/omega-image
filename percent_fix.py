"""3.5.310: a percentage is a percentage in either language, and never a stated price.

Measured on 3.5.309:
  - `what is 20% of 500?` -> "20% من 500 = 100" and `what is 15% of 240?` -> "15% من 240 = 36":
    an English question answered with the Arabic template.
  - `20% من 500 كام؟` -> «الـ20 مش رقم في قايمة الأسعار عندي. أنهي خدمة تقصد؟»: the stated-price
    gate saw "كام" and the number 20 and answered with the service table, because its
    arithmetic exclusion only looked for + - * / and never for "%".

Three changes: the stated-price gate steps aside for a percentage, and both percent templates
answer in the language the question was asked in.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.309"', 'VERSION = "3.5.310"', "version")

# 1. the stated-price gate: a percentage is arithmetic, not a price
old1 = (
    '    _en = low.translate(_AR2EN)\n'
    '    if _re.search(r"\\d\\s*[+\\-*/×÷]\\s*\\d", _en) or (\n'
)
new1 = (
    '    _en = low.translate(_AR2EN)\n'
    '    # 3.5.310: «20% من 500 كام؟» is a percentage, not a stated price. The operator test\n'
    '    # below never saw "%", so 20 looked like a price and the visitor got the service table.\n'
    '    if _re.search(r"\\d\\s*%\\s*(?:من|of|في)?\\s*\\d", _en):\n'
    '        return ""\n'
    '    if _re.search(r"\\d\\s*[+\\-*/×÷]\\s*\\d", _en) or (\n'
)
s = swap(old1, new1, "stated_price")

# 2. the direct math leg: same figures, the question's language, and "of" as well as "من"
old2 = (
    '    m = _re.search(r"(-?\\d+(?:\\.\\d+)?)\\s*%\\s*(?:من)\\s*(-?\\d+(?:\\.\\d+)?)", low)\n'
    '    if m:\n'
    '        a, b = _num_of(m.group(1)), _num_of(m.group(2))\n'
    '        if a is not None and b is not None:\n'
    '            return "%s%% من %s = %s." % (_fmt_num(a), _fmt_num(b), _fmt_num(a * b / 100.0))\n'
)
new2 = (
    '    m = _re.search(r"(-?\\d+(?:\\.\\d+)?)\\s*%\\s*(?:من|of|في)\\s*(-?\\d+(?:\\.\\d+)?)", low)\n'
    '    if m:\n'
    '        a, b = _num_of(m.group(1)), _num_of(m.group(2))\n'
    '        if a is not None and b is not None:\n'
    '            _pct_en = not _re.search(r"[\\u0600-\\u06FF]", str(msg or ""))\n'
    '            if _pct_en:\n'
    '                return "%s%% of %s = %s." % (_fmt_num(a), _fmt_num(b), _fmt_num(a * b / 100.0))\n'
    '            return "%s%% من %s = %s." % (_fmt_num(a), _fmt_num(b), _fmt_num(a * b / 100.0))\n'
)
s = swap(old2, new2, "math_direct")

# 3. the math answer leg: the same, for the phrasing that reaches it
old3 = (
    '    if _part is not None:\n'
    '        return "%s%% من %s = %s" % (_num_fmt(_part), _num_fmt(_whole), ("%g" % (_part * _whole / 100.0)))\n'
)
new3 = (
    '    if _part is not None:\n'
    '        # 3.5.310: the answer follows the question\'s language.\n'
    '        if not _re.search(r"[\\u0600-\\u06FF]", str(m or "")):\n'
    '            return "%s%% of %s = %s" % (_num_fmt(_part), _num_fmt(_whole),\n'
    '                                       ("%g" % (_part * _whole / 100.0)))\n'
    '        return "%s%% من %s = %s" % (_num_fmt(_part), _num_fmt(_whole), ("%g" % (_part * _whole / 100.0)))\n'
)
s = swap(old3, new3, "math_answer")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
