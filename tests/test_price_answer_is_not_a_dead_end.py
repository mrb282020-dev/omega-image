"""A price answer is never a dead end - tested through the chat's own entry point.

3.5.755 put the offer inside `_catalog_price_answer` and tested it by calling that function with
rows already in hand. It passed, and it proved nothing: measured on the tree, «بكام الـCV؟» never
reached that function at all - it answered `_NO_PRICE_ROW_LINE` (72 characters, ending «جرّب تسأل
تاني بعد شوية»), and «عايز أعمل سيرة ذاتية» answered 23 characters from a different branch. A test
that hands a function its arguments is a test of the function; a customer walks the route.

Main, 1 Jan 10:25 EET: the offer belongs at the end of the reply path, and the test has to walk the
same entrance the message walks.

The rule, in full:
- an answer with a **figure** is complete and is left alone;
- an answer with **no figure** carries a next step the customer or the product can take;
- «جرّب تسأل تاني بعد شوية» is patience, not a next step.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import re

import pytest
from starlette.testclient import TestClient

import omega.api as api

NEXT_STEP = "أقدر أبدأ"
PATIENCE = "جرّب تسأل تاني بعد شوية"

# The questions Omar and the style trainer actually ask, matched to the catalogue and not.
ASKS = ["بكام الـCV؟", "بكام الغلاف؟", "سعر الغلاف", "بكام المقال", "بكام السيرة الذاتية",
        "عايز أعمل سيرة ذاتية", "بكام البوست؟", "بكام موقع شركة؟", "بكام الفيديو؟"]


@pytest.fixture()
def client():
    return TestClient(api.app)


_N = [0]


def _ask(client, q):
    """One visitor per question. The chat allows 20 messages a minute per identity, and a test
    file that fires nineteen on one cookie measures that limit instead of the answer - which is
    exactly how the ten-question runner lied to me earlier today."""
    _N[0] += 1
    r = client.post("/api/webchat", json={"message": q},
                    headers={"origin": "https://omega-ai-z5fx.onrender.com",
                             "cookie": "omega_visitor=price-dead-end-%d" % _N[0]}).json()
    return str(r.get("answer") or "")


@pytest.mark.parametrize("q", ASKS)
def test_every_price_question_through_the_chat_ends_with_a_step(client, q):
    a = _ask(client, q)
    assert a.strip(), (q, "empty answer")
    if re.search(r"\d", a):
        return                      # the figure is the answer; nothing is added to it
    assert NEXT_STEP in a, ("رد سعر بلا خطوة تالية: %r -> %r" % (q, a))
    assert PATIENCE not in a, ("رد سعر بيطلب الصبر بدل خطوة: %r -> %r" % (q, a))


def test_a_priced_answer_names_the_plan_or_the_page_not_a_figure(client):
    """3.5.760 inverted this test on purpose: it used to require a figure in a priced answer.
    Plans are the product now, and the chat prints no separate price (Omar, 1 Jan 11:47)."""
    a = _ask(client, "بكام البوست؟")
    assert "جنيه" not in a, a


def test_no_price_answer_claims_a_service_is_free(client):
    for q in ASKS:
        a = _ask(client, q)
        assert "مجاني على أي خطة" not in a, (q, a)
        assert "free on any plan" not in a.lower(), (q, a)

def test_the_offer_names_what_it_offers(client):
    """Main, 1 Jan 10:49 EET: «أقدر أبدأ فيه» hung in the air with no referent, and a question
    about two services needs «أي منهم». A bare pronoun is not allowed."""
    cases = {"بكام الـCV؟": "سيرة ذاتية",
             "بكام الغلاف؟": "غلاف",
             "بكام المقال وبكام السيرة الذاتية؟": "أي منهم"}
    for q, want in cases.items():
        a = _ask(client, q)
        assert "أقدر أبدأ فيه" not in a, ("offer with no referent: %r -> %r" % (q, a))
        assert want in a, ("the offer does not name %r: %r -> %r" % (want, q, a))
