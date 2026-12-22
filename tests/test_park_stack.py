"""3.5.721: a slow park carries the stack that explains it."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_a_slow_park_reports_its_chain(monkeypatch):
    monkeypatch.setitem(api._LOOP_PARKED, "ring", [
        {"sig": "read:1116", "ms": 2750.1, "at": 1000,
         "stack": "ssl.py:1116:read <- api.py:49296:_guarded_open <- api.py:21819:_pool_answer"}])
    monkeypatch.setitem(api._LOOP_LAG, "blocks", [
        {"route": "/api/webchat", "park_ms": 2750.1, "lag": 2.992, "park": "read:1116",
         "is_loop": True, "at": 1000}])
    out = api._park_slow_public()
    assert out and out[0]["park"] == "read:1116"
    assert "_guarded_open" in out[0]["stack"]


def test_a_park_with_no_sample_still_reports(monkeypatch):
    monkeypatch.setitem(api._LOOP_PARKED, "ring", [])
    monkeypatch.setitem(api._LOOP_LAG, "blocks", [
        {"route": "/ready", "park_ms": 1200.0, "lag": 1.1, "park": "read:1116",
         "is_loop": True, "at": 5}])
    out = api._park_slow_public()
    assert out[0]["stack"] == ""
