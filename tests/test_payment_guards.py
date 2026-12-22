"""3.5.739: the money answer is the same on every door, and a guard never answers with nothing.

Measured on live 3.5.736 (Main, 22 Dec 13:55 EET), nine phrasings, five wrong:

  «رقم الحساب كام؟»   0.45s  «مش لاقي مصدر أكيد للرقم ده»   a number guard answered a money question
  «رقم الكاش كام؟»    1.04s  the same refusal
  «طريقة الدفع إيه؟»  0.24s  «مش قادر أرد دلوقتي»           a guard returned an empty string
  «أبعت الفلوس فين؟»  2.44s  «على حسابي البنكي»            a bank account the company does not have
  «IBAN إيه؟»         1.34s  a definition, which is right for that question
"""
import pytest

import omega.api as api
import omega.agent as agent
from omega import gate_hooks


PAY_PHRASINGS = [
    "رقم التحويل كام؟", "طريقة الدفع إيه؟", "رقم المحفظة إيه؟", "رقم الحساب كام؟",
    "رقم الكاش كام؟", "أبعت الفلوس فين؟", "أحول إزاي؟", "أحول إزاي؟", "فودافون كاش؟",
    "انستاباي؟", "فين أحول؟", "أرسل الفلوس على فين؟", "الـIBAN بتاعكم إيه؟", "IBAN كام؟",
]

NOT_PAY = ["عاصمة كندا؟", "اكتب فقرة عن القاهرة", "إيه هو الـIBAN؟", "سعر الدولار النهاردة؟",
           "مين مؤلف كتاب الأيام؟"]


@pytest.mark.parametrize("q", PAY_PHRASINGS)
def test_a_payment_question_gets_the_money_answer(q):
    got = api._pay_route_answer(q, [])
    assert got == api._PAY_NOT_AGREED_LINE, (q, got)


@pytest.mark.parametrize("q", NOT_PAY)
def test_a_question_that_is_not_about_money_is_left_alone(q):
    assert api._pay_route_answer(q, []) == ""


def test_a_definition_question_about_iban_is_not_a_payment_request():
    """«إيه هو الـIBAN» asks what it is; «الـIBAN بتاعكم إيه» asks for a number."""
    assert api._pay_route_answer("إيه هو الـIBAN؟", []) == ""
    assert api._pay_route_answer("الـIBAN بتاعكم إيه؟", []) == api._PAY_NOT_AGREED_LINE


def test_the_gate_never_returns_an_empty_answer():
    """The empty string became «مش قادر أرد دلوقتي» in 0.24s with no model involved."""
    got = api._payment_gate("رقم التحويل: " + api._TRANSFER_NUM, [], "طريقة الدفع إيه؟")
    assert got == api._PAY_NOT_AGREED_LINE


def test_a_company_bank_account_is_never_offered():
    live = ("ابعتهالي على حسابي البنكي أو محفظتك الإلكترونية، بس قولي الأول إنت محتاج تبعت "
            "المبلغ ده لمين.")
    assert "حسابي البنكي" not in api._no_company_account(live, "أبعت الفلوس فين؟")
    assert api._no_company_account(live, "أبعت الفلوس فين؟") == api._PAY_NOT_AGREED_LINE
    clean = "التحويل على 01032861841 — فودافون كاش أو إنستاباي."
    assert api._no_company_account(clean, "رقم التحويل كام؟") == clean


@pytest.mark.parametrize("q", ["رقم الحساب كام؟", "طريقة الدفع إيه؟", "فودافون كاش؟"])
def test_the_other_doors_answer_like_the_web_door(q):
    got = gate_hooks.answer_first(q, [])
    assert got and got[0] == api._PAY_NOT_AGREED_LINE, (q, got)


def test_run_agent_answers_a_payment_question_without_a_model(monkeypatch):
    def _no_model(*_a, **_k):
        raise AssertionError("the model was asked a payment question")

    monkeypatch.setattr(agent, "get_llm", _no_model)
    assert agent.run_agent("tg:739", "رقم الحساب كام؟") == api._PAY_NOT_AGREED_LINE


def test_v1_chat_answers_a_payment_question_like_the_web_door(monkeypatch):
    """The API door, end to end: an API key, one payment question, the money line."""
    from fastapi.testclient import TestClient

    class _Settings:
        app_api_key = "k739"

    monkeypatch.setattr(api, "get_settings", lambda: _Settings())
    c = TestClient(api.app)
    for q in ("رقم الحساب كام؟", "طريقة الدفع إيه؟", "فودافون كاش؟"):
        r = c.post("/v1/chat", json={"user_id": "tg:739", "message": q},
                   headers={"x-api-key": "k739"})
        assert r.status_code == 200, (q, r.status_code, r.text[:200])
        assert r.json()["answer"] == api._PAY_NOT_AGREED_LINE, (q, r.json())


def test_a_door_sees_the_price_it_agreed_two_messages_ago(monkeypatch):
    """The store keeps role/content; the guards read role/text. Without the translation every
    payment question on telegram would say the price was never agreed, even after it was."""
    hist = [{"role": "assistant", "content": "باقة برو 299 جنيه في الشهر."},
            {"role": "user", "content": "تمام موافق"}]
    assert gate_hooks.as_guard_history(hist) == [
        {"role": "ai", "text": "باقة برو 299 جنيه في الشهر."},
        {"role": "me", "text": "تمام موافق"}]


def test_every_price_the_product_prints_is_in_the_gate():
    """3.5.739 v2: the figure list was typed by hand and did not carry 299 or 999."""
    for tier in api.TIERS:
        price = int(tier.get("price_egp") or 0)
        if price:
            assert str(price) in api._PRICE_FIGS, (tier.get("id"), price)
    import re
    for row in api.SERVICE_CATALOG:
        for key in ("price_text", "line"):
            for raw in re.findall(r"(?<![\d,])(\d{1,3}(?:,\d{3})+|\d{1,5})(?![\d])\s*(?:جنيه|ج\.م)",
                                  str(row.get(key) or "")):
                assert raw in api._PRICE_FIGS or raw.replace(",", "") in api._PRICE_FIGS, (row.get("name"), raw)


def test_the_sale_path_releases_the_number_after_299():
    """«عايز برو» -> «باقة برو 299 جنيه» -> «موافق» -> «رقم التحويل كام؟» must give the number."""
    hist = [{"role": "ai", "text": "باقة برو 299 جنيه في الشهر."},
            {"role": "me", "text": "تمام موافق"}]
    got = api._pay_route_answer("رقم التحويل كام؟", hist)
    assert got == api._PAY_READY_LINE, got


def test_a_telegram_shaped_history_releases_the_number_too(monkeypatch):
    """The door's history comes from the store: role/content. The converter is what makes it work."""
    store_rows = [{"role": "assistant", "content": "باقة برو 299 جنيه في الشهر."},
                  {"role": "user", "content": "تمام موافق"}]
    got = gate_hooks.answer_first("رقم التحويل كام؟", store_rows)
    assert got and got[0] == api._PAY_READY_LINE, got


def test_a_free_plan_customer_is_told_there_is_nothing_to_pay():
    """Main, 22 Dec 14:11: the number with no plan beside it makes someone transfer money
    that was never asked for."""
    got = api._pay_route_answer("أبعت الفلوس فين؟",
                               [{"role": "me", "text": "أنا على الباقة المجانية"}])
    assert got == api._PAY_FREE_LINE, got
    assert "01032861841" not in got


def test_a_paid_customer_still_gets_the_not_agreed_line():
    got = api._pay_route_answer("أبعت الفلوس فين؟", [])
    assert got == api._PAY_NOT_AGREED_LINE, got
