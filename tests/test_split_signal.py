"""3.5.728: only an explicit signal splits a message, and only verified answers are counted."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_an_open_request_is_one_message():
    # the exact message that broke 3.5.722 and stopped it reaching the model
    assert api._split_signal("اكتب جملة واحدة عن القاهرة") is False


def test_a_single_question_is_one_message():
    assert api._split_signal("ايه عاصمة كندا؟") is False


def test_a_stated_count_splits():
    assert api._split_signal(
        "عايز خمس حاجات: سعر الدولار، عاصمة كندا، مؤلف الأيام، سعر الذهب، برج القاهرة") is True


def test_two_question_marks_split():
    assert api._split_signal("سعر الدولار؟ وعاصمة كندا؟") is True


def test_a_numbered_list_splits():
    assert api._split_signal("١) سعر الدولار ٢) عاصمة كندا") is True


def test_a_sentence_with_one_question_mark_does_not_split():
    assert api._split_signal("قولي رأيك في القاهرة؟") is False


def test_an_unverified_answer_does_not_count():
    assert api._ask_verified("سعر بنزين 92 كام؟", ("عنوان بس", [])) is False


def test_a_sourced_answer_counts():
    assert api._ask_verified("عاصمة كندا؟", ("أوتاوا", [{"url": "https://www.wikidata.org/wiki/Q16"}])) is True


def test_a_value_answer_without_a_card_counts_when_it_carries_the_value():
    assert api._ask_verified("سعر الدولار النهاردة؟", ("الدولار 53.9 جنيه", [])) is True


def test_a_paragraph_ask_is_open():
    assert api._open_part("اكتب لي فقرة عن القاهرة") is True


def test_a_fact_ask_is_not_open():
    assert api._open_part("عاصمة كندا") is False
    assert api._open_part("سعر الدولار") is False


def test_a_plain_topic_is_not_open():
    assert api._open_part("برج القاهرة") is False


def test_a_third_open_part_is_said_plainly(monkeypatch):
    # Main, 22 Dec 10:06 EET: three open parts used to come back «0 من 3»; the first two must run
    # and the third must be told it is not happening now.
    monkeypatch.setattr(api, "_pool_answer",
                        lambda *a, **k: "فقرة قصيرة عن القاهرة تكفي للاختبار ده، وفيها كلام كتير عن البلد.")
    msg = ("اكتب فقرة عن القاهرة؟ واكتب فقرة عن الإسكندرية؟ واكتب فقرة عن أسوان؟")
    got = api._multi_engine(msg)
    assert got is not None
    body = got[0]
    assert "مش هينفذ دلوقتي" in body or "محتاج وقت أطول" in body
    # 3.5.751 (Main, 1 Jan 09:46 EET): the per-part sentence stays; the coverage count does not.
    assert "جاوبت على" not in body, body
    assert "والباقي ماعرفتهوش" not in body, body


def test_an_open_part_that_returns_nothing_says_so_instead_of_unknown(monkeypatch):
    # 3.5.733: the question may well have an answer - we just did not get to it
    monkeypatch.setattr(api, "_pool_answer", lambda *a, **k: "")
    got = api._multi_engine("اكتب فقرة عن القاهرة؟ واكتب فقرة عن أسوان؟")
    assert got is not None
    assert "محتاج وقت أطول" in got[0]
    assert "ماعرفتهوش" not in got[0].split("جاوبت على")[0]


def test_each_open_part_gets_its_own_timeout(monkeypatch):
    seen = []

    def _fake(system, prompt, timeout=14.0, max_tokens=420, **k):
        seen.append(timeout)
        return "فقرة قصيرة عن القاهرة تكفي للاختبار ده، وفيها كلام كتير عن البلد."

    monkeypatch.setattr(api, "_pool_answer", _fake)
    api._multi_engine("اكتب فقرة عن القاهرة؟ واكتب فقرة عن أسوان؟")
    assert len(seen) == 2 and all(t == 6.0 for t in seen), seen
