"""A service the product does not sell never reaches a customer.

Measured on 3.5.756, 1 Jan 10:49 EET: «إدارة الصفحات» / «إدارة صفحات السوشيال ميديا» in 5 of 8
advice replies, the most repeated service name for that question, and not a row in
SERVICE_CATALOG. A promise nobody can keep is worse than «مش عارف», because the customer plans
around it.

The prompt forbids naming a service outside the catalogue. A rule the model may follow is not a
guard; this is the guard, at the exit of the turn.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import pytest

import omega.api as api

MEASURED = [
    "أفضل حاجة تبدأ بيها هي تصميم البوستات أو إدارة صفحات السوشيال ميديا. استخدام أوميجا مجاني، "
    "والخدمات اللي في قايمة الأسعار بفلوs.",
    "ممكن تبدأ بتقديم خدمات إدارة الصفحات أو كتابة المقالات.",
    "الترجمة وإدارة الصفحات من أفضل الخدمات اللي تبدأ بيها.",
    "1. إدارة صفحات السوشيال ميديا\n2. كتابة المقالات",
    "إدارة السوشيال ميديا حاجة مطلوبة جدًا في السوق المصري.",
]


@pytest.mark.parametrize("reply", MEASURED)
def test_the_invented_name_is_removed(reply):
    out = api._drop_invented_services(reply)
    assert out.strip(), "the guard emptied a reply; the fallback did not run"
    for name in api._INVENTED_SERVICES:
        assert name not in out, (name, out)


def test_the_rest_of_the_reply_survives():
    out = api._drop_invented_services(
        "ممكن تبدأ بتقديم خدمات إدارة الصفحات أو كتابة المقالات.")
    assert "كتابة المقالات" in out, out


def test_a_real_service_is_not_touched():
    """«استوديو التسويق» is a real row on the studio page and sells posts and product descriptions.
    The difference between it and «إدارة الصفحات» is that it exists."""
    real = "استوديو التسويق بيقدم بوستات ووصف منتج."
    assert api._drop_invented_services(real) == real


def test_a_reply_that_was_only_the_invented_name_gets_a_next_step():
    out = api._drop_invented_services("إدارة الصفحات.")
    assert out.strip() and "إدارة" not in out, out
