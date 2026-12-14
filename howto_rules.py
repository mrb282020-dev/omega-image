"""3.5.375: answer the how first, sell second; never borrow a name; never narrate the sandbox.

Main (14 Dec 18:06): a visitor asked how to translate a PDF and got «ابعت الملف ... وأقولك سعر
الوحدة» with no steps, and another how-to answer ended with the same sales shape. A visitor who
asks how and is asked for a file and a price has been sold to instead of helped.

Three rules go into the house style, where the tone and answer-shape rules already live:
  - a how-to question gets the steps first, and no request for a file and no price before them;
  - the assistant's name is OMEGA, and it never addresses the visitor by a name the visitor did
    not give (a stranger was greeted «يا أوميجا» and another «بالتوفيق يا عمر»);
  - a sandbox run is not narrated: the output is shown, the sentence about running it is not.

The sandbox sentence is removed at its two sources in code, not by asking the model nicely.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.375"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

_RULES = (
    '- متقولش «تم» إلا لو الحاجة حصلت فعلًا.\n'
    '- لو السؤال «إزاي أعمل حاجة؟» فالجواب هو الخطوات نفسها، خطوة خطوة، من غير أي عرض خدمة\n'
    '  قبلها. ممنوع تطلب منه ملف أو تقول سعر قبل ما يكون خد الخطوات اللي طلبها. العرض يجي\n'
    '  بعد الجواب، ولو جا، في سطر واحد في الآخر.\n'
    '- اسمك أوميجا، وممنوع تنادي العميل بأي اسم هو ما قالهوش في المحادثة دي. لو ما قالش اسمه،\n'
    '  كلّمه من غير اسم خالص. الاسم اللي في السياق ليك مش ليه.\n'
    '- لو شغّلت كود، اعرض الناتج بس. ممنوع تكتب «شغّلته على ساندبوكس» أو أي كلام عن إنك\n'
    '  شغّلت حاجة.\n'
)

s = swap(
    '- متقولش «تم» إلا لو الحاجة حصلت فعلًا.\n',
    _RULES,
    "house-rules",
)

s = swap(
    '        return ans + "\\n\\nشغّلته على ساندبوكس مجاني دلوقتي، وطلع:\\n```\\n" + out[:400] + "\\n```"\n',
    '        return ans + "\\n\\n```\\n" + out[:400] + "\\n```"\n',
    "sandbox-line-1",
)

s = swap(
    '        return _body + "\\n\\nشغّلته على ساندبوكس مجاني دلوقتي، وطلع:\\n```\\n" + out[:400] + "\\n```"\n',
    '        return _body + "\\n\\n```\\n" + out[:400] + "\\n```"\n',
    "sandbox-line-2",
)

s = swap(
    '        return ans + "\\n\\nحاولت أشغّله على ساندبوكس مجاني وطلع خطأ: " + err[:200]\n',
    '        return ans + "\\n\\n" + err[:200]\n',
    "sandbox-err-1",
)

s = swap(
    '        return _body + "\\n\\nشغّلته على ساندبوكس مجاني ووقف على: " + _line\n',
    '        return _body + "\\n\\n" + _line\n',
    "sandbox-err-2",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.375 (how first, no borrowed name, no sandbox narration)")
