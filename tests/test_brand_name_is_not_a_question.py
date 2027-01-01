"""A question is not a brand name.

Measured on live 3.5.759, 1 Jan 11:50 EET: «إزاي أختار اسم براند؟» returned a design brief ending
«اللوجو: حرف واحد من اسم إزاي أختار اسم براند؟» - the customer's own question handed back as their
project name. A wrong price is a wrong number; this is the product telling the customer their
question is the name of their business.
"""
import conftest  # noqa: F401

from starlette.testclient import TestClient

import omega.api as api

H = {"origin": "https://omega-ai-z5fx.onrender.com"}


def test_a_question_is_not_a_name():
    assert api._brand_name("إزاي أختار اسم براند؟") == ""
    assert api._brand_name("كيف أعمل لوجو") == ""


def test_a_real_name_survives():
    assert api._brand_name("عايز لوجو لمقهى اسمه سكر") == "سكر"


def test_the_brief_asks_for_a_name_instead_of_building_on_the_question():
    c = TestClient(api.app)
    a = str(c.post("/api/webchat", json={"message": "إزاي أختار اسم براند؟"},
                   headers=H).json().get("answer") or "")
    assert "إزاي أختار اسم براند" not in a, a


def test_a_priced_service_never_answers_with_a_figure():
    """The page link is the target; the guarantee this build makes is that no catalogue figure
    reaches the chat. «بكام الموقع؟» still leaves by the no-source exit rather than the catalogue
    path - recorded, not fixed here."""
    c = TestClient(api.app)
    a = str(c.post("/api/webchat", json={"message": "بكام الموقع؟"}, headers=H).json().get("answer") or "")
    assert "2500" not in a, a
    assert "جنيه" not in a or "/services" in a, a
