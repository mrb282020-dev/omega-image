"""Retention: how long each day table keeps its rows, and the one function that enforces it.

The Neon free tier does not grow. `omega_model_usage`, `omega_tool_usage`, `omega_visits`,
`omega_msg_day`, `omega_diag_day`, `omega_anon_messages` and `omega_capture` had no deletion path
at all before this file - every row ever written was still there - so the store fills up and the
product stops. That is a defect nobody feels until the day it stops.

Four rules, from Main (1 Jan 06:20 EET):

1. **Nothing is deleted as a side effect of boot.** `plan()` counts and never writes; `apply()` is
   the only function that deletes, and it runs from an owner action.
2. **Every run records how many rows it touched, per table.** "Cleaned up" without a number is not
   evidence.
3. **A number that comes from a pruned table disappears with it.** That is intended and written
   down: `/owner/stats` shows a 7-day and a 90-day window, both inside the retention window, so
   what it shows is always complete.
4. **No registered account and nothing that belongs to one is ever deleted.** The chat, the memory
   and the documents of a signed-in account are kept until the account itself is deleted. The one
   table here that carries an identity, `omega_anon_messages`, is pruned only for ids that are not
   in `omega_auth_users` - the guard is in the SQL, not in a comment.

The table list is a hard allowlist: no table name ever comes from input, and a name that is not in
`POLICY` cannot be reached by this module at all.
"""
import logging
import time

# table -> (date column, days kept, extra SQL guard or "")
POLICY = {
    "omega_model_usage": ("day", 90, ""),
    "omega_tool_usage": ("day", 90, ""),
    "omega_visits": ("day", 90, ""),
    "omega_msg_day": ("day", 90, ""),
    "omega_diag_day": ("day", 90, ""),
    # Counts of anonymous visitors' messages per day - not the messages. A week is plenty.
    "omega_anon_messages": ("day", 7,
                            "client_id NOT IN (SELECT id FROM omega_auth_users)"),
    # The de-identified capture rows: 30 days, then gone.
    "omega_capture": ("created", 30, ""),
}

# Tables whose rows belong to an account and must never be pruned by this module. Named so a
# future edit has to delete a line that says so out loud.
NEVER = ("omega_auth_users", "omega_auth_tokens", "omega_memory", "omega_docs",
         "omega_doc_chunks", "omega_kv", "omega_know")

LOG = logging.getLogger("omega.retention")


def _cutoff(col: str, days: int, today=None) -> str:
    """The first day that is kept. `day` columns compare against a date, `created` against a day
    boundary in UTC - one form for each, because a date compared to a timestamp is a silent bug."""
    t = float(today if today is not None else time.time()) - int(days) * 86400
    d = time.strftime("%Y-%m-%d", time.gmtime(t))
    return d + " 00:00:00" if col == "created" else d


def _where(col: str, guard: str) -> str:
    clause = "%s < $1" % col
    if guard:
        clause += " AND (" + guard + ")"
    return clause


def plan(sql, today=None) -> dict:
    """Counts only. Never deletes, never raises, never touches a table outside `POLICY`."""
    out = {"at": int(time.time()), "would_delete": {}, "cutoffs": {}, "errors": {}}
    for table, (col, days, guard) in POLICY.items():
        if table in NEVER:  # a policy that names a protected table is a bug, not a job
            out["errors"][table] = "protected table in POLICY"
            continue
        cut = _cutoff(col, days, today)
        out["cutoffs"][table] = cut
        try:
            r = sql("SELECT count(*) AS n FROM %s WHERE %s" % (table, _where(col, guard)), [cut])
            row = ((r or {}).get("rows") or [{}])[0]
            out["would_delete"][table] = int(row.get("n") or 0)
        except Exception as exc:  # noqa: BLE001 - a table that is missing is not a failed run
            out["errors"][table] = repr(exc)[:160]
    out["total"] = sum(out["would_delete"].values())
    return out


def apply(sql, today=None) -> dict:
    """Deletes what `plan` counted. Returns the number of rows each table actually lost."""
    out = {"at": int(time.time()), "deleted": {}, "cutoffs": {}, "errors": {}}
    for table, (col, days, guard) in POLICY.items():
        if table in NEVER:
            out["errors"][table] = "protected table in POLICY"
            continue
        cut = _cutoff(col, days, today)
        out["cutoffs"][table] = cut
        try:
            r = sql("WITH d AS (DELETE FROM %s WHERE %s RETURNING 1) SELECT count(*) AS n FROM d"
                    % (table, _where(col, guard)), [cut])
            row = ((r or {}).get("rows") or [{}])[0]
            out["deleted"][table] = int(row.get("n") or 0)
        except Exception as exc:  # noqa: BLE001 - one table failing must not stop the others
            out["deleted"][table] = 0
            out["errors"][table] = repr(exc)[:160]
    out["total"] = sum(out["deleted"].values())
    LOG.info("retention applied total=%d per_table=%r", out["total"], out["deleted"])
    return out
