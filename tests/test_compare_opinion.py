"""3.5.715: a comparison is an opinion with a caveat, and its figures are sourced or dropped."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api

Q_AR = "أيهما أفضل آيفون 16 ولا سامسونج s24؟"
Q_EN = "compare iphone 16 and samsung s24"
ANS = ("الآيفون بطاريته أطول وشاشته أحسن. سعره 60,000 جنيه. الجالاكسي أرخص وكاميرته أقوى.")


def test_arabic_comparison_is_recognised():
    assert api._is_compare_q(Q_AR) is True


def test_english_comparison_is_recognised():
    assert api._is_compare_q(Q_EN) is True


def test_a_price_question_is_not_a_comparison():
    assert api._is_compare_q("سعر ايفون 16 في مصر؟") is False


def test_unsourced_figure_is_dropped_and_caveat_added():
    out = api._compare_opinion(Q_AR, ANS, [])
    assert "60,000" not in out
    assert api._COMPARE_CAVEAT in out
    assert "الآيفون" in out


def test_sourced_figure_is_kept():
    out = api._compare_opinion(Q_AR, ANS, [{"url": "https://example.com/a"}])
    assert "60,000" in out
    assert api._COMPARE_CAVEAT in out


def test_class_rule_does_not_refuse_a_comparison():
    assert api._class_claim_no_card(Q_AR, ANS, []) is False


def test_non_comparison_is_untouched():
    assert api._compare_opinion("سعر ايفون 16 في مصر؟", ANS, []) == ANS


def test_an_english_comparison_gets_the_english_caveat():
    # Main approved the English sentence, 22 Dec 08:03 EET
    out = api._compare_opinion(Q_EN, "iPhone has the better screen.", [])
    assert api._COMPARE_CAVEAT_EN in out
    assert api._COMPARE_CAVEAT not in out


def test_a_refusal_is_not_stamped_with_the_caveat():
    ref = api._UNSOURCED_REFUSAL
    assert api._compare_opinion(Q_AR, ref, []) == ref
