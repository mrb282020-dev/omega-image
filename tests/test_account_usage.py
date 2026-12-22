"""3.5.725: the page shows the number the cap enforces, and the address the account signed up with."""
import asyncio, json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api
from starlette.requests import Request


def _req():
    return Request({"type": "http", "method": "GET", "path": "/api/account",
                    "headers": [], "query_string": b"", "client": ("10.0.0.1", 1)})


def test_used_messages_is_the_gate_number(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {"sub": "u-1", "email": "o@example.com"})
    seen = {}

    def _fake_get(key):
        seen["key"] = key
        return 7

    monkeypatch.setattr(api, "_msg_day_get", _fake_get)
    monkeypatch.setattr(api, "_google_sub", lambda r: "")
    resp = asyncio.run(api.api_account(_req()))
    body = json.loads(bytes(resp.body).decode())
    assert body["used_messages"] == 7
    assert seen["key"] == "s:u-1", seen


def test_the_address_comes_from_the_session(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {"sub": "u-1", "email": "o@example.com"})
    monkeypatch.setattr(api, "_msg_day_get", lambda k: 0)
    monkeypatch.setattr(api, "_google_sub", lambda r: "")
    body = json.loads(bytes(asyncio.run(api.api_account(_req())).body).decode())
    assert body["email"] == "o@example.com"


def test_the_model_call_figure_is_its_own_field(monkeypatch):
    monkeypatch.setattr(api, "_read_session", lambda r: {"sub": "u-1", "email": "o@example.com"})
    monkeypatch.setattr(api, "_msg_day_get", lambda k: 3)
    monkeypatch.setattr(api, "_google_sub", lambda r: "")
    body = json.loads(bytes(asyncio.run(api.api_account(_req())).body).decode())
    assert "model_calls" in body and body["used_messages"] == 3


def test_the_account_page_links_to_the_delete_page():
    # 22 Dec: /account/delete answered 200 and nothing in the product pointed at it
    assert 'href="/account/delete"' in api._ACCOUNT_HTML
