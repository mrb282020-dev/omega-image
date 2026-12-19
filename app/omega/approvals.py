"""Human approval gates. Only admins can decide; agents can only request and consume."""
import hashlib
import json
import uuid
from typing import Optional

from .config import get_settings
from .db import audit, execute, run

SENSITIVE_ACTIONS = {
    "run_command",
    "publish_project",
    "send_external_message",
    "delete_persistent_data",
    "spend_over_budget",
    "change_security_policy",
}


def fingerprint(action: str, details: dict, user_id: str = "", task_id: str = "") -> str:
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


def request_approval(task_id: str, action: str, details: dict, requested_by: str) -> str:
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


def decide_approval(approval_id: str, admin_id: str, decision: str) -> bool:
    status = "approved" if decision == "approve" else "rejected"
    changed = run(
        "UPDATE approvals SET status=?,decided_by=?,decided_at=CURRENT_TIMESTAMP "
        "WHERE id=? AND status='pending'",
        (status, admin_id, approval_id),
    )
    if changed:
        audit(admin_id, "approval_decided", f"{approval_id}:{status}")
    return bool(changed)


def is_approved(approval_id: str) -> bool:
    rows = execute("SELECT status FROM approvals WHERE id=?", (approval_id,))
    return bool(rows and rows[0]["status"] == "approved")


def find_pending(action: str, details: dict, user_id: str = "",
                 task_id: str = "") -> Optional[str]:
    rows = execute(
        "SELECT id FROM approvals WHERE fingerprint=? AND status='pending' AND "
        + _unexpired_clause() + " ORDER BY created_at LIMIT 1",
        (fingerprint(action, details, user_id, task_id),),
    )
    return rows[0]["id"] if rows else None


def consume_approved(action: str, details: dict, user_id: str = "",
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
