"""3.5.313: the visitor who chose no length still gets a shape rule.

Measured on 3.5.312: the three questions still came back numbered, and the AI-vs-ML answer was
one long MSA sentence. Reading the prompt builder explains it: _pref_rule only states a shape
for مختصر and تفصيلي, and the "no numbered steps, name them inside the sentences" rule exists
only for تفصيلي with headings off. A visitor who never chose a length - the default - gets no
length rule and no list rule at all, so the model falls back to its own numbered habit.

This adds the default, in Arabic: an explanation is prose, a list only when the work really has
ordered steps or the user asked for options, and the explanation says what the thing is and how
it works rather than naming it once. English visitors keep the prompt they had.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.312"', 'VERSION = "3.5.313"', "version")

AR = (
    "\u0627\u0644\u0634\u0643\u0644 (\u0628\u064a\u0633\u0631\u064a \u0639\u0644\u0649 \u0643\u0644 \u0631\u062f \u0644\u0648 \u0627\u0644\u0639\u0645\u064a\u0644 \u0645\u0627\u062e\u062a\u0627\u0631\u0634 \u0637\u0648\u0644): "
    "\u0627\u0644\u0634\u0631\u062d \u0643\u0644\u0627\u0645 \u0639\u0627\u062f\u064a \u0641\u064a \u062c\u0645\u0644 \u0642\u0635\u064a\u0631\u0629\u060c \u0645\u0634 \u0642\u0627\u064a\u0645\u0629 \u0645\u0631\u0642\u0651\u0645\u0629. "
    "\u0631\u0642\u0651\u0645 \u0628\u0633 \u0627\u0644\u062e\u0637\u0648\u0627\u062a \u0627\u0644\u0644\u064a \u0628\u062a\u062a\u0646\u0641\u0630 \u0628\u0627\u0644\u062a\u0631\u062a\u064a\u0628\u060c \u0623\u0648 \u0627\u0644\u062e\u064a\u0627\u0631\u0627\u062a \u0627\u0644\u0644\u064a "
    "\u0627\u0644\u0639\u0645\u064a\u0644 \u0637\u0644\u0628 \u064a\u0642\u0627\u0631\u0646\u0647\u0627. \u0648\u0627\u0644\u0634\u0631\u062d \u064a\u0642\u0648\u0644 \u0627\u0644\u062d\u0627\u062c\u0629 \u0625\u064a\u0647 \u0648\u0628\u062a\u0634\u062a\u063a\u0644 \u0625\u0632\u0627\u064a\u060c "
    "\u0645\u0634 \u0627\u0633\u0645\u0647\u0627 \u0628\u0633."
)

anchor_tail = (
    '                "\u0627\u0644\u0637\u0648\u0644 \u0647\u0646\u0627 \u0644\u0634\u0643\u0644 \u0627\u0644\u0634\u062e\u0635\u064a\u0629\u060c \u0645\u0634 \u062f\u0639\u0648\u0629 \u0644\u0644\u0631\u063a\u064a.")\n'
    '    return ""\n'
    'def _sys_prompt(base, text=None, history=None, cap=None, typed=False) -> str:\n'
)
new_tail = (
    '                "\u0627\u0644\u0637\u0648\u0644 \u0647\u0646\u0627 \u0644\u0634\u0643\u0644 \u0627\u0644\u0634\u062e\u0635\u064a\u0629\u060c \u0645\u0634 \u062f\u0639\u0648\u0629 \u0644\u0644\u0631\u063a\u064a.")\n'
    '    # 3.5.313: no length chosen is the default, and it used to state no shape at all, so the\n'
    '    # model fell back to its own numbered habit. An explanation is prose; a list is for steps\n'
    '    # that really run in order, or for options the user asked to compare.\n'
    '    if en:\n'
    '        return ""\n'
    '    return (' + repr(AR) + ')\n'
    'def _sys_prompt(base, text=None, history=None, cap=None, typed=False) -> str:\n'
)
s = swap(anchor_tail, new_tail, "pref-default")

s = swap('_STYLE_VERSION = 5', '_STYLE_VERSION = 6', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
