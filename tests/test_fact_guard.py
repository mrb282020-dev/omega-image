"""The fact guard: an author or capital question is answered from a source, not from memory.

Measured on 3.5.706 (22 Dec, 06:58 EET), POST /api/webchat «مين مؤلف كتاب الأيام؟»:
  -> «مؤلف كتاب الأيام هو محمد عبد العزيز. من معرفتي، مش من بحث لحظي.»  sources: []
and five hours earlier, the same question in /health pay_trace:
  -> «مؤلف كتاب الأيام هو الكاتب المصري الشهير نجيب محفوظ …»            sources: []
The author is طه حسين, and the curated table already held that row. It was unreachable because
the ask lists carry hamzas and the message is normalised before they are compared.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api


def test_the_curated_row_is_reachable_for_an_author_question():
    """The row that holds طه حسين has to be found by a question that says «مؤلف»."""
    assert "طه حسين" in api._curated_fact("مين مؤلف كتاب الأيام؟")


def test_the_curated_row_is_reachable_with_the_article_dropped():
    assert "نجيب محفوظ" in api._curated_fact("مين مؤلف رواية الحرافيش؟")


def test_a_hamza_free_ask_still_reaches_the_year_rows():
    assert "1961" in api._curated_fact("متى اتبنى برج القاهرة؟")


def test_an_uncurated_author_question_is_answered_from_the_claim(monkeypatch):
    """The author comes from the work's own item (P50), not from a sentence about it."""
    monkeypatch.setattr(api, "_wikidata_author",
                        lambda q, ent: ("أحلام مستغانمي",
                                        {"title": "ويكي بيانات — ذاكرة الجسد", "url": "u2"}))
    ans, src = api._fact_answer("مين مؤلف كتاب ذاكرة الجسد؟")
    assert "أحلام مستغانمي" in ans
    assert src and src[0]["url"] == "u2"


def test_an_item_with_no_author_claim_gives_no_answer(monkeypatch):
    """«حقوق التأليف والنشر» was read as an author by prose extraction. No claim, no answer."""
    monkeypatch.setattr(api, "_wikidata_author", lambda q, ent: ("", None))
    assert api._fact_answer("مين مؤلف كتاب موسم الهجرة إلى الشمال؟") is None


def test_no_claim_means_no_answer_so_the_turn_goes_on(monkeypatch):
    monkeypatch.setattr(api, "_wikidata_author", lambda q, ent: ("", None))
    assert api._fact_answer("مين مؤلف كتاب لا وجود له؟") is None


def test_a_capital_comes_from_the_claim_and_never_from_prose(monkeypatch):
    monkeypatch.setattr(api, "_wikidata_capital",
                        lambda title, lang="ar": ("كانبرا", {"title": "ويكي بيانات", "url": "u"}))
    ans, src = api._fact_answer("عاصمة أستراليا إيه؟")
    assert "كانبرا" in ans
    assert src[0]["url"] == "u"


def test_a_capital_with_no_claim_is_refused_rather_than_guessed(monkeypatch):
    """Prose extraction produced «الاتحادية» for Australia and Nigeria. A wrong answer with a
    card is worse than no answer, so an absent claim returns nothing."""
    monkeypatch.setattr(api, "_wikidata_capital", lambda title, lang="ar": ("", None))
    assert api._fact_answer("عاصمة أستراليا إيه؟") is None


def test_a_price_question_is_never_a_fact_lookup():
    assert api._fact_wanted("سعر كتاب الأيام كام؟") is None


def test_an_ordinary_request_is_not_a_fact_question():
    for q in ("اعمل لي جدول مهام", "لخص لي الصفحة دي", "ازيك"):
        assert api._fact_wanted(q) is None, q


def test_the_prefilter_does_not_reach_the_network(monkeypatch):
    """_fact_wanted runs on every turn, so it must never fetch."""
    def _boom(*a, **k):
        raise AssertionError("_fact_wanted must not call the network")
    monkeypatch.setattr(api, "_http_text", _boom)
    assert api._fact_wanted("مين مؤلف كتاب الأيام؟")["kind"] == "author"


def test_the_loop_guard_reports_instead_of_raising(monkeypatch):
    """3.5.673's guard used `_os` without a module-level import, so every on-loop outbound call
    raised NameError instead of logging. Found while wiring the guard's own path."""
    monkeypatch.delenv("OMEGA_STRICT_LOOP", raising=False)
    api._loop_open_note("https://example.invalid", ["test"])


def test_the_turn_returns_the_sourced_answer_and_never_reaches_the_model(monkeypatch):
    """End to end through the HTTP path the site uses: the answer carries the claim and its card.

    If the fact path did not run, the turn would fall through to the model, which has no keys in
    this environment and would answer with the busy line instead of the author.
    """
    from starlette.testclient import TestClient

    monkeypatch.setattr(api, "_wikidata_author",
                        lambda q, ent: ("أحلام مستغانمي",
                                        {"title": "ويكي بيانات — ذاكرة الجسد",
                                        "url": "https://www.wikidata.org/wiki/Q1048546"}))
    body = TestClient(api.app).post(
        "/api/webchat", json={"message": "مين مؤلف كتاب ذاكرة الجسد؟"},
        headers={"origin": "https://omega-ai-z5fx.onrender.com"}).json()
    assert "أحلام مستغانمي" in str(body.get("answer") or ""), body
    assert body.get("sources") and "wikidata.org" in body["sources"][0]["url"], body
