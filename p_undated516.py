"""3.5.516: 5د - an undated source cannot name a holder or a same-day event.

Main 14:56 spec, /downloads/undated-lead-prompt-spec-6b1bab07.md. Two of five live runs on 3.5.498
named a former holder as current against cards that carry no date, and three of the five invented
a refusal the product does not stand behind - including a promise of a follow-up search it never
performs. The rule goes where the model reads it: one numbered line in _WEB_SYSTEM_TPL, beside
5ج, because it is the same family (a claim no dated source supports). No exit guard: 485 and 487
both failed by enumerating.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

LINE = (
    "5د. الاسم اللي شاغل منصب، أو أي خبر بيقول حصل إيه النهاردة، مينفعش يجي من مصدر من غير تاريخ. "
    "لو المصدر اللي معاك فيه اسم حد في منصب أو فيه خبر، ومفيش معاه تاريخ نشر، متقولش الاسم ولا "
    "الخبر كحقيقة، ومتأكدش على حاجة من دماغك. ردك يبقى الجملة دي بس: «محتاج أشوف المصدر، مش هخمّن.» "
    "ومتضيفش عليها اسم ولا شرح ولا أي حاجة تانية، ومتوعدش بحاجة هتعملها بعد كده زي إنك تدور تاني "
    "أو تجيب الاسم بعدين. لو مش عندك دلوقتي، الجملة اللي فوق هي الرد كله. المصدر اللي معاه تاريخ "
    "وبيسمّي شاغل المنصب الحالي ده يتحسب عادي، وجاوب منه."
)

# The template is one long literal with \n escapes, so the anchor is the two characters \ and n.
ANCHOR = r"\n5ب. سؤال شرح"
assert s.count(ANCHOR) == 1, "the 5ب anchor: %d" % s.count(ANCHOR)
s = s.replace(ANCHOR, r"\n" + LINE + r"\n5ب. سؤال شرح", 1)

assert s.count(LINE) == 1, "the new line landed %d times" % s.count(LINE)
assert s.count('VERSION = "3.5.515"') == 1
s = s.replace('VERSION = "3.5.515"', 'VERSION = "3.5.516"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
