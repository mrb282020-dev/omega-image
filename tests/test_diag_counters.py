"""3.5.731: a diagnostic counter survives a deploy, or it is a snapshot pretending to be one."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


class _FakeStore:
    """A store that keeps rows, so a simulated restart can read what the last process wrote."""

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


def test_the_number_survives_a_restart(monkeypatch):
    store = _FakeStore()
    monkeypatch.setattr(api, "_neon_sql", store)
    monkeypatch.setattr(api, "_DIAG_MEM", {})
    monkeypatch.setattr(api, "_DIAG_DDL", {"done": False})
    api._diag_bump("value_missing")
    api._diag_bump("value_missing")
    # simulate the next deploy: the process memory is gone, the store is not
    monkeypatch.setattr(api, "_DIAG_MEM", {})
    assert api._diag_read("value_missing") == 2


def test_an_unreadable_store_never_raises(monkeypatch):
    def _boom(sql, params=None):
        raise RuntimeError("store down")

    monkeypatch.setattr(api, "_neon_sql", _boom)
    monkeypatch.setattr(api, "_DIAG_MEM", {})
    monkeypatch.setattr(api, "_DIAG_DDL", {"done": True})
    assert api._diag_read("value_missing") == 0
