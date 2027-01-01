"""3.5.751: an internal coverage count never appears in a customer's reply.

Measured live 1 Jan 09:46 EET on 3.5.751, in 7 of 8 advice replies: the answer was right and the
tail said «جاوبت على ٠ من ٣ بس - الباقي ماعرفتهوش». Three faults in one line - it contradicted the
answer it was glued to, its numbers had no referent (the question had one part), and it is a report
about the product written in the product's own reply.

Two guards: the behaviour, and the string constants themselves, so it cannot come back by someone
re-adding the sentence somewhere else. Comments are not string constants, so the note explaining
this is allowed to quote it.
"""
import ast
import pathlib

import conftest  # noqa: F401 - puts the app tree on sys.path

import omega.api as api

BANNED = ("جاوبت على", "والباقي ماعرفتهوش")


def test_a_partial_multi_ask_reply_is_left_exactly_as_it_is():
    ans = "المقال بيكلف حوالي ٥٠٠ جنيه، والسيرة الذاتية بتبدأ من ٣٠٠."
    out = api._multi_ask_line("بكام المقال وبكام السيرة الذاتية؟", ans)
    assert out == ans, out
    for phrase in BANNED:
        assert phrase not in out, out


def test_no_reply_string_in_the_product_carries_the_coverage_line():
    root = pathlib.Path(api.__file__).resolve().parent
    offenders = []
    for path in sorted(root.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a file that will not parse is another test's problem
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for phrase in BANNED:
                    if phrase in node.value:
                        offenders.append((path.name, node.lineno, phrase))
    assert not offenders, offenders
