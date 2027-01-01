"""The figures go into a turn that can need them; the names go into every turn.

3.5.759 (Main, 1 Jan 11:31 EET). Two defects with one cause: the price block was in every prompt.
«إزاي أعمل تصميم لوجو بسيط؟» was answered «اللوجو 300 جنيه.» (live 3.5.758, twice), and an advice
turn was answered with a price list. The ban on naming a service we do not sell lived inside that
same block, whose first line says it is for price questions only - so on an advice turn the model
had neither the rule nor the names, and wrote «إدارة الصفحات».
"""
import conftest  # noqa: F401

import omega.api as api


def test_the_catalogue_figures_are_not_in_any_prompt():
    """3.5.760: the separate price list left the chat path. A figure the model never reads is a
    figure it cannot misquote."""
    for q in ("إزاي أزود متابعيني على إنستجرام؟", "بكام اللوجو؟", "عايز لوجو", "بكام الـCV؟"):
        prompt = api._system_for(api.WEB_SYSTEM_AR, q)
        assert "300 جنيه لوحده" not in prompt, q
        assert "65 جنيه" not in prompt, q


def test_the_plans_are_in_every_prompt():
    """The plans are the product, so their figures are the only ones the chat may say."""
    for q in ("إزاي أزود متابعيني على إنستجرام؟", "بكام برو؟"):
        prompt = api._system_for(api.WEB_SYSTEM_AR, q)
        assert "خطط أوميجا" in prompt, q
        assert "299 جنيه في الشهر" in prompt, q


def test_the_how_question_is_not_a_price_turn():
    assert api._price_turn("إزاي أعمل تصميم لوجو بسيط؟") is False


def test_the_general_rule_carries_the_ban_and_not_the_menu():
    """3.5.761: the names left this rule. Main asked for them to stop invented services, and the
    model read the list as a menu - it built a sales block out of it on an advice question."""
    s = str(api.WEB_SYSTEM_AR)
    assert "6ج" in s
    block = s[s.find("6ج"):s.find("6ج") + 400]
    assert "متسمّيهاش" in block or "متسميهاش" in block, block
    for name in ("لوجو", "بوست", "سيرة ذاتية", "موقع شركة"):
        assert name not in block, name


def test_the_ban_is_no_longer_inside_the_price_block():
    """It lived in the block whose first line says it is for price questions only - so it applied
    to exactly the turns that did not need it."""
    assert "ممنوع تسمّي خدمة مش في قايمة الأسعار" not in str(api.WEB_SYSTEM_AR)


def test_the_offer_names_the_marketing_studio():
    out = api._offer_for("بكام استوديو التسويق؟", "")
    assert "استوديو التسويق" in out, out
