"""3.5.743 (Main 04:48): a table that was never created is a feature that is not there.

Twelve tables were missing from the fresh database for ten days. The store answered 400, the code
swallowed it, and "no data" and "no table" read the same. These tests keep the three new promises:
the schema is created at boot from the code's own DDL, a missing table is named instead of hidden,
and a partial account delete says so instead of answering 500.
"""
import re

from omega import api, schema


def test_the_schema_module_carries_every_table_the_code_creates():
    names = {t.split("(")[0].split()[-1] for t in schema.TABLES}
    for expected in ("omega_docs", "omega_avatar", "omega_api_tokens", "omega_anim_jobs",
                     "acc_company", "bot_site", "omega_kv"):
        assert expected in names, expected
    assert all("CREATE TABLE IF NOT EXISTS" in t for t in schema.TABLES)
    # the SQLite store's tables must not be asked of Postgres
    assert not (set(schema.names()) & {"tasks", "approvals", "messages", "notes",
                                       "proposals", "audit_log"})


def test_every_statement_is_idempotent():
    for stmt in schema.TABLES:
        assert "IF NOT EXISTS" in stmt.upper(), stmt[:60]


def test_a_missing_relation_is_named_from_the_store_error():
    msg = 'RuntimeError(\'store HTTP 400: relation "omega_docs" does not exist\')'
    assert api._schema_names_from_error(msg) == "omega_docs"
    assert api._schema_names_from_error("store HTTP 400") == ""


def test_boot_creates_then_verifies(monkeypatch):
    ran = []

    def fake_sql(q, params=None):
        ran.append(q)
        if "information_schema" in q:
            return {"rows": [{"table_name": "omega_kv"}]}
        return {"command": "CREATE"}

    monkeypatch.setattr(api, "_neon_sql", fake_sql)
    api._SCHEMA["missing"] = []
    api._SCHEMA["ok"] = 0
    api._schema_boot()
    assert len(ran) == len(schema.TABLES) + 1          # every DDL, then one read
    assert api._SCHEMA["ok"] == len(schema.TABLES)
    assert "omega_docs" in api._SCHEMA["missing"]      # the verify step noticed


def test_boot_never_raises_when_the_store_is_down(monkeypatch):
    monkeypatch.setattr(api, "_neon_sql", lambda q, params=None: None)
    api._SCHEMA["failed"] = {}
    api._schema_boot()                                  # must not raise
    assert api._SCHEMA["failed"], "a store that cannot create must be recorded, not swallowed"


def test_the_delete_page_states_a_partial_failure_instead_of_500():
    src = open(api.__file__, encoding="utf-8").read()
    block = src[src.index("delete incomplete sub="):]
    block = block[:block.index("_forced = False")]
    assert "_acct_page(\"الحذف ما كملش\", body, 200)" in block, "a partial delete must not answer 500"
    assert "_labels[:8]" in block, "the steps that did not go must be named"
