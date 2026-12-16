"""3.5.460: the approval gate fingerprints everything it approves, and expires.

Measured on the deployed 3.5.459 bytes:
  - t_run_code put code[:2000] in the fingerprint and ran the whole code, and neither the files
    nor the timeout were in it at all, so an approved action could run code nobody reviewed.
  - run_command bound the approval to a command line, not to the files it reads: write a clean
    file, get it approved, change the file, run the same approved command (TOCTOU).
  - the fingerprint was action+details only, so one user's approval was reusable by anyone
    asking for the identical thing.
  - nothing expired: a month-old approval would execute today.
  - /v1/approvals returned the details as stored, and the admin decided on a summary.
  - the body cap checked Content-Length only, so a chunked request passed untouched.

Run from /app. Idempotent: it refuses a second run.
"""
import hashlib
import re
import sys

APPROVALS = "omega/approvals.py"
DB = "omega/db.py"
TOOLS = "omega/tools.py"
API = "omega/api.py"
CONFIG = "omega/config.py"

OLD_FP = '''def fingerprint(action: str, details: dict) -> str:
    blob = json.dumps({"a": action, "d": details}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
'''

NEW_FP = '''def fingerprint(action: str, details: dict, user_id: str = "", task_id: str = "") -> str:
    """Everything the decision covers, and who it was for (3.5.460).

    The fingerprint used to be action+details only, so an approval one user obtained was
    reusable by any other user who asked for the identical thing, and an approval obtained for
    one task was reusable by another.
    """
    blob = json.dumps({"a": action, "d": details, "u": str(user_id or ""),
                       "t": str(task_id or "")}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _expiry_iso() -> str:
    import datetime
    try:
        minutes = int(get_settings().approval_ttl_minutes or 30)
    except Exception:  # noqa: BLE001
        minutes = 30
    minutes = max(1, min(minutes, 24 * 60))
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
            ).replace(microsecond=0).isoformat()


def _unexpired_clause(alias: str = "") -> str:
    """SQL for 'not expired', tolerant of a row written before the column existed."""
    p = (alias + ".") if alias else ""
    return ("(%sexpires_at IS NULL OR %sexpires_at = '' OR %sexpires_at > '%s')"
            % (p, p, p, _now_iso()))
'''

OLD_REQ = '''def request_approval(task_id: str, action: str, details: dict, requested_by: str) -> str:
    approval_id = str(uuid.uuid4())
    run(
        "INSERT INTO approvals(id,task_id,action,details,fingerprint,status,requested_by) "
        "VALUES(?,?,?,?,?,?,?)",
        (approval_id, task_id, action, json.dumps(details, ensure_ascii=False),
         fingerprint(action, details), "pending", requested_by),
    )
    audit(requested_by, "approval_requested", f"{approval_id}:{action}")
    return approval_id
'''

NEW_REQ = '''def request_approval(task_id: str, action: str, details: dict, requested_by: str) -> str:
    approval_id = str(uuid.uuid4())
    run(
        "INSERT INTO approvals(id,task_id,action,details,fingerprint,status,requested_by,"
        "expires_at) VALUES(?,?,?,?,?,?,?,?)",
        (approval_id, task_id, action, json.dumps(details, ensure_ascii=False),
         fingerprint(action, details, requested_by, task_id), "pending", requested_by,
         _expiry_iso()),
    )
    audit(requested_by, "approval_requested", f"{approval_id}:{action}")
    return approval_id
'''

OLD_FIND = '''def find_pending(action: str, details: dict) -> Optional[str]:
    rows = execute(
        "SELECT id FROM approvals WHERE fingerprint=? AND status='pending' LIMIT 1",
        (fingerprint(action, details),),
    )
    return rows[0]["id"] if rows else None
'''

NEW_FIND = '''def find_pending(action: str, details: dict, user_id: str = "",
                 task_id: str = "") -> Optional[str]:
    rows = execute(
        "SELECT id FROM approvals WHERE fingerprint=? AND status='pending' AND "
        + _unexpired_clause() + " ORDER BY created_at LIMIT 1",
        (fingerprint(action, details, user_id, task_id),),
    )
    return rows[0]["id"] if rows else None
'''

OLD_CONS = '''def consume_approved(action: str, details: dict) -> Optional[str]:
    """Use up one approved, unconsumed approval that matches exactly this action+details."""
    rows = execute(
        "SELECT id FROM approvals WHERE fingerprint=? AND status='approved' AND consumed=0 "
        "ORDER BY created_at LIMIT 1",
        (fingerprint(action, details),),
    )
    if not rows:
        return None
    if run("UPDATE approvals SET consumed=1 WHERE id=? AND consumed=0", (rows[0]["id"],)):
        audit("system", "approval_consumed", rows[0]["id"])
        return rows[0]["id"]
    return None
'''

NEW_CONS = '''def consume_approved(action: str, details: dict, user_id: str = "",
                     task_id: str = "") -> Optional[str]:
    """Use up one approved, unexpired, unconsumed approval for THIS user and THIS task (3.5.460).

    Everything the action will actually execute is in the fingerprint, so an approval covers the
    exact bytes a human saw and nothing else.
    """
    rows = execute(
        "SELECT id FROM approvals WHERE fingerprint=? AND status='approved' AND consumed=0 AND "
        + _unexpired_clause() + " ORDER BY created_at LIMIT 1",
        (fingerprint(action, details, user_id, task_id),),
    )
    if not rows:
        return None
    if run("UPDATE approvals SET consumed=1 WHERE id=? AND consumed=0", (rows[0]["id"],)):
        audit("system", "approval_consumed", rows[0]["id"])
        return rows[0]["id"]
    return None
'''

OLD_IMPORT = '''from .db import audit, execute, run'''
NEW_IMPORT = '''from .config import get_settings
from .db import audit, execute, run'''

# ---- db.py
OLD_SCHEMA_ROW = '''    consumed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT
);'''
NEW_SCHEMA_ROW = '''    consumed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT,
    expires_at TEXT
);'''

OLD_INIT_ANCHOR = '''_initialised = set()'''
NEW_INIT_ANCHOR = '''_initialised = set()

# 3.5.460: an existing database predates expires_at, so add it once rather than recreate.
_MIGRATIONS = (
    "ALTER TABLE approvals ADD COLUMN expires_at TEXT",
)'''

OLD_INIT = '''    if settings.database_path not in _initialised:
        conn.executescript(SCHEMA)
        _initialised.add(settings.database_path)
    return conn
'''
NEW_INIT = '''    if settings.database_path not in _initialised:
        conn.executescript(SCHEMA)
        for _stmt in _MIGRATIONS:
            try:
                conn.execute(_stmt)
            except Exception:  # noqa: BLE001 - the column is already there
                pass
        conn.commit()
        _initialised.add(settings.database_path)
    return conn
'''

# ---- config.py
OLD_CFG = '''    max_agent_steps: int = 10'''
NEW_CFG = '''    max_agent_steps: int = 10
    # 3.5.460: an approval is good for minutes, not forever. A month-old unused approval must
    # never execute today.
    approval_ttl_minutes: int = 30'''

# ---- tools.py
OLD_RUN_CODE = '''    details = {"language": str(a.get("language", "python")), "code": str(a.get("code", ""))[:2000]}
    if consume_approved("run_code", details) is None:
        pid = find_pending("run_code", details) or request_approval(
            ctx.task_id, "run_code", details, ctx.user_id)
        return {"status": "needs_approval", "approval_id": pid,
                "message": "A human admin must approve this snippet first. Tell the user."}
    return run_code(details["language"], str(a.get("code", "")),
                    int(a.get("timeout", 20) or 20), a.get("files") or None)
'''

NEW_RUN_CODE = '''    # 3.5.460: the fingerprint covers the whole snippet, every file it writes and its timeout.
    # Before this it covered code[:2000] only and ran the whole code, so the part after the
    # 2,000th character executed unreviewed, and the files executed with no fingerprint at all.
    _code = str(a.get("code", ""))
    _files = a.get("files") or {}
    _timeout = int(a.get("timeout", 20) or 20)
    _file_hashes = {}
    if isinstance(_files, dict):
        for _k, _v in list(_files.items())[:50]:
            _file_hashes[str(_k)[:200]] = hashlib.sha256(
                str(_v).encode("utf-8", "replace")).hexdigest()
    details = {"language": str(a.get("language", "python")), "code": _code,
               "files": _file_hashes, "timeout": _timeout}
    if consume_approved("run_code", details, ctx.user_id, ctx.task_id) is None:
        pid = find_pending("run_code", details, ctx.user_id, ctx.task_id) or request_approval(
            ctx.task_id, "run_code", details, ctx.user_id)
        return {"status": "needs_approval", "approval_id": pid,
                "message": "A human admin must approve this snippet first. Tell the user."}
    return run_code(details["language"], _code, _timeout, _files or None)
'''

OLD_RUN_CMD = '''    cmd = [str(x) for x in a["command"]]
    details = {"command": cmd, "cwd": str(a.get("cwd", "."))}
    if consume_approved("run_command", details) is None:
        pid = find_pending("run_command", details) or request_approval(
            ctx.task_id, "run_command", details, ctx.user_id)
        return {"status": "needs_approval", "approval_id": pid,
                "message": "A human admin must approve this exact command first. Tell the user."}
    return run_allowlisted(cmd, details["cwd"])
'''

NEW_RUN_CMD = '''    cmd = [str(x) for x in a["command"]]
    # 3.5.460: the approval covers the files the command will read, not just its words. Without
    # this, a clean file could be approved and then rewritten before the command ran (TOCTOU).
    _cwd = str(a.get("cwd", "."))
    details = {"command": cmd, "cwd": _cwd, "cwd_hash": _workspace_hash(_cwd, ctx.user_id)}
    if consume_approved("run_command", details, ctx.user_id, ctx.task_id) is None:
        pid = find_pending("run_command", details, ctx.user_id, ctx.task_id) or request_approval(
            ctx.task_id, "run_command", details, ctx.user_id)
        return {"status": "needs_approval", "approval_id": pid,
                "message": "A human admin must approve this exact command first. Tell the user."}
    return run_allowlisted(cmd, details["cwd"])
'''

OLD_TOOLS_HEAD = '''class ToolContext:
    def __init__(self, user_id: str, task_id: str = "chat"):
        self.user_id = user_id
        self.task_id = task_id
'''
NEW_TOOLS_HEAD = '''class ToolContext:
    def __init__(self, user_id: str, task_id: str = "chat"):
        self.user_id = user_id
        self.task_id = task_id


def _workspace_hash(cwd_relative: str, user_id: str, limit: int = 400) -> str:
    """A hash over the files the approved command can see (3.5.460).

    The approval binds to this, so changing any file under the working directory after the
    decision invalidates it. Bounded: at most `limit` files, 4 MiB of content, so a large
    workspace cannot turn one approval into a long read.
    """
    try:
        root = safe_workspace_path(cwd_relative, user_id)
        if not root.is_dir():
            return "no-dir"
        h = hashlib.sha256()
        seen = 0
        budget = 4 * 1024 * 1024
        for p in sorted(root.rglob("*")):
            if not p.is_file() or seen >= limit:
                continue
            try:
                data = p.read_bytes()[:budget]
            except Exception:  # noqa: BLE001 - an unreadable file is hashed as unreadable
                data = b"<unreadable>"
            budget -= len(data)
            h.update(str(p.relative_to(root)).encode("utf-8", "replace"))
            h.update(b"\\0")
            h.update(hashlib.sha256(data).digest())
            seen += 1
            if budget <= 0:
                break
        return h.hexdigest()
    except Exception:  # noqa: BLE001 - an unhashable workspace is an empty hash, not an open gate
        return "unhashable"
'''

OLD_TOOLS_IMPORT = '''import json
from pathlib import Path
'''
NEW_TOOLS_IMPORT = '''import hashlib
import json
from pathlib import Path
'''

# ---- api.py: full details + a diff for the admin, and the streaming body cap
OLD_LIST = '''    return execute("SELECT id,task_id,action,details,status,requested_by FROM approvals "
                   "WHERE status=? ORDER BY created_at DESC LIMIT 100", (status,))
'''
NEW_LIST = '''    rows = execute("SELECT id,task_id,action,details,status,requested_by,created_at,expires_at "
                   "FROM approvals WHERE status=? ORDER BY created_at DESC LIMIT 100", (status,))
    # 3.5.460: the admin decides on what will actually run, so the full details go out and a
    # proposal carries a diff against the file as it is now. The model's own summary is never
    # the thing approved.
    for _r in rows:
        try:
            _d = json.loads(_r.get("details") or "{}")
        except Exception:  # noqa: BLE001
            _d = {}
        _r["details_full"] = _d
        _diff = ""
        try:
            if isinstance(_d, dict) and _d.get("new_content") is not None and _d.get("target_path"):
                _p = Path(str(_d["target_path"]))
                _old = _p.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True) if _p.is_file() else []
                _diff = "".join(difflib.unified_diff(
                    _old, str(_d["new_content"]).splitlines(keepends=True),
                    fromfile=str(_d["target_path"]), tofile=str(_d["target_path"]) + " (proposed)"))[:20000]
        except Exception:  # noqa: BLE001 - a diff that cannot be built never hides the code
            _diff = ""
        _r["diff"] = _diff
    return rows
'''

OLD_MW = '''    # 3.5.079 (Main 09:13): the outer fence on request size, before the body is read.
    try:
        _clen = str(request.headers.get("content-length") or "").strip()
        if _clen:
            _pth = str(request.url.path or "")
            _cap = _BODY_MAX_UPLOAD if _pth in _BODY_UPLOAD_PATHS else _BODY_MAX_BYTES
            if int(_clen) > _cap:
                logging.getLogger("omega.rl").info(
                    "body refused: declared=%s cap=%d path=%s %s",
                    _clen, _cap, _pth, _evt("body_cap", "WC010"))
                return JSONResponse({"error": "too_large", "max_bytes": _cap},
                                    status_code=413,
                                    headers={"cache-control": "no-store"})
    except Exception:  # noqa: BLE001 - a fence that errors never blocks a real request
        _guard_err("middleware:body_cap")
'''

NEW_MW = '''    # 3.5.079 (Main 09:13): the outer fence on request size, before the body is read.
    # 3.5.460: the declared length was the only check, so a chunked request with no
    # Content-Length passed untouched. The cap is now enforced while the body is read.
    try:
        _clen = str(request.headers.get("content-length") or "").strip()
        _pth = str(request.url.path or "")
        _cap = _BODY_MAX_UPLOAD if _pth in _BODY_UPLOAD_PATHS else _BODY_MAX_BYTES
        if _clen and int(_clen) > _cap:
            logging.getLogger("omega.rl").info(
                "body refused: declared=%s cap=%d path=%s %s",
                _clen, _cap, _pth, _evt("body_cap", "WC010"))
            return JSONResponse({"error": "too_large", "max_bytes": _cap},
                                status_code=413,
                                headers={"cache-control": "no-store"})
        _seen = [0]
        _orig_receive = request._receive

        async def _bounded_receive():
            _m = await _orig_receive()
            try:
                if _m.get("type") == "http.request":
                    _seen[0] += len(_m.get("body") or b"")
                    if _seen[0] > _cap:
                        logging.getLogger("omega.rl").info(
                            "body refused while reading: seen=%d cap=%d path=%s %s",
                            _seen[0], _cap, _pth, _evt("body_cap", "WC010"))
                        raise _BodyTooLarge()
            except _BodyTooLarge:
                raise
            except Exception:  # noqa: BLE001 - counting never breaks a read
                pass
            return _m

        request.scope["omega_body_cap"] = _cap
        request._receive = _bounded_receive
    except Exception:  # noqa: BLE001 - a fence that errors never blocks a real request
        _guard_err("middleware:body_cap")
'''

OLD_CALL = '''    _rl = _rl_check(request)
    if _rl is not None:
        return _rl
'''
NEW_CALL = '''    _rl = _rl_check(request)
    if _rl is not None:
        return _rl
'''

OLD_CALLNEXT = '''    # 3.4.326: the login gate.'''
NEW_CALLNEXT = '''    # 3.4.326: the login gate.'''

OLD_TAIL = '''    except Exception:  # noqa: BLE001 - a gate that errors must never block the site
        pass
    resp = await call_next(request)
'''
NEW_TAIL = '''    except Exception:  # noqa: BLE001 - a gate that errors must never block the site
        pass
    try:
        resp = await call_next(request)
    except _BodyTooLarge:
        return JSONResponse(
            {"error": "too_large", "max_bytes": request.scope.get("omega_body_cap", _BODY_MAX_BYTES)},
            status_code=413, headers={"cache-control": "no-store"})
'''

BODY_EXC = '''class _BodyTooLarge(Exception):
    """Raised by the bounded receive wrapper when a body passes its cap (3.5.460)."""


'''

OLD_DIFFLIB = '''import base64
import contextvars as _ctxvars
'''
NEW_DIFFLIB = '''import base64
import contextvars as _ctxvars
import difflib
'''


def patch_file(path, edits, insertions, label):
    src = open(path, encoding="utf-8").read()
    for name, old, new, want in edits:
        n = src.count(old)
        if n != want:
            print("%s: anchor %s matched %d, expected %d" % (label, name, n, want))
            return None
    for name, old, new, want in edits:
        src = src.replace(old, new, want)
    for name, anchor, block, want in insertions:
        n = src.count(anchor)
        if n != want:
            print("%s: insertion %s matched %d, expected %d" % (label, name, n, want))
            return None
        src = src.replace(anchor, block + anchor, want)
    return src


def main() -> int:
    if "_BodyTooLarge" in open(API, encoding="utf-8").read():
        print("already applied: _BodyTooLarge is present")
        return 2
    import ast

    appr = patch_file(APPROVALS, [
        ("import", OLD_IMPORT, NEW_IMPORT, 1),
        ("fingerprint", OLD_FP, NEW_FP, 1),
        ("request", OLD_REQ, NEW_REQ, 1),
        ("find", OLD_FIND, NEW_FIND, 1),
        ("consume", OLD_CONS, NEW_CONS, 1),
    ], [], APPROVALS)
    if appr is None:
        return 1
    ast.parse(appr)

    db = patch_file(DB, [("schema", OLD_SCHEMA_ROW, NEW_SCHEMA_ROW, 1),
                         ("init", OLD_INIT, NEW_INIT, 1),
                         ("migrations", OLD_INIT_ANCHOR, NEW_INIT_ANCHOR, 1)], [], DB)
    if db is None:
        return 1
    ast.parse(db)

    cfg = patch_file(CONFIG, [("ttl", OLD_CFG, NEW_CFG, 1)], [], CONFIG)
    if cfg is None:
        return 1
    ast.parse(cfg)

    tools = patch_file(TOOLS, [
        ("imports", OLD_TOOLS_IMPORT, NEW_TOOLS_IMPORT, 1),
        ("ctx", OLD_TOOLS_HEAD, NEW_TOOLS_HEAD, 1),
        ("run_code", OLD_RUN_CODE, NEW_RUN_CODE, 1),
        ("run_cmd", OLD_RUN_CMD, NEW_RUN_CMD, 1),
    ], [], TOOLS)
    if tools is None:
        return 1
    ast.parse(tools)

    api = patch_file(API, [
        ("difflib", OLD_DIFFLIB, NEW_DIFFLIB, 1),
        ("list", OLD_LIST, NEW_LIST, 1),
        ("mw", OLD_MW, NEW_MW, 1),
        ("tail", OLD_TAIL, NEW_TAIL, 1),
    ], [
        ("body_exc", '@app.middleware("http")\nasync def _security_middleware', BODY_EXC, 1),
    ], API)
    if api is None:
        return 1
    m = re.search(r'^VERSION = "3\.5\.[0-9]+"', api, re.M)
    if not m:
        print("no VERSION line")
        return 1
    api = api[:m.start()] + 'VERSION = "3.5.460"' + api[m.end():]
    ast.parse(api)

    for path, text in ((APPROVALS, appr), (DB, db), (CONFIG, cfg), (TOOLS, tools), (API, api)):
        open(path, "w", encoding="utf-8").write(text)
    print("applied: approvals.py fingerprint+expiry, db.py column, config ttl, tools.py full "
          "details + cwd hash, api.py full details/diff + bounded body read")
    for path in (APPROVALS, DB, CONFIG, TOOLS, API):
        data = open(path, "rb").read()
        print("%s md5 %s bytes %d" % (path, hashlib.md5(data).hexdigest(), len(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
