"""3.5.750: "open this link" reads through the deployed service's `/read`, with the key.

The embedded client posts to `/browser-run`, which the deployed app does not serve - measured
1 Jan 06:13 EET, 404 on GET and POST. This path reads through `/read` instead, the same route and
the same key `source_map` uses, so there is one service and one door.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import json
import urllib.error

import pytest

import omega.api as api


def test_without_a_key_it_says_not_configured(monkeypatch):
    monkeypatch.setattr(api, "_BROWSER_KEY", "")
    assert api._open_link("https://example.com")["error"] == "browser_not_configured"


def test_a_refusal_from_the_service_is_a_sentence_not_page_text(monkeypatch):
    monkeypatch.setattr(api, "_BROWSER_KEY", "k" * 40)

    def boom(url, timeout=None, ua=None, headers=None):
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(api, "_http_text", boom)
    r = api._open_link("https://example.com")
    assert r["ok"] is False and r["error"] == "unauthorized"


def test_a_dead_service_is_not_a_crash(monkeypatch):
    monkeypatch.setattr(api, "_BROWSER_KEY", "k" * 40)

    def boom(*_a, **_k):
        raise TimeoutError("no answer")

    monkeypatch.setattr(api, "_http_text", boom)
    assert api._open_link("https://example.com")["error"] == "service_down"


def test_a_page_comes_back_with_its_title_and_text(monkeypatch):
    monkeypatch.setattr(api, "_BROWSER_KEY", "k" * 40)
    seen = {}

    def ok(url, timeout=None, ua=None, headers=None):
        seen["url"], seen["headers"] = url, dict(headers or {})
        return json.dumps({"ok": True, "url": "https://example.com/", "title": "Example Domain",
                           "text": "نص الصفحة"})

    monkeypatch.setattr(api, "_http_text", ok)
    r = api._open_link("https://example.com")
    assert r["ok"] is True and r["title"] == "Example Domain" and "نص" in r["text"]
    assert "/read?" in seen["url"] and "url=https" in seen["url"]
    assert seen["headers"].get("x-omega-key") == "k" * 40, "the key did not travel with the call"


def test_html_instead_of_json_is_not_a_page(monkeypatch):
    """The Space answers 206 with Gradio HTML on every path; that must not become an answer."""
    monkeypatch.setattr(api, "_BROWSER_KEY", "k" * 40)
    monkeypatch.setattr(api, "_http_text", lambda *a, **k: "<!DOCTYPE html><html>…</html>")
    assert api._open_link("https://example.com")["error"] == "bad_response"


def test_the_page_text_is_capped(monkeypatch):
    monkeypatch.setattr(api, "_BROWSER_KEY", "k" * 40)
    big = "ا" * 50000
    monkeypatch.setattr(api, "_http_text",
                        lambda *a, **k: json.dumps({"ok": True, "text": big, "title": "t"}))
    assert len(api._open_link("https://example.com")["text"]) == api._OPEN_LINK_MAX
