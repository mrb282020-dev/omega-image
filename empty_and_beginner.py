"""3.5.317: a beginner's first example stays a first example, and no empty reply leaves the route.

Two reports from Main's style reviewer:

1. The code in the beginner answer printed the year 2026 from a variable whose name was in
   Arabic letters. Not wrong technically, but the first programming lesson has to be simpler.
   One rule joins CODE_SYSTEM: no Arabic identifiers, no year or date arithmetic, the example
   prints one greeting and stays two or three lines.

2. «إزاي أختار لوجو لمشروعي؟» once returned a 502 with an empty body while the other questions
   in the same round answered. Every 502 the app raises carries a JSON body, so that one came
   from the platform cutting a slow request. What the app can guarantee is that a reply leaving
   /api/webchat never carries an empty answer: the handler now fills the one line the page would
   otherwise have to invent.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.316"', 'VERSION = "3.5.317"', "version")

# 1. the beginner rule in the code prompt
old_rule = (
    '    "- \u0644\u0648 \u0627\u0644\u0637\u0644\u0628 \u0646\u0627\u0642\u0635 (\u0644\u063a\u0629 \u0627\u064a\u0647\u061f) \u0627\u0633\u0623\u0644 \u0633\u0624\u0627\u0644 \u0648\u0627\u062d\u062f \u0642\u0635\u064a\u0631 \u0642\u0628\u0644 \u0645\u0627 \u062a\u0643\u062a\u0628 \u0643\u0648\u062f.\\n"\n'
    ')\n'
)
new_rule = (
    '    "- \u0644\u0648 \u0627\u0644\u0637\u0644\u0628 \u0646\u0627\u0642\u0635 (\u0644\u063a\u0629 \u0627\u064a\u0647\u061f) \u0627\u0633\u0623\u0644 \u0633\u0624\u0627\u0644 \u0648\u0627\u062d\u062f \u0642\u0635\u064a\u0631 \u0642\u0628\u0644 \u0645\u0627 \u062a\u0643\u062a\u0628 \u0643\u0648\u062f.\\n"\n'
    '    # 3.5.317 (Main, style reviewer): the first lesson printed 2026 from a variable named in\n'
    '    # Arabic letters. Simple beats clever in an example.\n'
    '    "- \u0645\u062b\u0627\u0644 \u0627\u0644\u0645\u0628\u062a\u062f\u0626 \u064a\u0628\u0642\u0649 \u0623\u0628\u0633\u0637 \u062d\u0627\u062c\u0629: \u0633\u0637\u0631\u064a\u0646 \u0623\u0648 \u062a\u0644\u0627\u062a\u0629\u060c \u0628\u064a\u0637\u0628\u0639 \u062a\u062d\u064a\u0629 \u0648\u0627\u062d\u062f\u0629 \u0623\u0648 \u0627\u0633\u0645\u0647. "\n'
    '    "\u0645\u0645\u0646\u0648\u0639 \u0623\u0633\u0645\u0627\u0621 \u0645\u062a\u063a\u064a\u0631\u0627\u062a \u0628\u062d\u0631\u0648\u0641 \u0639\u0631\u0628\u064a\u0629\u060c \u0648\u0645\u0645\u0646\u0648\u0639 \u062d\u0633\u0627\u0628 \u0633\u0646\u0629 \u0623\u0648 \u062a\u0627\u0631\u064a\u062e \u0623\u0648 \u0637\u0628\u0627\u0639\u0629 \u0627\u0644\u0633\u0646\u0629 \u0627\u0644\u062d\u0627\u0644\u064a\u0629. "\n'
    '    "\u0644\u0648 \u0627\u0644\u0634\u0631\u062d \u0645\u062d\u062a\u0627\u062c \u062d\u0627\u062c\u0629 \u0623\u0643\u0628\u0631\u060c \u0627\u0634\u0631\u062d\u0647\u0627 \u0641\u064a \u0633\u0637\u0631 \u0628\u0631\u0627 \u0627\u0644\u0643\u0648\u062f \u0645\u0634 \u062c\u0648\u0627\u0647.\\n"\n'
    ')\n'
)
s = swap(old_rule, new_rule, "code-rule")

# 2. a reply never leaves the route empty
old_h = (
    '                # 3.5.315: second chance for the list-to-prose pass, right where the answer\n'
    '                # leaves the route.\n'
    '                try:\n'
    '                    resp["answer"] = _de_list(_LAST_MSG[0], resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
)
new_h = old_h + (
    '                # 3.5.317: a 200 with an empty answer is a blank bubble. If every leg came\n'
    '                # back with nothing, the route says so itself instead of leaving the page to\n'
    '                # invent a sentence.\n'
    '                try:\n'
    '                    if _visible_len(resp.get("answer")) == 0:\n'
    '                        resp["answer"] = ("\u0645\u0634 \u0642\u0627\u062f\u0631 \u0623\u0631\u062f \u062f\u0644\u0648\u0642\u062a\u064a\u060c \u062c\u0631\u0651\u0628 \u062a\u0627\u0646\u064a "\n'
    '                                          "\u0628\u0639\u062f \u0644\u062d\u0638\u0629.")\n'
    '                except Exception:  # noqa: BLE001 - a reply is never lost to a guard\n'
    '                    pass\n'
)
s = swap(old_h, new_h, "empty-guard")

s = swap('_STYLE_VERSION = 9', '_STYLE_VERSION = 10', "style-version")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
