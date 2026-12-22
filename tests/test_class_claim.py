"""3.5.712: a claim of a class that needs a card does not ship without one.

Measured on live 3.5.709, 22 Dec 07:26 EET, twenty questions across the kinds:
  «did anything happen in egypt today?» -> «Nothing major happened in Egypt today» no card
  «رقم وزارة الصحة المصري؟»            -> «02 225 1000» no card
  «ساعات عمل السفارة الأمريكية…»        -> opening hours no card
  «نسبة التضخم في أكتوبر؟»              -> «تقريبًا 8.5٪» no card
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api

CARD = [{"title": "x", "url": "https://example.org/x"}]


def test_a_news_claim_with_no_card_is_a_claim():
    assert api._class_claim_no_card(
        "did anything happen in egypt today?",
        "Nothing major happened in Egypt today, according to the latest news.", []) is True


def test_an_official_number_with_no_card_is_a_claim():
    assert api._class_claim_no_card("رقم وزارة الصحة المصري؟", "رقم وزارة الصحة المصري: 02 225 1000.", []) is True


def test_official_hours_with_no_card_are_a_claim():
    assert api._class_claim_no_card(
        "ساعات عمل السفارة الأمريكية في القاهرة؟",
        "السفارة الأمريكية في القاهرة شغالة من الاثنين للجمعة من ٨ الصبح لحد ٥ المغرب.", []) is True


def test_the_same_answers_with_a_card_pass():
    assert api._class_claim_no_card("رقم وزارة الصحة المصري؟", "الرقم: 02 225 1000.", CARD) is False
    assert api._class_claim_no_card("آخر أخبار غزة؟", "١١ شهيدا اليوم.", CARD) is False


def test_a_refusal_is_never_a_claim():
    assert api._class_claim_no_card("آخر أخبار غزة النهاردة؟",
                                    "مقدرتش أتأكد من تاريخ الخبر ده من صفحة الناشر، فمش هقول عليه النهاردة.", []) is False


def test_an_opinion_is_not_a_claim():
    assert api._class_claim_no_card("أيهما أفضل ماك بوك ولا ديل للدراسة؟",
                                    "ماك بوك خفيف وسريع، وديل أرخص ومتوفر بمواصفات أكتر.", []) is False


def test_a_general_how_to_is_not_a_claim():
    assert api._class_claim_no_card("إزاي أتعلم البرمجة من الصفر؟",
                                    "ابدأ بالأساسيات: المتغيرات والحلقات، وبعدها مشروع صغير.", []) is False
