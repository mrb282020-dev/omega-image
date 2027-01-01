"""The figures go into a turn that can need them; the names go into every turn.

3.5.759 (Main, 1 Jan 11:31 EET). Two defects with one cause: the price block was in every prompt.
«إزاي أعمل تصميم لوجو بسيط؟» was answered «اللوجو 300 جنيه.» (live 3.5.758, twice), and an advice
turn was answered with a price list. The ban on naming a service we do not sell lived inside that
same block, whose first line says it is for price questions only - so on an advice turn the model
had neither the rule nor the names, and wrote «إدارة الصفحات».
"""
import conftest  # noqa: F401

import omega.api as api


def test_the_price_list_is_not_in_an_advice_turn():
    prompt = api._system_for(api.WEB_SYSTEM_AR, "إزاي أزود متابعيني على إنستجرام؟")
    assert api._price_list_sentence()[:40] not in prompt
    assert "300 جنيه" not in prompt


def test_a_price_turn_keeps_the_price_list():
    prompt = api._system_for(api.WEB_SYSTEM_AR, "بكام اللوجو؟")
    assert api._price_list_sentence()[:40] in prompt


def test_a_service_named_without_a_price_word_keeps_the_list():
    """«عايز لوجو» is an order: the answer is the catalogue's line, and the model needs it."""
    assert api._price_list_sentence()[:40] in api._system_for(api.WEB_SYSTEM_AR, "عايز لوجو")


def test_the_how_question_is_not_a_price_turn():
    assert api._price_turn("إزاي أعمل تصميم لوجو بسيط؟") is False


def test_the_general_rules_carry_the_real_names():
    s = str(api.WEB_SYSTEM_AR)
    assert "6ج" in s
    for name in ("لوجو", "بوست", "سيرة ذاتية", "موقع شركة"):
        assert name in s[s.find("6ج"):s.find("6ج") + 900], name


def test_the_ban_is_no_longer_inside_the_price_block():
    """It lived in the block whose first line says it is for price questions only - so it applied
    to exactly the turns that did not need it."""
    assert "ممنوع تسمّي خدمة مش في قايمة الأسعار" not in str(api.WEB_SYSTEM_AR)


def test_the_offer_names_the_marketing_studio():
    out = api._offer_for("بكام استوديو التسويق؟", "")
    assert "استوديو التسويق" in out, out
