"""3.5.726: a question that asked for a value gets the value, or says the source had none."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api

TITLE_ONLY = "أسعار البنزين والسولار 10 ديسمبر 2026. (المصدر: أهل مصر، 2026-12-10)"
WITH_PRICE = "بنزين 92 بـ17.75 جنيه للتر، وسولار بـ15.20 جنيه. (المصدر: أهل مصر)"


def test_the_live_title_only_answer_is_flagged():
    assert api._value_missing("سعر بنزين 92 النهاردة كام؟", TITLE_ONLY) == "price"


def test_an_answer_with_a_price_passes():
    assert api._value_missing("سعر بنزين 92 النهاردة كام؟", WITH_PRICE) == ""


def test_a_date_is_not_a_price():
    assert api._value_missing("سعر الدولار النهاردة؟", "آخر تحديث 22 ديسمبر 2026.") == "price"


def test_a_year_question_wants_a_year():
    assert api._value_missing("متى اتبنى برج القاهرة؟", "برج القاهرة اتبنى سنة 1961.") == ""
    assert api._value_missing("متى اتبنى برج القاهرة؟", "برج القاهرة مشهور.") == "year"


def test_a_height_question_wants_a_height():
    assert api._value_missing("ارتفاع برج القاهرة كام؟", "ارتفاعه 187 متر.") == ""
    assert api._value_missing("ارتفاع برج القاهرة كام؟", "برج القاهرة طويل.") == "height"


def test_a_book_title_with_the_word_aam_is_not_a_year_question():
    # «مئة عام من العزلة» - «عام» is not a year ask, and matching it refused a correct answer
    assert api._value_missing("مين مؤلف كتاب مئة عام من العزلة؟", "غابرييل غارثيا ماركيث.") == ""


def test_the_no_number_line_is_honest_and_not_a_refusal():
    assert "ماقدرتش أطلّع الرقم" in api._VALUE_NO_NUMBER
    assert "مش هخمّن" in api._VALUE_NO_NUMBER
