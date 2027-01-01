"""3.5.751: the browser read must outlast the real read, and a read that runs out must say so.

Hosting measured the deployed service twice on 1 Jan: 10.6s and 10.7s for one page. The map's own
ceiling was 8 seconds, so every read was cut before the page arrived, the function returned
0 characters, and the second door looked open while it was shut. No exception, no log. That is the
failure this file exists to prevent from coming back.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from omega import source_map as sm

MEASURED_LIVE_S = 10.7   # hosting, 1 Jan 2027, twice


class _Svc(BaseHTTPRequestHandler):
    """A stand-in for the browser service: /health answers at once, /read takes `delay`."""

    delay = 0.3
    text = "نص الصفحة اللي رجعت"

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/health"):
            body = json.dumps({"ok": True, "key_set": True}).encode()
        else:
            time.sleep(self.delay)
            body = json.dumps({"ok": True, "url": "https://example.com/", "title": "t",
                               "text": self.text}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def service(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Svc)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    monkeypatch.setattr(sm, "BROWSER", "http://127.0.0.1:%d" % srv.server_port)
    monkeypatch.setattr(sm, "BROWSER_KEY", "k" * 40)
    yield srv
    srv.shutdown()


def test_the_ceiling_is_above_the_measured_read():
    assert sm.BROWSER_READ_MAX_S > MEASURED_LIVE_S, (
        "the cap is %.1fs and the real read is %.1fs - a cap below the real time fails silently"
        % (sm.BROWSER_READ_MAX_S, MEASURED_LIVE_S))


def test_a_read_that_finishes_inside_the_ceiling_returns_its_text(service):
    _Svc.delay = 0.3
    st, text = sm._browser_read("https://example.com", ms=10.0)
    assert st == 200 and "نص الصفحة" in text, (st, text[:80])


def test_a_read_that_runs_out_raises_instead_of_returning_nothing(service):
    _Svc.delay = 3.0
    t0 = time.time()
    with pytest.raises(RuntimeError) as e:
        sm._browser_read("https://example.com", ms=2.5)
    assert "browser read" in str(e.value)
    assert time.time() - t0 < 6.0


def test_an_empty_page_is_an_error_not_a_200(service):
    _Svc.delay = 0.0
    old = _Svc.text
    _Svc.text = ""
    try:
        with pytest.raises(RuntimeError):
            sm._browser_read("https://example.com", ms=5.0)
    finally:
        _Svc.text = old
