"""The payment number appears only when the customer asked about paying.

Measured on live 3.5.757, 1 Jan 11:05 EET, three runs, byte-identical: «إزاي أزود متابعيني على
إنستجرام؟» was answered with a price list and a transfer number. An advice question answered with
«للتواصل والدفع: 01032861841». The number is right; its place is not - a product that prints its
payment number at somebody who asked something else looks like it is selling at them.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import pytest
from starlette.testclient import TestClient

import omega.api as api

MEASURED = ("1. ترجمة • كتابة • تصميم • فيديو قصير / بناء مواقع • فحص أمان موقعك (بإذنك) "
            "مع تقرير واضح / للتواصل والدفع: 01032861841")
ADVICE = "إزاي أزود متابعيني على إنستجرام؟"


def test_the_measured_reply_loses_the_number():
    out = api._drop_payment_cta(MEASURED, ADVICE)
    assert "01032861841" not in out, out
    assert "للتواصل والدفع" not in out, out
    assert out.strip(), "the guard emptied the reply; a blank is worse than a line"


@pytest.mark.parametrize("question", ["إزاي أحوّل؟", "طريقة الدفع إيه؟", "أدفع إزاي؟",
                                      "عايز أدفع فودافون كاش"])
def test_a_payment_question_keeps_the_number(question):
    reply = "التحويل على 01032861841 — فودافون كاش أو إنستاباي."
    assert api._drop_payment_cta(reply, question) == reply


def test_a_transfer_line_after_agreement_survives():
    reply = "باقة برو 299 جنيه في الشهر. رقم التحويل: 01032861841"
    assert api._drop_payment_cta(reply, "موافق، أدفع إزاي؟") == reply


def test_a_cut_list_goes_with_the_line_that_carried_the_number():
    reply = "1. ترجمة • كتابة • تصميم\nللتواصل والدفع: 01032861841"
    out = api._drop_payment_cta(reply, ADVICE)
    assert "01032861841" not in out and "1." not in out, out
    assert out.strip(), out


def test_a_stray_number_on_a_single_sentence_is_dropped_and_the_sentence_stays():
    """«1.» with no «2.» reads as a list something was lost from. The sentence is the answer; the
    number is the lie."""
    reply = "1. ابدأ بجدول أسبوعي تكتب فيه ٣ حاجات بس."
    out = api._drop_payment_cta(reply, ADVICE)
    assert out == "ابدأ بجدول أسبوعي تكتب فيه ٣ حاجات بس.", out


def test_a_three_step_answer_keeps_its_numbers():
    reply = "1. ابدأ بجدول.\n2. اكتب ٣ حاجات.\n3. راجع كل يوم."
    assert api._drop_payment_cta(reply, ADVICE) == reply


def test_the_chat_door_applies_it(monkeypatch):
    """The guard is on the exit, not on the branch: the reply comes back through POST /api/webchat."""
    async def fake_inner(request):
        return {"answer": MEASURED, "sources": []}

    monkeypatch.setattr(api, "_webchat_route_inner", fake_inner)
    c = TestClient(api.app)
    r = c.post("/api/webchat", json={"message": ADVICE},
               headers={"origin": "https://omega-ai-z5fx.onrender.com"})
    a = str(r.json().get("answer") or "")
    assert "01032861841" not in a, a
    assert "للتواصل والدفع" not in a, a


def test_the_price_refusal_line_survives_a_price_question():
    """The gate's own refusal names the transfer without printing it; stripping the line would
    turn a price question into a blank."""
    reply = ("السعر لسه ما اتفقناش عليه. قولي محتاج إيه بالظبط وأنا أقولك السعر، "
             "وبعد ما توافق عليه أديك رقم التحويل.")
    assert api._drop_payment_cta(reply, "بكام اللوجو؟") == reply


def test_a_price_answer_keeps_the_price_and_loses_the_number():
    reply = "باقة برو 299 جنيه في الشهر. رقم التحويل: 01032861841"
    out = api._drop_payment_cta(reply, "بكام برو؟")
    assert "01032861841" not in out and "299" in out, out
