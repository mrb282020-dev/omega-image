"""3.5.750: the leak guard's second answer is counted, so "how often do we pay twice" has a number.

Row 3 of the open queue in `docs/ENGINEERING.md`: `leak_regen` in `/health`. Until now a
regeneration was only visible as a slow turn; nothing said whether it happened once a week or on
every reply. The count lives in the day store (`_diag_bump`), not in process memory, because a
counter that starts at zero on every deploy cannot answer the question it exists for.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import pytest
from starlette.testclient import TestClient

import omega.api as api


class _FakeStore:
    def __init__(self):
        self.rows = {}

    def __call__(self, sql, params=None):
        params = params or []
        if sql.startswith("CREATE"):
            return {"rows": []}
        if sql.startswith("INSERT"):
            name, day, n = params[0], params[1], int(params[2])
            self.rows[(name, day)] = int(self.rows.get((name, day), 0)) + n
            return {"rows": []}
        if sql.startswith("SELECT"):
            name, day = params[0], params[1]
            return {"rows": [{"n": int(self.rows.get((name, day), 0))}]}
        return {"rows": []}


@pytest.fixture()
def store(monkeypatch):
    s = _FakeStore()
    monkeypatch.setattr(api, "_neon_sql", s)
    monkeypatch.setattr(api, "_DIAG_MEM", {})
    monkeypatch.setattr(api, "_DIAG_DDL", {"done": True})
    return s


def _leaky_once(monkeypatch, answers):
    """`_prompt_leak_span` says the answers in `answers` leak, and nothing else does."""
    seen = {"i": 0}

    def span(ans, msg=""):
        i = seen["i"]
        seen["i"] += 1
        return "leak" if i < len(answers) and answers[i] else ""

    def core(*_a, **_k):
        return "الرد رقم %d" % seen["i"], []

    monkeypatch.setattr(api, "_prompt_leak_span", span)
    monkeypatch.setattr(api, "_core_answer_unguarded", core)


def test_a_regeneration_is_counted(store, monkeypatch):
    _leaky_once(monkeypatch, [True, False])
    ans, srcs = api._core_answer_leakguarded("سؤال", sub="")
    assert ans.startswith("الرد رقم"), ans          # the second answer is the one that shipped
    assert api._diag_read("leak_regen") == 1
    assert api._diag_read("leak_replaced") == 0


def test_a_second_leak_is_counted_as_a_replacement(store, monkeypatch):
    _leaky_once(monkeypatch, [True, True])
    ans, srcs = api._core_answer_leakguarded("سؤال", sub="")
    assert ans == api._LEAK_REFUSAL
    assert api._diag_read("leak_regen") == 1
    assert api._diag_read("leak_replaced") == 1


def test_a_clean_answer_costs_nothing(store, monkeypatch):
    _leaky_once(monkeypatch, [False])
    api._core_answer_leakguarded("سؤال", sub="")
    assert api._diag_read("leak_regen") == 0
    assert api._diag_read("leak_replaced") == 0


def test_health_carries_the_counter(store, monkeypatch):
    monkeypatch.setattr(api, "_diag_read", lambda name: {"leak_regen": 3, "leak_replaced": 1}.get(name, 0))
    body = TestClient(api.app, follow_redirects=False).get("/health").json()
    assert body["leak_regen"]["n"] == 3, body.get("leak_regen")
    assert body["leak_regen"]["replaced"] == 1, body.get("leak_regen")
    assert body["leak_regen"]["day"], body.get("leak_regen")
