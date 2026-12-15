"""One counter for the per-IP daily tool cap, not one dict per worker.

Measured on 3.5.415, 15 Dec: ten sequential POSTs to /api/tools/summarize from one IP
against a stated cap of 10 returned left_today 9, 9, 8, 7, 6, 5, 8, 7, 9, 4 - a different
dict in every worker - and eight parallel calls after them all returned 200. Eighteen
model calls against a cap of 10, nothing refused.

The counter is now a SQLite row, spent inside a BEGIN IMMEDIATE transaction, so the
workers of one instance serialise on it: call n sees n, and call cap+1 is refused.

Nothing here touches the price code.
"""
from __future__ import annotations

import ast
import os
import re
import sys

PATH = os.environ.get("OMEGA_API") or "omega/api.py"
VERSION = os.environ.get("OMEGA_PATCH_VERSION") or ""

OLD_DICT = "_TOOL_DAY = {}\n"
OLD_RUN_OK = '''def _tool_run_ok(tid: str, who: str, plan: str, cap: int) -> bool:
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

NEW_BLOCK = '''_TOOL_DAY = {}
# 3.5.419: the cap is one counter for the whole box, not one dict per worker. It lived in a
# dict, so ten sequential calls from one IP came back 9, 9, 8, 7, 6, 5, 8, 7, 9, 4 and eight
# parallel calls after them all succeeded: 18 model calls against a cap of 10. The count is a
# SQLite row now, spent inside BEGIN IMMEDIATE, which serialises the workers of one instance.
_TOOL_DAY_DB = (os.environ.get("OMEGA_TOOLDAY_DB") or "/tmp/omega-toolday.sqlite3").strip()
_TOOL_DAY_READY = {"ok": False}


def _tool_day_conn():
    """A fresh connection per call: a SQLite connection is not shared across threads."""
    import sqlite3  # noqa: PLC0415 - stdlib, imported where it is used
    c = sqlite3.connect(_TOOL_DAY_DB, timeout=5.0, isolation_level=None)
    c.execute("PRAGMA busy_timeout=5000")
    if not _TOOL_DAY_READY["ok"]:
        c.execute("CREATE TABLE IF NOT EXISTS tool_day ("
                  "tid TEXT NOT NULL, who TEXT NOT NULL, day TEXT NOT NULL, n INTEGER NOT NULL, "
                  "PRIMARY KEY (tid, who, day))")
        _TOOL_DAY_READY["ok"] = True
    return c


def _tool_day_spend(tid: str, who: str, day: str) -> int:
    """Add one to today's counter and return the new value, atomically across workers."""
    c = _tool_day_conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "INSERT INTO tool_day (tid, who, day, n) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(tid, who, day) DO UPDATE SET n = n + 1 RETURNING n",
            (tid, who, day)).fetchone()
        c.execute("COMMIT")
        return int((row or (0,))[0] or 0)
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:  # noqa: BLE001 - a failed rollback is not a second failure
            pass
        raise
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass


def _tool_day_n(tid: str, who: str, day: str) -> int:
    """Today's spent count, read from the same counter the gate writes."""
    try:
        c = _tool_day_conn()
        try:
            row = c.execute("SELECT n FROM tool_day WHERE tid = ? AND who = ? AND day = ?",
                            (tid, who, day)).fetchone()
            return int((row or (0,))[0] or 0)
        finally:
            c.close()
    except Exception:  # noqa: BLE001 - the read never fails a reply
        return int(_TOOL_DAY.get("%s|%s|%s" % (tid, who, day)) or 0)


def _tool_run_ok(tid: str, who: str, plan: str, cap: int) -> bool:
    """Charge one call against today's cap. Refuses the call after the cap, and only that one."""
    day = _time.strftime("%Y-%m-%d")
    key = "%s|%s|%s" % (tid, who, day)
    try:
        n = _tool_day_spend(tid, who, day)
    except Exception as exc:  # noqa: BLE001 - a broken counter never takes the tool down
        logging.getLogger("omega.tools").warning("tool cap store failed: %r", str(exc)[:120])
        n = int(_TOOL_DAY.get(key) or 0) + 1
        _TOOL_DAY[key] = n
    return n <= cap
'''

OLD_LEFT = ('return JSONResponse({"output": out, "tool": tid, "plan": plan, "left_today": '
            'max(0, cap - int(_TOOL_DAY.get("%s|%s|%s" % (tid, who, _time.strftime("%Y-%m-%d")), 0)))})')
NEW_LEFT = ('return JSONResponse({"output": out, "tool": tid, "plan": plan, "left_today": '
            'max(0, cap - _tool_day_n(tid, who, _time.strftime("%Y-%m-%d")))})')


def main() -> int:
    src = open(PATH, encoding="utf-8").read()
    if "_tool_day_spend" in src:
        print("cap patch already applied; nothing to do")
        return 0
    if src.count(OLD_RUN_OK) != 1:
        raise SystemExit("cap patch: _tool_run_ok anchor found %d times" % src.count(OLD_RUN_OK))
    if src.count(OLD_DICT) != 1:
        raise SystemExit("cap patch: _TOOL_DAY anchor found %d times" % src.count(OLD_DICT))
    if src.count(OLD_LEFT) != 1:
        raise SystemExit("cap patch: left_today anchor found %d times" % src.count(OLD_LEFT))
    src = src.replace(OLD_DICT, NEW_BLOCK, 1)
    src = src.replace(OLD_LEFT, NEW_LEFT, 1)
    for marker in ("_tool_day_spend", "_tool_day_n", "BEGIN IMMEDIATE", "RETURNING n"):
        if marker not in src:
            raise SystemExit("cap patch: marker missing after the edit: %s" % marker)
    if VERSION:
        src, n = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "%s"' % VERSION, src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit("cap patch: the VERSION line did not match; refusing to ship an unstamped build")
    ast.parse(src)
    open(PATH, "w", encoding="utf-8").write(src)
    print("cap patch applied: shared counter, version %s" % (VERSION or "(unchanged)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
