"""3.5.710: the news-today guard judges news rows, not every card an answer carries.

Measured on 3.5.707 (22 Dec 07:05 EET), one turn of «سعر الدولار النهاردة؟»:

    omega.core:    source map answered kind=fx src=cbe date=21 ديسمبر 2026
    omega.webchat: source cards dropped: 1 -> 0        code=WC028
    omega.webchat: unsourced price replaced at the exit code=WC037

The answer said «ده آخر تحديث للبنك المركزي، من 21 ديسمبر، مش سعر النهاردة» - a sentence that
denies being today's figure. The news guard read its Central Bank card as a news row, found no
row dated today, and dropped the card; the price guard then refused an answer that was sourced.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api

CBE_CARD = {"title": "أسعار السوق بالجنيه المصري — البنك المركزي",
            "url": "https://www.cbe.org.eg/ar/economic-research/statistics/exchange-rates"}


def test_a_currency_answer_keeps_its_card_outside_a_news_turn():
    rows = api._news_guard_rows([], [CBE_CARD], "سعر الدولار النهاردة؟")
    assert rows == []


def test_a_news_turn_still_judges_the_cards_the_answer_carries():
    rows = api._news_guard_rows([], [CBE_CARD], "آخر أخبار غزة النهاردة؟")
    assert rows and rows[0]["url"] == CBE_CARD["url"]


def test_a_news_turn_with_rows_keeps_them_and_adds_the_cards():
    row = {"title": "خبر", "url": "https://example.invalid/a", "date": "21 ديسمبر 2026"}
    rows = api._news_guard_rows([row], [CBE_CARD], "سعر الدولار النهاردة؟")
    assert len(rows) == 2 and rows[0] is row


def test_the_dated_age_sentence_is_not_read_as_a_today_claim():
    """The map's own age sentence must survive the news guard with its card."""
    ans = "ده آخر تحديث للبنك المركزي، من 21 ديسمبر، مش سعر النهاردة. دولار أمريكى: شراء 53.8725 جنيه."
    rows = api._news_guard_rows([], [CBE_CARD], "سعر الدولار النهاردة؟")
    out, keep = api._news_today_fix(ans, rows, "سعر الدولار النهاردة؟")
    assert keep is True and out == ans
