"""3.5.311: the answer speaks Egyptian, and a plain explanation is prose, not a list.

Baseline on 3.5.310 (saved at /workspace/omega/dialect_baseline.md):
  «اشرحلي إيه هو الأمان على النت ببساطة» -> a numbered list in MSA ("مصرح لهم", "دورية",
  "شهادة SSL"); «إيه الفرق بين الذكاء الاصطناعي والتعلم الآلي؟» -> "1." plus one long MSA
  sentence ("فكرة شاملة لمحاكاة الذكاء البشري", "خوارزميات", "الماكينات").

Two rules join the style block the model actually reads, and a style key seeded with the
previous default is upgraded to this one (the hash check that already existed for v1 now
covers the current default too). The /health style_version moves to 4.
"""
import hashlib
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.310"', 'VERSION = "3.5.311"', "version")

# 1. the style key seeded with the default before this change is not an edit either
old_sha = 'HOUSE_STYLE_V1_SHA = "6a095fba65cf0721fc37ba9eb6400c6c7a3ea95c705c1cd772ca899a174dd887"\n'
new_sha = (
    'HOUSE_STYLE_V1_SHA = "6a095fba65cf0721fc37ba9eb6400c6c7a3ea95c705c1cd772ca899a174dd887"\n'
    '# 3.5.311: the default that shipped after v1 is also a seed, not an edit. A site whose\n'
    '# key still holds it must get the Egyptian rules below.\n'
    '_STYLE_STALE_SHA = (HOUSE_STYLE_V1_SHA,\n'
    '                    "a8bc8b265bc50200914ad59b94aded929667715f60c2c926a577f29fe8dc0a05")\n'
)
s = swap(old_sha, new_sha, "sha-const")

old_check = (
    '            if text != HOUSE_STYLE_DEFAULT and hashlib.sha256(\n'
    '                    str(text).strip().encode("utf-8")).hexdigest() == HOUSE_STYLE_V1_SHA:\n'
)
new_check = (
    '            if text != HOUSE_STYLE_DEFAULT and hashlib.sha256(\n'
    '                    str(text).strip().encode("utf-8")).hexdigest() in _STYLE_STALE_SHA:\n'
)
s = swap(old_check, new_check, "sha-check")

# 2. two rules in the style block: plain Egyptian words, and prose instead of a numbered list
old_tail = 'اقرا المعلومة وقولها بالمصري."""'
new_tail = (
    'اقرا المعلومة وقولها بالمصري.\n'
    '- الكلام بالمصري اللي الناس بتقوله: «خد» مش «خذ»، «الكلام ده» مش «ذلك»، «إزاي» مش «كيف»، '
    '«واضح» مش «شفاف»، «بياناتك» مش «البيانات الخاصة بك»، «مش» مش «ليس». لو للكلمة الفصحى كلمة '
    'مصرية أقصر، استخدم المصرية.\n'
    '- شرح بسيط = كلام عادي قصير في سطرين أو تلاتة، مش قايمة مرقّمة. القايمة المرقّمة للحاجات اللي '
    'بتتنفذ بالترتيب (خطوات، خيارات، مقارنة) بس، ومش للشرح."""'
)
s = swap(old_tail, new_tail, "style-rules")

# 3. the public style_version moves with the rules
n_before = len(re.findall(r'"style_version"\s*:\s*\d+', s))
if n_before != 1:
    raise SystemExit('style_version anchor matched %d times, expected 1' % n_before)
s = re.sub(r'("style_version"\s*:\s*)\d+', r'\g<1>4', s, count=1)

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
