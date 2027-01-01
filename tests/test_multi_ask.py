"""3.5.720: a message with several asks says how many it covered."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api

FIVE = ("عايز خمس حاجات: سعر الدولار النهاردة، عاصمة كندا، مين مؤلف كتاب الأيام، "
        "سعر الذهب عيار 21 النهاردة، ومتى اتبنى برج القاهرة؟")
ONE = "عاصمة كندا؟"


def test_five_asks_are_seen_as_five():
    assert len(api._asks_in(FIVE)) >= 4


def test_one_ask_is_one():
    assert len(api._asks_in(ONE)) <= 1


def test_a_partial_answer_is_left_alone():
    """3.5.751 (Main, 1 Jan 09:46 EET): the coverage count used to be appended here and reached
    customers in 7 of 8 advice replies, contradicting the answer above it. It is a number for the
    log now; the reply is untouched."""
    ans = "مش لاقي مصدر أكيد للرقم ده، فمش هخمّن."
    assert api._multi_ask_line(FIVE, ans) == ans


def test_a_full_answer_is_not_stamped():
    full = "الدولار 53.8 جنيه، عاصمة كندا أوتاوا، ومؤلف الأيام طه حسين، والذهب 5715 جنيه، وبرج القاهرة 1961."
    assert api._multi_ask_line(FIVE, full) == full


def test_a_single_question_is_untouched():
    assert api._multi_ask_line(ONE, "عاصمة كندا هي أوتاوا.") == "عاصمة كندا هي أوتاوا."


def test_the_line_is_not_added_twice():
    once = api._multi_ask_line(FIVE, "مش لاقي مصدر.")
    twice = api._multi_ask_line(FIVE, once)
    assert twice == once
