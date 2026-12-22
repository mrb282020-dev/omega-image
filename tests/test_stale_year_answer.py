"""3.5.715: a price question with a past-year answer is refused on the way out."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api

FUEL = ("الطاقة في مصر — الـسولار والبنزين، حيث يصل ثمن الغاز الطبيعي في مصر عام 2006 "
        "إلى 0.45 جنيهاً للمتر المكعب")


def test_the_live_fuel_answer_is_caught():
    assert api._stale_year_answer("سعر البنزين في مصر؟", FUEL, 2026) is True


def test_a_current_price_answer_passes():
    assert api._stale_year_answer("سعر البنزين في مصر؟",
                                  "سعر بنزين 92 اليوم 17.75 جنيه.", 2026) is False


def test_an_answer_carrying_this_year_passes():
    assert api._stale_year_answer("سعر البنزين في مصر؟",
                                  "أسعار البنزين 2026: بنزين 92 بـ17.75 جنيه.", 2026) is False


def test_a_non_price_question_is_left_alone():
    assert api._stale_year_answer("متى اتبنى برج القاهرة؟",
                                  "برج القاهرة اتبنى بين 1956 و1961.", 2026) is False
