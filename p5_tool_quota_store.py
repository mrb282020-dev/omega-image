"""Patch P5: the public tool quota becomes one store row, not one dict per worker.

Measured on 3.5.402, one IP, POST /api/tools/summarize, six identical calls in a row:
  left_today = 9, 1, 8, 7, 429, 6
A single counter cannot go 9 -> 1 -> 8, and it cannot refuse a call while another call in the
same minute says 6 left. Those are separate process-local counters answering in turn.

Source: /api/tools/{tid} calls _tool_run_ok(), which reads and writes _TOOL_DAY, a plain dict
in module memory (overlay_api.py, 3.5.263-era snapshot; the live route's response shape and
429 text match it exactly). Consequences:
  - the daily cap per identity is cap x worker processes, not cap (at least 3 counters seen);
  - every restart or deploy hands the whole allowance back;
  - "left_today" is whichever worker answered, so the page can show 6 left and then refuse;
  - this route has no global ceiling of its own (the old _TOOL_DAILY_GLOBAL guarded
    _tool_gate, a different path), so the ceiling is per IP only: 28 tools x their caps x workers.

Fix: one atomic statement per call against omega_tool_usage, the table the rest of the quota
code already uses (same primary key: client_id, day, tool).
  INSERT ... ON CONFLICT DO UPDATE SET calls = calls + 1 WHERE calls < cap RETURNING calls
A returned row means the call may run and carries the count the refusal will also read; no row
means the cap is reached. The number the page shows and the number that refuses are now the
same number, across workers and across deploys.

Kept unchanged: identity (sub, else the client IP), the per-tool caps from _tool_cap, the 429
text, the fail-open behaviour. If the store cannot answer, the old process-local count still
applies, so an outage never takes the tool pages down.

Identity is NOT changed here on purpose. The cap is per IP, so a shared carrier NAT (Egyptian
mobile networks in particular) shares one allowance between strangers; keying on the visitor id
instead would make a client-chosen cookie a free reset again until P4 signs it. The order that
works: land P4, then key = sub or signed visitor id or IP, with the IP kept as a backstop.

Acceptance test on a preview deploy (one IP, cap 10 for summarize):
  1. Calls 1-10: 200, and left_today 9,8,7,6,5,4,3,2,1,0 in order, with no jumps.
  2. Call 11: 429, and it stays 429 after the next deploy or restart (the counter is in the store).
  3. Two workers answering in turn: left_today never increases between consecutive calls.
  4. Store unreachable: calls are still answered, no 500, and the 429 still fires at cap in
     that process.
  5. GET /api/tools/usage (owner) counts these calls, since they are rows in omega_tool_usage now.

Version marker: OMEGA_PATCH_VERSION (default 3.5.419); it becomes "<version>-tool-quota" in the
inserted comment and in the idempotency check, so a re-run with the same version refuses and a
different version is a different patch.

Applies to /app/omega/api.py after the current patch chain. Fails loudly if the anchors moved.
"""
import os

VER = str(os.environ.get("OMEGA_PATCH_VERSION") or "3.5.419").strip()
MARK = VER + "-tool-quota"

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

if MARK in s:
    raise SystemExit("already applied: " + MARK)

# ---------------------------------------------------------------- 1. the counter
OLD_FN = '''def _tool_run_ok(tid: str, who: str, plan: str, cap: int) -> bool:
    day = _time.strftime("%Y-%m-%d")
    key = "%s|%s|%s" % (tid, who, day)
    if len(_TOOL_DAY) > 5000:
        _TOOL_DAY.clear()
    n = int(_TOOL_DAY.get(key) or 0)
    if n >= cap:
        return False
    _TOOL_DAY[key] = n + 1
    return True
'''

NEW_FN = '''_TOOL_QUOTA_DIAG = {"store": False, "ok": 0, "fail": 0, "last": ""}


def _tool_quota_note_fail(why: str) -> None:
    """A store failure must never be silent: a fail-open that looks like a working cap is how the
    per-process dict survived this long. Counted, and logged at warning on the first five and then
    every hundredth, so a permanently broken counter says so without flooding the log."""
    try:
        _TOOL_QUOTA_DIAG["store"] = False
        _TOOL_QUOTA_DIAG["fail"] = int(_TOOL_QUOTA_DIAG.get("fail") or 0) + 1
        _TOOL_QUOTA_DIAG["last"] = str(why or "")[:200]
        _n = int(_TOOL_QUOTA_DIAG["fail"])
        if _n <= 5 or _n % 100 == 0:
            logging.getLogger("omega.tool_quota").warning(
                "tool quota store unavailable (%d): %s", _n, str(why or "")[:200])
    except Exception:  # noqa: BLE001 - a counter never takes the page down
        pass


def _tool_run_ok(tid: str, who: str, plan: str, cap: int) -> int:
    """Calls left today after this one; -1 when the cap is reached.

    {MARK} (infra, 2026-12-15): the counter was a process-local dict, so the cap was
    cap x workers, every restart handed the allowance back, and "left_today" came from whichever
    worker answered (measured: 9, 1, 8, 7, 429, 6 on six identical calls). The store is the
    counter now, in one statement, so the cap is the cap and the number shown is the number that
    refuses. _tool_ddl() runs first: without it the INSERT hits a table that may not exist yet,
    the statement errors, and every call falls open - which is the same as no counter at all.
    Identity key: `who` is the caller's sub when signed in, otherwise the client IP. The
    omega_visitor cookie is not used here on purpose; after P4 signs it, key on sub or the signed
    id and keep the IP as a backstop for shared carrier NATs.
    """
    day = _time.strftime("%Y-%m-%d")
    try:
        _ddl_ok = bool(_tool_ddl())
    except Exception as exc:  # noqa: BLE001 - the quota never takes the page down
        _ddl_ok = False
        _tool_quota_note_fail("ddl: " + repr(exc)[:160])
    if _ddl_ok:
        try:
            r = _neon_sql(
                "INSERT INTO omega_tool_usage(client_id,day,tool,calls) VALUES($1,$2::date,$3,1) "
                "ON CONFLICT (client_id,day,tool) DO UPDATE SET calls=omega_tool_usage.calls+1 "
                "WHERE omega_tool_usage.calls < $4 RETURNING calls",
                [str(who)[:120], day, str(tid)[:20], int(cap)])
            if r is None:
                _tool_quota_note_fail("store returned None")
            else:
                rows = r.get("rows") or []
                if not rows:
                    _TOOL_QUOTA_DIAG["store"] = True
                    _TOOL_QUOTA_DIAG["ok"] = int(_TOOL_QUOTA_DIAG.get("ok") or 0) + 1
                    return -1                      # the conditional update matched: at cap
                try:
                    n = int(rows[0].get("calls") or 1)
                except Exception:  # noqa: BLE001 - a row we cannot read is a call we allowed
                    n = 1
                _TOOL_QUOTA_DIAG["store"] = True
                _TOOL_QUOTA_DIAG["ok"] = int(_TOOL_QUOTA_DIAG.get("ok") or 0) + 1
                return max(0, int(cap) - n)
        except Exception as exc:  # noqa: BLE001 - the quota never takes the page down
            _tool_quota_note_fail("statement: " + repr(exc)[:160])
    else:
        if not _TOOL_QUOTA_DIAG.get("fail"):
            _tool_quota_note_fail("tool ddl unavailable")
    # Fail-open, and visibly so: the response carries "quota": "unmetered" when this path runs.
    key = "%s|%s|%s" % (tid, who, day)
    if len(_TOOL_DAY) > 5000:
        _TOOL_DAY.clear()
    n = int(_TOOL_DAY.get(key) or 0)
    if n >= cap:
        return -1
    _TOOL_DAY[key] = n + 1
    return max(0, int(cap) - (n + 1))
'''

if s.count(OLD_FN) != 1:
    raise SystemExit("anchor _tool_run_ok matched %d times" % s.count(OLD_FN))
NEW_FN = NEW_FN.replace("{MARK}", MARK)
s = s.replace(OLD_FN, NEW_FN)

# ---------------------------------------------------------------- 2. the call site in tool_run
OLD_CHECK = '''    if not _tool_run_ok(tid, who, plan, cap):
        return JSONResponse({"error": "وصلت حد الأداة النهاردة (%d). جرّب بكرة، أو اعمل حساب للحد الأعلى." % cap},
                            status_code=429)
'''
NEW_CHECK = '''    _left = _tool_run_ok(tid, who, plan, cap)
    if _left < 0:
        return JSONResponse({"error": "وصلت حد الأداة النهاردة (%d). جرّب بكرة، أو اعمل حساب للحد الأعلى." % cap},
                            status_code=429)
'''
if s.count(OLD_CHECK) != 1:
    raise SystemExit("anchor tool_run cap check matched %d times" % s.count(OLD_CHECK))
s = s.replace(OLD_CHECK, NEW_CHECK)

# ---------------------------------------------------------------- 3. left_today from the same count
OLD_LEFT = '"left_today": max(0, cap - int(_TOOL_DAY.get("%s|%s|%s" % (tid, who, _time.strftime("%Y-%m-%d")), 0)))'
NEW_LEFT = ('"left_today": _left, "quota": ("store" if _TOOL_QUOTA_DIAG.get("store") '
            'else "unmetered")')
if s.count(OLD_LEFT) != 1:
    raise SystemExit("anchor left_today matched %d times" % s.count(OLD_LEFT))
s = s.replace(OLD_LEFT, NEW_LEFT)

open(p, "w", encoding="utf-8").write(s)
print("applied " + MARK)
