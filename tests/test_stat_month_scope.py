"""3.5.710: a month is part of the period, and a year question the table holds is answered.

Measured on live 3.5.709 (22 Dec 07:13 EET):
  «نسبة التضخم في أكتوبر؟» -> the November line, 14.1% for نوفمبر ٢٠٢٦. Right figure, wrong month,
  and nothing in the answer tells the reader the question was not answered.
  «متى اتبنى برج القاهرة؟» -> «السؤال بيسأل عن سنة، واللي عندي مفيهوش سنة» while the curated row
  has held 1961 since 3.5.708.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api


def test_the_inflation_line_is_not_spoken_for_october():
    assert api._stat_fact_answer("نسبة التضخم في أكتوبر؟") is None


def test_the_inflation_line_answers_for_its_own_month():
    r = api._stat_fact_answer("نسبة التضخم في نوفمبر؟")
    assert r and "14.1" in r[0]


def test_the_quarter_line_covers_its_own_months_only():
    assert api._stat_fact_answer("نسبة البطالة في يوليو؟")
    assert api._stat_fact_answer("نسبة البطالة في يناير؟") is None


def test_a_year_with_no_month_still_answers():
    r = api._stat_fact_answer("نسبة البطالة في مصر؟")
    assert r and "6.0" in r[0]


def test_the_cairo_tower_year_is_answered_from_the_table():
    out = api._curated_fact("متى اتبنى برج القاهرة؟")
    assert "1961" in out


def test_the_year_answer_reaches_the_customer_before_the_year_guard():
    from starlette.testclient import TestClient

    body = TestClient(api.app).post(
        "/api/webchat", json={"message": "متى اتبنى برج القاهرة؟"},
        headers={"origin": "https://omega-ai-z5fx.onrender.com"}).json()
    assert "1961" in str(body.get("answer") or ""), body
