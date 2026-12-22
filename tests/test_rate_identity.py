"""3.5.718: the chat limit counts a person, not an address, and it is two limits."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


class _Req:
    def __init__(self, cookies=None):
        self.cookies = cookies or {}


def test_a_signed_in_person_is_the_key(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {"sub": "u-1"})
    assert api._rl_identity(_Req()).startswith("s:")


def test_a_visitor_cookie_is_the_key(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {})
    key = api._rl_identity(_Req({api._ANON_COOKIE: "abc123"}))
    assert key.startswith("v:") and "abc123" in key


def test_only_a_caller_with_neither_falls_back_to_the_address(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {})
    assert api._rl_identity(_Req()).startswith("ip:")


def test_two_people_behind_one_address_get_two_keys(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {})
    a = api._rl_identity(_Req({api._ANON_COOKIE: "one"}))
    b = api._rl_identity(_Req({api._ANON_COOKIE: "two"}))
    assert a != b


def test_the_burst_wall_stops_a_flood_and_the_long_wall_is_wider():
    burst = api._RL_BURST["/api/webchat"]
    long_rule = dict((r[0], r) for r in api._RL_RULES)["/api/webchat"]
    assert burst[0] < long_rule[1]
    assert burst[1] < long_rule[2]


def test_a_burst_is_refused_after_its_limit():
    key = "test-burst-" + str(id(object()))
    limit, window = 2, 60.0
    assert api._rl_hit("t:burst", key, limit, window)[0] is True
    assert api._rl_hit("t:burst", key, limit, window)[0] is True
    ok, retry = api._rl_hit("t:burst", key, limit, window)
    assert ok is False and retry >= 1


def test_the_refusal_is_a_sentence_a_person_can_read():
    resp = api._rl_refuse(("/api/webchat", 240, 3600.0), 120, "/api/webchat")
    assert resp.status_code == 429
    import json
    body = json.loads(bytes(resp.body).decode("utf-8"))
    assert "استنى" in body["answer"] and body["answer"] == body["message"]
    assert resp.headers.get("retry-after") == "120"
