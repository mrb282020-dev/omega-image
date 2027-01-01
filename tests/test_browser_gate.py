"""1.5.1: every endpoint that spends the browser needs the shared key, and /health does not.

Measured on 1.5.0 before the change: `GET /read?url=https://example.com` with no header of any
kind returned 200 and the page's text. The service is not a read proxy - `/act` clicks and types -
so an open endpoint there is a browser working on the owner's account for anyone who knows the
host. These tests hold the door shut and hold `/health` open.

`playwright` is not installed where the suite runs, and `browser_app` imports it at module level,
so the import is stubbed. The gate is what is under test; nothing here starts a browser.
"""
import sys
import types

import pytest
from starlette.testclient import TestClient

KEY = "k" * 40


def _app(monkeypatch, key=KEY):
    fake = types.ModuleType("playwright")
    fake_async = types.ModuleType("playwright.async_api")

    class _PW:
        async def start(self):
            raise RuntimeError("no browser in this test")

    def async_playwright():
        return _PW()

    fake_async.async_playwright = async_playwright
    fake.async_api = fake_async
    monkeypatch.setitem(sys.modules, "playwright", fake)
    monkeypatch.setitem(sys.modules, "playwright.async_api", fake_async)
    if key is None:
        monkeypatch.delenv("OMEGA_BROWSER_KEY", raising=False)
    else:
        monkeypatch.setenv("OMEGA_BROWSER_KEY", key)
    monkeypatch.delitem(sys.modules, "browser_app", raising=False)
    import importlib
    return importlib.import_module("browser_app")


def test_a_call_with_no_key_is_refused(monkeypatch):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/read", params={"url": "https://example.com"})
    assert r.status_code == 401, r.text
    assert r.json().get("error") == "unauthorized"


def test_a_wrong_key_is_refused(monkeypatch):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/read", params={"url": "https://example.com"}, headers={"x-omega-key": "wrong"})
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("path", ["/read", "/act", "/shot", "/pdf", "/collect", "/fingerprint"])
def test_every_endpoint_that_spends_the_browser_is_guarded(monkeypatch, path):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.post(path, json={}) if path in ("/act", "/collect") else c.get(path)
    assert r.status_code == 401, (path, r.status_code, r.text[:120])


def test_a_service_with_no_key_configured_serves_nobody(monkeypatch):
    m = _app(monkeypatch, key=None)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/read", params={"url": "https://example.com"})
    assert r.status_code == 503, r.text
    assert r.json().get("error") == "service key not configured"


def test_health_stays_open_and_says_whether_the_door_is_armed(monkeypatch):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/health")
    assert r.status_code == 200, r.text
    assert r.json()["key_set"] is True
    assert KEY not in r.text, "the health body must never carry the key"


def test_the_right_key_gets_past_the_gate(monkeypatch):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/read", params={"url": "https://example.com"}, headers={"x-omega-key": KEY})
    # It gets through the door; what happens next needs a browser, and there is none here.
    assert r.status_code not in (401, 403), (r.status_code, r.text[:200])


def test_a_hung_handler_gives_the_page_slot_back(monkeypatch):
    """1.5.1 (Main, 1 Jan 06:49 EET): "busy: another page is open" survived until a restart, three
    times on hosting. The slot is an asyncio.Lock held with `async with`, so it releases on an
    exception - what it does not survive is a handler that never returns. The deadline middleware
    cancels such a handler, and the slot comes back."""
    import asyncio
    m = _app(monkeypatch)
    m.DEADLINE_S = 0.2   # the real one is MAX_BUDGET_S + 20; the test only needs it to fire

    @m.APP.get("/slow-probe")
    async def slow_probe():
        await asyncio.sleep(5)

    c = TestClient(m.APP, raise_server_exceptions=False)
    r = c.get("/slow-probe")
    assert r.status_code == 504, r.status_code
    assert m.PAGE_LOCK.locked() is False, "the slot was still held after a cancelled handler"


def test_health_reports_how_long_the_slot_has_been_held(monkeypatch):
    m = _app(monkeypatch)
    c = TestClient(m.APP, raise_server_exceptions=False)
    body = c.get("/health").json()
    assert body.get("busy") is False and body.get("busy_s") == 0, body
