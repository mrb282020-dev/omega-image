"""3.5.749: a ten-minute cache for answers that cannot go stale (Main, 1 Jan 05:59 EET)."""
import time

import pytest

from omega import answer_cache as ac


def _norm(s):
    return " ".join(str(s or "").split()).lower()


@pytest.fixture(autouse=True)
def _clean():
    ac.clear()
    yield
    ac.clear()


@pytest.mark.parametrize("q", ["مين مؤلف كتاب الأيام؟", "عاصمة كندا؟", "what is the capital of canada?"])
def test_a_fact_question_is_cacheable(q):
    assert ac.cacheable(q) is True


@pytest.mark.parametrize("q", [
    "سعر الدولار النهاردة؟",      # a price
    "بكام اللوجو؟",                # a price question
    "نسبة التضخم في أكتوبر؟",      # time
    "متى اتبنى برج القاهرة؟",      # time
    "سعر بنزين 92 النهاردة كام؟",  # a number
    "عاصمة كندا 2024؟",            # a number
])
def test_a_question_about_now_or_a_value_is_never_cacheable(q):
    assert ac.cacheable(q) is False


def test_an_answer_with_no_card_is_never_stored():
    ac.put("k", "فقرة عن القاهرة", [])
    assert ac.get("k") is None


def test_a_sourced_answer_comes_back_within_ten_minutes():
    ac.put("k", "أوتاوا", ["https://www.wikidata.org/wiki/Q16"])
    got = ac.get("k")
    assert got and got[0] == "أوتاوا" and got[1]


def test_an_entry_expires_after_ten_minutes(monkeypatch):
    ac.put("k", "أوتاوا", ["https://www.wikidata.org/wiki/Q16"])
    real = time.time
    monkeypatch.setattr(ac.time, "time", lambda: real() + 601)
    assert ac.get("k") is None


def test_the_key_is_the_normalised_question():
    a = ac.key_for("مين  مؤلف كتاب الأيام؟", _norm, "user-a")
    b = ac.key_for("مين مؤلف كتاب الأيام؟", _norm, "user-a")
    assert a == b


def test_two_users_never_share_an_entry():
    """Main, 1 Jan 06:00 EET: an answer served from another visitor's entry is a leak, not a
    faster answer. «إيه اللي في حسابي؟» has no number and no time word."""
    q = "إيه اللي في حسابي؟"
    assert ac.cacheable(q) is True
    k1 = ac.key_for(q, _norm, "user-a")
    k2 = ac.key_for(q, _norm, "user-b")
    assert k1 != k2
    ac.put(k1, "خطتك برو", ["https://omega.example/account"])
    assert ac.get(k1) is not None
    assert ac.get(k2) is None, "a second user read the first user's answer"


def test_no_identity_means_no_cache():
    assert ac.key_for("عاصمة كندا؟", _norm, "") == ""
    assert ac.get("") is None
