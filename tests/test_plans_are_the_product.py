"""Plans are the product; the chat does not print a separate price.

3.5.760 (Omar, 1 Jan 11:47, via Main): «الباقات هي المنتج. مفيش سعر منفصل جوه الشات.» A feature
inside a plan is answered with the plan; a service with its own page is answered with its name and
that page. The figures live on the pages, so a stale number cannot reach a customer and nothing in
the chat can be negotiated against a number the model misread.
"""
import conftest  # noqa: F401

import pytest

import omega.api as api


def _rows(*names):
    out = []
    for n in names:
        out += [r for r in api.SERVICE_CATALOG if str(r.get("name") or "") == n]
    return out


@pytest.mark.parametrize("name,question", [
    ("سيرة ذاتية", "بكام الـCV؟"),
    ("وصف منتج", "بكام وصف المنتج؟"),
    ("غلاف", "بكام الغلاف؟"),
])
def test_a_plan_feature_answers_with_the_plan(name, question):
    out = api._catalog_price_answer(_rows(name), question)
    assert ("خطة" in out or "مجاني" in out), out
    assert "جنيه" not in out, out


@pytest.mark.parametrize("name,question", [
    ("لوجو", "بكام اللوجو؟"),
    ("موقع شركة", "بكام الموقع؟"),
    ("حارس الشركات", "بكام حارس الشركات؟"),
    ("فاحص المحتوى", "بكام فاحص المحتوى؟"),
])
def test_a_priced_service_points_at_its_page(name, question):
    out = api._catalog_price_answer(_rows(name), question)
    assert "/services" in out, out
    assert "جنيه" not in out, out


def test_two_services_name_both_and_point_at_the_page():
    out = api._catalog_price_answer(_rows("مقال", "سيرة ذاتية"), "بكام المقال والسيرة؟")
    assert "مقال" in out and "سيرة ذاتية" in out and "/services" in out, out
    assert "جنيه" not in out, out


def test_the_self_price_answer_carries_the_plans_only():
    out = api._self_price_text()
    assert "299" in out and "999" in out, out
    for row in api.SERVICE_CATALOG:
        if str(row.get("kind")) in ("priced", "quoted"):
            assert str(row.get("price_text") or "") not in out, row.get("name")


def test_no_catalogue_figure_reaches_the_prompt():
    prompt = api._system_for(api.WEB_SYSTEM_AR, "بكام اللوجو؟")
    assert "300 جنيه لوحده" not in prompt
    assert "خطط أوميجا" in prompt
