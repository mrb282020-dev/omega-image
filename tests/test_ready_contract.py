"""3.5.751+ (Main, 1 Jan 09:46): /ready is how another agent learns a new build is live.

The style trainer polls /ready and compares `version` with the version it last measured. If either
`version` or `started_at` disappears, the measurement stops silently - nobody is told, and the next
five deploys go unmeasured exactly like the five before 3.5.751 did. So the shape is a contract,
not a convenience, and this test holds it.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
from starlette.testclient import TestClient
from omega import api


def _body():
    return TestClient(api.app).get("/ready").json()


def _not_ready_body():
    """The 503 answer: no store in the test environment, so this is the real not-ready shape."""
    r = TestClient(api.app).get("/ready")
    assert r.status_code in (200, 503), r.status_code
    return r.json()


def test_ready_names_the_build():
    body = _body()
    assert body.get("version") == api.VERSION, body
    assert str(body.get("version") or "").strip(), body


def test_ready_says_when_this_process_started():
    """Both answers, ready and not ready: a watcher cannot tell a new instance from a cached one
    without it, and a not-ready window is exactly when nobody is watching the version."""
    for body in (_body(), _not_ready_body()):
        started = str(body.get("started_at") or "")
        assert started, body
        assert started.endswith("Z") and "T" in started, started
    assert started, "started_at is how a watcher tells a new instance from a cached answer"
    # ISO-8601 UTC, the shape every reader of this endpoint parses
    assert started.endswith("Z") and "T" in started, started


def test_ready_still_answers_the_question_it_was_built_for():
    for body in (_body(), _not_ready_body()):
        assert "ready" in body, body
        assert "uptime_s" in body, body
