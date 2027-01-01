"""3.5.755: an answer to a price question is never a dead end.

Measured live 1 Jan 10:16 EET on 3.5.754: «بكام الـCV؟» answered «الـ CV متاح على أي خطة.» - 23
characters. True, and empty. Removing the false free claim took the offer with it, so a customer who
asked about a price got a sentence that told them nothing and invited nothing.

The rule these tests hold is not a character count for its own sake. A price answer that carries a
**number** is complete at 21 characters («تصميم البوست 65 جنيه.») - the figure is the answer. A
price answer that carries **no number** has to carry the next step, or it is a dead end: that is
what 23 characters meant, and that is what fails here.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import re

import omega.api as api

NEXT_STEP = "أقدر أبدأ"


def _answers():
    for row in api.SERVICE_CATALOG:
        name = str(row.get("name") or "")
        yield name, api._catalog_price_answer([row], "بكام " + name)


def test_an_answer_without_a_price_carries_a_next_step():
    offenders = []
    for name, ans in _answers():
        if re.search(r"\d", ans):
            continue                      # a figure is the answer; it needs nothing added
        if NEXT_STEP not in ans or len(ans) < 45:
            offenders.append((name, len(ans), ans))
    assert not offenders, offenders


def test_an_answer_with_a_price_still_carries_its_price():
    """The other half: nothing may be emptied in the name of a longer reply."""
    offenders = []
    for row in api.SERVICE_CATALOG:
        line = str(row.get("line") or "")
        if not re.search(r"\d", line):
            continue
        name = str(row.get("name") or "")
        ans = api._catalog_price_answer([row], "بكام " + name)
        if not re.search(r"\d", ans):
            offenders.append((name, ans))
    assert not offenders, offenders


def test_the_cv_answer_that_was_23_characters_is_not_a_dead_end():
    rows = [r for r in api.SERVICE_CATALOG if str(r.get("name")) == "سيرة ذاتية"]
    ans = api._catalog_price_answer(rows, "بكام الـCV؟")
    assert NEXT_STEP in ans, ans
    assert len(ans) > 40, (len(ans), ans)
    # and it still makes no claim about the price, because the pricing model is undecided
    assert "مجاني" not in ans.replace("المجاني", ""), ans
