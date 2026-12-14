"""3.5.312: the Egyptian and no-list rules get the last word in the prompt.

3.5.311 put two rules inside HOUSE_STYLE_DEFAULT, which sits at the TOP of the prompt, and the
measured answers barely moved: «اشرحلي إيه هو الأمان على النت ببساطة» still came back as a
numbered list, and «إيه الفرق بين الذكاء الاصطناعي والتعلم الآلي؟» still came back in MSA
("فكرة عامة لمحاكاة الذكاء البشري"). The length rule later in the prompt asks for numbered
steps and wins, which the code itself notes happened before (3.4.377).

So the two lines move to the very end of _sys_prompt, after the shape rule and before the join,
where the last instruction is the one that lands. The house-style copy stays as it is.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.311"', 'VERSION = "3.5.312"', "version")

old = (
    '    _sh = _shape_rule(pref, _cur_headings(), _cur_emoji(), en=_en)\n'
    '    if _sh:\n'
    '        parts.append(_sh)\n'
    '    return "\\n\\n".join(p for p in parts if p)\n'
)
new = (
    '    _sh = _shape_rule(pref, _cur_headings(), _cur_emoji(), en=_en)\n'
    '    if _sh:\n'
    '        parts.append(_sh)\n'
    '    # 3.5.312: the last word on voice and shape, after every other rule. The same two lines\n'
    '    # sat inside the house style at the top of the prompt in 3.5.311 and lost to the length\n'
    '    # rule that asks for numbered steps, so the answers did not change.\n'
    '    if not _en:\n'
    '        parts.append(\n'
    '            "\u0642\u0648\u0627\u0639\u062f \u0623\u062e\u064a\u0631\u0629\u060c \u0648\u0623\u0647\u0645 \u0645\u0646 \u0623\u064a \u062d\u0627\u062c\u0629 \u0641\u0648\u0642: \u0627\u0644\u0643\u0644\u0627\u0645 \u0628\u0627\u0644\u0645\u0635\u0631\u064a \u0627\u0644\u0644\u064a \u0627\u0644\u0646\u0627\u0633 \u0628\u062a\u0642\u0648\u0644\u0647 - \u00ab\u062e\u062f\u00bb \u0645\u0634 \u00ab\u062e\u0630\u00bb\u060c "\n'
    '            "\u00ab\u0627\u0644\u0643\u0644\u0627\u0645 \u062f\u0647\u00bb \u0645\u0634 \u00ab\u0630\u0644\u0643\u00bb\u060c \u00ab\u0625\u0632\u0627\u064a\u00bb \u0645\u0634 \u00ab\u0643\u064a\u0641\u00bb\u060c \u00ab\u0648\u0627\u0636\u062d\u00bb \u0645\u0634 \u00ab\u0634\u0641\u0627\u0641\u00bb\u060c "\n'
    '            "\u00ab\u0628\u064a\u0627\u0646\u0627\u062a\u0643\u00bb \u0645\u0634 \u00ab\u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u062e\u0627\u0635\u0629 \u0628\u0643\u00bb. \u0648\u0644\u0648 \u0644\u0644\u0643\u0644\u0645\u0629 \u0627\u0644\u0641\u0635\u062d\u0649 \u0643\u0644\u0645\u0629 \u0645\u0635\u0631\u064a\u0629 \u0623\u0642\u0635\u0631\u060c \u0627\u0633\u062a\u062e\u062f\u0645 \u0627\u0644\u0645\u0635\u0631\u064a\u0629. "\n'
    '            "\u0648\u0634\u0631\u062d \u0628\u0633\u064a\u0637 = \u0643\u0644\u0627\u0645 \u0639\u0627\u062f\u064a \u0641\u064a \u0633\u0637\u0631\u064a\u0646 \u0623\u0648 \u062a\u0644\u0627\u062a\u0629 \u0645\u0646 \u063a\u064a\u0631 \u062a\u0631\u0642\u064a\u0645\u061b \u0627\u0644\u0642\u0627\u064a\u0645\u0629 \u0627\u0644\u0645\u0631\u0642\u0651\u0645\u0629 "\n'
    '            "\u0644\u0644\u062e\u0637\u0648\u0627\u062a \u0627\u0644\u0644\u064a \u0628\u062a\u062a\u0646\u0641\u0630 \u0628\u0627\u0644\u062a\u0631\u062a\u064a\u0628 \u0623\u0648 \u0644\u0644\u0645\u0642\u0627\u0631\u0646\u0629 \u0628\u0633."\n'
    '        )\n'
    '    return "\\n\\n".join(p for p in parts if p)\n'
)
s = swap(old, new, "sys-prompt-tail")

s = swap('_STYLE_VERSION = 4', '_STYLE_VERSION = 5', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
