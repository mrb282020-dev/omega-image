"""Retention: counts before deletes, an allowlist of tables, and nothing that belongs to an account.

Main, 1 Jan 06:20 EET: the day tables grow forever on a free Neon tier, so they fill up and stop the
product. The rules that make this safe are in the module's docstring; these tests hold them.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path

import pytest

from omega import retention as r


class _Sql:
    """Records every statement and answers each count with a number the test sets."""

    def __init__(self, counts=None):
        self.statements = []
        self.counts = counts or {}

    def __call__(self, sql, params=None):
        self.statements.append((" ".join(str(sql).split()), list(params or [])))
        for table, n in self.counts.items():
            if table in sql:
                return {"rows": [{"n": n}]}
        return {"rows": [{"n": 0}]}


def test_plan_never_deletes():
    sql = _Sql({"omega_visits": 12})
    out = r.plan(sql)
    assert out["would_delete"]["omega_visits"] == 12
    assert out["total"] == sum(out["would_delete"].values())
    assert all(s[0].startswith("SELECT") for s in sql.statements), "plan wrote to the store"
    assert not any("DELETE" in s[0] for s in sql.statements)


def test_apply_deletes_and_counts_per_table():
    sql = _Sql({"omega_visits": 7, "omega_capture": 3})
    out = r.apply(sql)
    assert out["deleted"]["omega_visits"] == 7
    assert out["deleted"]["omega_capture"] == 3
    assert out["total"] == sum(out["deleted"].values())
    assert all(s[0].startswith("WITH d AS (DELETE") for s in sql.statements)


def test_only_tables_in_the_policy_are_ever_reached():
    """The delete target is what matters: a protected table may appear inside a guard subquery
    (that is how a registered account's rows are kept), but it must never be deleted from."""
    sql = _Sql()
    r.apply(sql)
    for stmt, _ in sql.statements:
        target = stmt.split("DELETE FROM ", 1)[-1].split(" ", 1)[0]
        assert target in r.POLICY, (target, stmt)
        for protected in r.NEVER:
            assert "DELETE FROM " + protected not in stmt, stmt


def test_the_anonymous_table_is_pruned_only_outside_the_accounts():
    sql = _Sql()
    r.apply(sql)
    anon = [s for s, _ in sql.statements if "omega_anon_messages" in s]
    assert anon, "the anonymous table was not in the run"
    assert "client_id NOT IN (SELECT id FROM omega_auth_users)" in anon[0], anon[0]


def test_a_missing_table_is_an_error_for_that_table_only():
    def sql(stmt, params=None):
        if "omega_diag_day" in stmt:
            raise RuntimeError("relation does not exist")
        return {"rows": [{"n": 2}]}
    out = r.apply(sql)
    assert "omega_diag_day" in out["errors"]
    assert out["deleted"]["omega_visits"] == 2, "one broken table stopped the others"


def test_the_cutoffs_match_the_agreed_periods():
    # today = 2027-01-01 00:00 UTC; the day is subtracted, so 90 days back is 2026-10-03.
    t = 1798761600.0
    assert r._cutoff("day", 90, t) == "2026-10-03"
    assert r._cutoff("day", 7, t) == "2026-12-25"
    assert r._cutoff("created", 30, t) == "2026-12-02 00:00:00"


def test_the_owner_actions_are_owner_only():
    """The plan is readable in /health; the delete is not, and neither is the stats page.

    Asserted on the route table, which is the gate every request passes through - not on a live
    response, which in this environment answers 503 for a reason that has nothing to do with this
    change (no store configured)."""
    import omega.api as api
    decl = {k: v[0] for k, v in api._ROUTE_DECL.items()}
    assert decl[("GET", "/owner/stats")] == "owner"
    assert decl[("POST", "/api/retention/apply")] == "owner"
