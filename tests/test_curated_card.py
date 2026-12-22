"""3.5.711: the curated row carries its source, and it never preempts the fact path.

3.5.710 shipped a fallback that answered every author question from the curated table with no
card. The unsourced-claim guard then refused those answers, and three questions that had answered
correctly on 3.5.709 came back as refusals on 3.5.710 - measured live at 07:20 EET. The table now
serves a year question only when the fact path has nothing, and a row that has a page carries it.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api


def test_the_cairo_tower_row_carries_its_source():
    ans, src = api._curated_hit("متى اتبنى برج القاهرة؟")
    assert "1961" in ans
    assert src.startswith("https://ar.wikipedia.org/")


def test_a_row_with_no_page_returns_no_source():
    ans, src = api._curated_hit("عاصمة اليابان؟")
    assert ans and src == ""


def test_the_fact_path_wins_for_an_author_question():
    """The table also holds «الأيام»; the answer must come from the claim, with its card."""
    from starlette.testclient import TestClient

    body = TestClient(api.app).post(
        "/api/webchat", json={"message": "مين مؤلف كتاب الأيام؟"},
        headers={"origin": "https://omega-ai-z5fx.onrender.com"}).json()
    assert "طه حسين" in str(body.get("answer") or ""), body
    assert body.get("sources") and "wikidata.org" in body["sources"][0]["url"], body


def test_an_estimate_on_a_statistic_question_is_still_a_figure():
    """The rule that refuses a card-less estimate reads these two shapes."""
    assert api._STAT_ASK_RE.search("نسبة التضخم في أكتوبر؟")
    assert api._STAT_FIG_RE.search("تقريبًا 8.5٪.")
