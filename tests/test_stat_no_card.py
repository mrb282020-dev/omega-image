"""3.5.710: a statistic with no card is a claim, like a name with no card.

Measured on live 3.5.708 (22 Dec 07:10 EET), after the scope patch landed:
  «نسبة البطالة في أمريكا؟» -> «نسبة البطالة في أمريكا تقريبا 4.2٪. البيانات مأخوذة من مكتب
  الإحصاءات الأمريكية. الظروف الاقتصادية مستقرة…»   sources: []
The Egyptian line no longer answers for America - the scope fix worked - and the model then
invented a figure and credited an office nobody consulted. «تقريبا» is what let it past: the
unsourced-claim guard looks for a bare name, not an approximate figure.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api


def test_an_approximate_country_figure_with_no_card_is_a_claim():
    ans = "نسبة البطالة في أمريكا تقريبا 4.2٪. البيانات مأخوذة من مكتب الإحصاءات الأمريكية."
    assert api._unsourced_claim("نسبة البطالة في أمريكا؟", ans, []) is True


def test_the_same_figure_with_a_card_is_left_alone():
    ans = "نسبة البطالة في أمريكا 4.2٪ — سبتمبر ٢٠٢٦، مكتب إحصاءات العمل."
    card = [{"title": "BLS", "url": "https://www.bls.gov/news.release/empsit.nr0.htm"}]
    assert api._unsourced_claim("نسبة البطالة في أمريكا؟", ans, card) is False


def test_the_pinned_egyptian_line_is_never_touched_it_has_a_card():
    ans = "نسبة البطالة 6.0% — الربع الثالث ٢٠٢٦، الجهاز المركزي للتعبئة العامة والإحصاء."
    card = [{"title": "capmas", "url": "https://capmas.gov.eg/mediaLanding/news/13566"}]
    assert api._unsourced_claim("نسبة البطالة في مصر؟", ans, card) is False


def test_a_price_answer_with_its_card_is_not_a_statistic_claim():
    """The price path owns prices and always carries its card; this rule must not touch it."""
    ans = "الدولار الأمريكي: شراء 53.8725 جنيه، بيع 53.9725 جنيه — آخر سعر منشور (21 ديسمبر 2026)، البنك المركزي."
    card = [{"title": "البنك المركزي", "url": "https://www.cbe.org.eg/ar/economic-research/statistics/exchange-rates"}]
    assert api._unsourced_claim("سعر الدولار النهاردة؟", ans, card) is False


def test_an_ordinary_answer_with_a_percentage_is_not_a_statistic():
    ans = "لو بتوفر ٢٠٪ من دخلك كل شهر هتبني احتياطي أسرع."
    assert api._unsourced_claim("إزاي أوفر فلوس؟", ans, []) is False
