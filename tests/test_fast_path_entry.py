"""One entry to the fast paths, called once per turn.

The trace on 3.5.761 showed one turn marking self_price three times: the price family was reached
from more than one place and each visit answered on its own. A guard cannot sit in a chain that runs
twice - it does not know which visit produced the reply. Main, 1 Jan 12:35 EET.
"""
import conftest  # noqa: F401

from starlette.testclient import TestClient

import omega.api as api

H = {"origin": "https://omega-ai-z5fx.onrender.com"}


def _ask(q):
    c = TestClient(api.app)
    return str(c.post("/api/webchat", json={"message": q}, headers=H).json().get("answer") or "")


def test_a_how_question_leaves_the_fast_path():
    assert api._fast_path_answer("إزاي أعمل تصميم لوجو بسيط؟") == ""
    assert api._fast_path_answer("إزاي أزود متابعيني على إنستجرام؟") == ""


def test_a_price_question_is_answered_here():
    assert api._fast_path_answer("بكام اللوجو؟").strip()


def test_the_family_runs_once_per_turn(monkeypatch):
    calls = []
    real = api._price_answer

    def counted(msg, has_file=False):
        calls.append(msg)
        return real(msg, has_file)

    monkeypatch.setattr(api, "_price_answer", counted)
    api._FAST_MEMO.set(None)
    first = api._fast_path_answer("بكام اللوجو؟")
    second = api._fast_path_answer("بكام اللوجو؟")
    assert first == second
    assert len(calls) == 1, calls


def test_the_four_free_services_answer_free():
    for q in ("بكام الـCV؟", "بكام البوست؟", "بكام المقال؟", "بكام الغلاف؟"):
        a = _ask(q)
        assert "مجاني" in a, (q, a)
        assert "جنيه" not in a, (q, a)


def test_a_priced_service_answers_with_its_page():
    a = _ask("بكام اللوجو؟")
    assert "/services" in a and "جنيه" not in a, a


def test_an_advice_question_never_gets_a_price_answer():
    a = _ask("إزاي أعمل تصميم لوجو بسيط؟")
    assert "جنيه" not in a, a
