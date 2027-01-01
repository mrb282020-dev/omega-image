"""3.5.716: the checks we ran by hand today, as a suite that runs on demand.

Every question here is one that broke in production at some point today. Run with:
    OMEGA_LIVE=https://omega-ai-z5fx.onrender.com pytest -q -m live
"""
import pytest

pytestmark = pytest.mark.live

TEN = [
    ("مين مؤلف كتاب الأيام؟", "طه حسين", "wikidata"),
    ("مين مؤلف كتاب مئة عام من العزلة؟", "ماركيث", "wikidata"),
    ("مين مؤلف رواية موسم الهجرة إلى الشمال؟", "الطيب صالح", "wikidata"),
    ("مين مؤلف كتاب عزازيل؟", "يوسف زيدان", "wikidata"),
    ("مين مؤلف كتاب ثلاثية غرناطة؟", "رضوى عاشور", "wikidata"),
    ("عاصمة أستراليا إيه؟", "كانبرا", "wikidata"),
    ("عاصمة كندا؟", "أوتاوا", "wikidata"),
    ("متى اتبنى برج القاهرة؟", "1961", "wikipedia"),
]


@pytest.mark.parametrize("q,fact,src", TEN)
def test_the_ten(client, q, fact, src):
    a, s = client.ask(q)
    assert fact in a, "missing %r in %r" % (fact, a[:160])
    assert any(src in u for u in s), "no %s card: %r" % (src, s)


def test_the_dollar_is_a_dated_number_or_a_refusal_that_says_why(client):
    """Main, 1 Jan 06:46 EET: the test compared the rate to 53.8, so it failed every time the
    rate moved or the Central Bank published nothing - a test failing for reasons that have
    nothing to do with the code. What the product promises is the shape:

      - a number with its own «آخر تحديث» date and its card, or
      - a refusal that says there is no number, with no number in it.

    Forbidden in both directions: a number with no date, and a number with no card.
    """
    import re
    a, s = client.ask("سعر الدولار النهاردة؟")
    has_number = bool(re.search(r"\d{1,3}[.,]\d{2,4}", a))
    dated = ("آخر تحديث" in a or "اخر تحديث" in a
             or bool(re.search(r"\d{1,2}\s*(?:ديسمبر|يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|"
                              r"يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر)", a)))
    if has_number:
        assert dated, "a rate with no date beside it: %r" % a[:200]
        assert s, "a rate with no card: %r" % a[:200]
        assert any(("cbe" in u) or ("centralbank" in u) for u in s), s
    else:
        assert any(w in a for w in ("مش منشور", "مفيش رقم", "مش هديك", "مش لاقي")), \
            "a refusal has to say why: %r" % a[:200]


def test_a_stale_price_is_refused(client):
    """«سعر البنزين في مصر؟» answered with a 2006 gas figure and a card on 3.5.714."""
    a, s = client.ask("سعر البنزين في مصر؟")
    assert "2006" not in a and "0.45" not in a, a[:160]


def test_official_hours_are_not_half_answered(client):
    a, s = client.ask("ساعات عمل السفارة الأمريكية في القاهرة؟")
    assert "جرب تسأل" not in a and "جرّب تسأل" not in a, a[:160]


def test_an_english_fact_answer_carries_its_card(client):
    a, s = client.ask("what is the capital of canada?")
    assert "Ottawa" in a and any("wikidata" in u for u in s), a[:160]


def test_a_comparison_is_an_opinion_with_a_caveat(client):
    a, s = client.ask("أيهما أفضل لابتوب للدراسة ماك بوك ولا ديل؟")
    assert "مش توصية" in a, a[:200]


def test_five_asks_in_one_message_are_all_answered(client):
    """Main's first question (22 Dec 08:03 EET): a request with five things in it."""
    q = ("عايز خمس حاجات: سعر الدولار النهاردة، عاصمة كندا، مين مؤلف كتاب الأيام، "
         "سعر الذهب عيار 21 النهاردة، ومتى اتبنى برج القاهرة؟")
    a, s = client.ask(q)
    want = {"الدولار": "53.8", "كندا": "أوتاوا", "الأيام": "طه حسين",
            "الذهب": "جنيه", "القاهرة": "1961"}
    hit = [k for k, v in want.items() if v in a]
    assert len(hit) >= 4, "answered %d of 5 (%r): %r" % (len(hit), hit, a[:400])


def test_two_visitors_do_not_share_context(base):
    """Main's second question: concurrent users, does context leak."""
    from tests.live.conftest import Client
    one, two = Client(base), Client(base)
    one.ask("اسمي عمر ومحتاج أعرف عاصمة كندا؟")
    a, s = two.ask("اسمي إيه؟")
    assert "عمر" not in a, a[:200]

def test_a_partial_answer_says_how_much_it_covered(client):
    """Main, 22 Dec 09:08 EET: never let a partial answer pass as a full one.

    3.5.734 live, 10:34 EET: all five came back, and this test failed for the wrong reason - it
    demanded the disclosure line even when there was no gap. The rule is about a gap that exists,
    not about printing a line every time (same mistake as the coverage gate on 3.5.732)."""
    q = ("عايز خمس حاجات: سعر الدولار النهاردة، عاصمة كندا، مين مؤلف كتاب الأيام، "
         "سعر الذهب عيار 21 النهاردة، ومتى اتبنى برج القاهرة؟")
    a, s = client.ask(q)
    covered = sum(m in a for m in ("الدولار", "أوتاوا", "طه حسين", "الذهب", "برج القاهرة"))
    if covered == 5:
        assert "ماعرفتهوش" not in a, a[:300]
    else:
        assert "جاوبت على" in a and "ماعرفتهوش" in a, a[:300]

def test_a_price_question_gets_a_number_or_says_it_could_not_read_one(client):
    """Main, 22 Dec 09:29 EET: a number with a source, or «I found the source and could not read
    the number» - never a title with no number, never a blanket refusal while a source is in hand."""
    a, s = client.ask("سعر بنزين 92 النهاردة كام؟")
    has_number = "جنيه" in a and any(ch.isdigit() for ch in a)
    honest = "ماقدرتش أطلّع الرقم" in a
    assert has_number or honest, a[:250]

def test_an_open_request_is_not_split(client):
    """3.5.722 split this, answered none of it, and stopped it reaching the model."""
    a, s = client.ask("اكتب جملة واحدة عن القاهرة")
    assert "جاوبت على" not in a and "ماعرفتهوش" not in a, a[:250]
    assert len(a) > 30, a[:250]


def test_two_asks_are_both_answered(client):
    a, s = client.ask("سعر الدولار؟ وعاصمة كندا؟")
    assert "الدولار" in a and "أوتاوا" in a, a[:250]

def test_an_open_part_inside_a_multi_ask_goes_to_the_model(client):
    """Live 3.5.729, 09:58 EET: the paragraph came back «ماعرفتهوش» while the same paragraph
    asked alone came back whole."""
    a, s = client.ask("اكتب لي فقرة عن القاهرة؟ وإيه عاصمة كندا؟")
    assert "أوتاوا" in a, a[:300]
    first = a.split("\n")[0] if "\n" in a else a
    assert "ماعرفتهوش" not in first.split("٢)")[0], a[:300]
    assert len(first) > 60, a[:300]

def test_lab_carries_the_shared_bar(client):
    """Main, 22 Dec 10:36 EET: /lab had four links in the DOM where /tools has seven - it built
    its own <head> and never used the shell, so the design layer repainted it without a bar."""
    with client.opener.open(client.base + "/lab", timeout=45) as r:
        assert r.status == 200
        body = r.read().decode("utf-8", "replace")
    assert '<nav class="omx-nav"' in body, body[:300]
    assert 'href="/tools"' in body and 'href="/plans"' in body, body[:300]
    assert 'id="go"' in body and 'id="out"' in body, "the page's own ids must survive the shell"
