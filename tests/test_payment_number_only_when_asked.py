"""The payment number appears only when the customer asked about paying, and a guard never writes.

Measured on live 3.5.757, 1 Jan 11:05 EET, three runs byte-identical: «إزاي أزود متابعيني على
إنستجرام؟» was answered with a price list and «للتواصل والدفع: 01032861841». On 3.5.758 the guard
removed it and, finding nothing underneath, wrote its own sentence - the customer then got a line
about our plumbing instead of an answer. Main, 1 Jan 11:31 EET: the guard stays as a net, but it
does not write the reply.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import pytest
from starlette.testclient import TestClient

import omega.api as api

MEASURED = ("1. ترجمة • كتابة • تصميم • فيديو قصير / بناء مواقع • فحص أمان موقعك (بإذنك) "
            "مع تقرير واضح / للتواصل والدفع: 01032861841")
ADVICE = "إزاي أزود متابعيني على إنستجرام؟"


def test_the_payment_block_never_reaches_the_customer():
    """The original reply here IS the block. Keeping it would send the owner's number; a neutral
    line with no figure goes out instead, and the log carries the mark (Main, 1 Jan 11:39 EET)."""
    out = api._drop_payment_cta(MEASURED, ADVICE)
    assert out == api._CTA_ONLY_LINE, out
    for n in api._CL_OUR_NUMBERS:
        assert n not in out
    assert "للتواصل والدفع" not in out


def test_the_number_goes_when_there_is_text_to_keep():
    reply = "ابدأ بصفحة واحدة وشوف الأرقام. للتواصل والدفع: 01032861841"
    out = api._drop_payment_cta(reply, ADVICE)
    assert "01032861841" not in out and "ابدأ بصفحة واحدة" in out, out


@pytest.mark.parametrize("question", ["إزاي أحوّل؟", "طريقة الدفع إيه؟", "أدفع إزاي؟",
                                      "عايز أدفع فودافون كاش"])
def test_a_payment_question_keeps_the_number(question):
    reply = "التحويل على 01032861841 — فودافون كاش أو إنستاباي."
    assert api._drop_payment_cta(reply, question) == reply


def test_a_transfer_line_after_agreement_survives():
    reply = "باقة برو 299 جنيه في الشهر. رقم التحويل: 01032861841"
    assert api._drop_payment_cta(reply, "موافق، أدفع إزاي؟") == reply


def test_the_price_refusal_line_survives_a_price_question():
    reply = ("السعر لسه ما اتفقناش عليه. قولي محتاج إيه بالظبط وأنا أقولك السعر، "
             "وبعد ما توافق عليه أديك رقم التحويل.")
    assert api._drop_payment_cta(reply, "بكام اللوجو؟") == reply


def test_a_price_answer_keeps_the_price_and_loses_the_number():
    reply = "باقة برو 299 جنيه في الشهر. رقم التحويل: 01032861841"
    out = api._drop_payment_cta(reply, "بكام برو؟")
    assert "01032861841" not in out and "299" in out, out


def test_a_stray_number_on_a_single_sentence_is_dropped_and_the_sentence_stays():
    reply = "1. ابدأ بجدول أسبوعي تكتب فيه ٣ حاجات بس."
    out = api._drop_payment_cta(reply, ADVICE)
    assert out == "ابدأ بجدول أسبوعي تكتب فيه ٣ حاجات بس.", out


def test_a_three_step_answer_keeps_its_numbers():
    reply = "1. ابدأ بجدول.\n2. اكتب ٣ حاجات.\n3. راجع كل يوم."
    assert api._drop_payment_cta(reply, ADVICE) == reply


def test_a_stated_price_in_a_fresh_chat_gets_a_question_not_a_wall():
    """«موافق على ٣٠٠، أدفع إزاي؟» is a customer paying, not one who is confused."""
    out = api._drop_payment_cta(api._PAY_NOT_AGREED_LINE, "موافق على ٣٠٠، أدفع إزاي؟")
    assert out == api._PAY_WHICH_SERVICE_LINE, out


def test_the_chat_door_applies_it(monkeypatch):
    async def fake_inner(request):
        return {"answer": "ابدأ بصفحة واحدة. للتواصل والدفع: 01032861841", "sources": []}

    monkeypatch.setattr(api, "_webchat_route_inner", fake_inner)
    c = TestClient(api.app)
    r = c.post("/api/webchat", json={"message": ADVICE},
               headers={"origin": "https://omega-ai-z5fx.onrender.com"})
    a = str(r.json().get("answer") or "")
    assert "01032861841" not in a and "ابدأ بصفحة واحدة" in a, a
