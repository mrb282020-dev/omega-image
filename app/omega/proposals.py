"""Self-improvement, proposal-only.

The agent can PROPOSE a change to a file (stored in the database, never written to the
project). A human reviews it and applies it from the command line:
    python -m omega.proposals list
    python -m omega.proposals show <id>
    python -m omega.proposals apply <id> --admin <your telegram id>
There is deliberately no agent tool and no HTTP endpoint that applies a proposal.
"""
import argparse
import difflib
import sys
import uuid
from pathlib import Path

from .config import get_settings
from .db import audit, execute, run

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROTECTED = {".env"}


def _target(rel: str) -> Path:
    p = (PROJECT_ROOT / rel).resolve()
    if PROJECT_ROOT not in p.parents:
        raise ValueError("Target must be inside the project directory")
    if p.name in PROTECTED or ".git" in p.parts or p.suffix in {".db", ".sqlite"}:
        raise ValueError("Target is protected")
    return p


def create_proposal(title: str, rationale: str, target_path: str, new_content: str,
                    proposed_by: str) -> str:
    _target(target_path)  # validate only
    pid = str(uuid.uuid4())
    run("INSERT INTO proposals(id,title,rationale,target_path,new_content,proposed_by) "
        "VALUES(?,?,?,?,?,?)", (pid, title[:200], rationale[:4000], target_path, new_content, proposed_by))
    audit(proposed_by, "proposal_created", pid)
    return pid


def diff_for(pid: str) -> str:
    row = execute("SELECT * FROM proposals WHERE id=?", (pid,))[0]
    path = _target(row["target_path"])
    old = path.read_text(encoding="utf-8").splitlines(True) if path.exists() else []
    new = row["new_content"].splitlines(True)
    return "".join(difflib.unified_diff(old, new, "a/" + row["target_path"], "b/" + row["target_path"]))


def apply_proposal(pid: str, admin_id: str) -> str:
    if not admin_id.isdigit() or int(admin_id) not in get_settings().admin_ids:
        raise PermissionError("admin_id is not in ADMIN_TELEGRAM_IDS")
    rows = execute("SELECT * FROM proposals WHERE id=? AND status='pending'", (pid,))
    if not rows:
        raise ValueError("Proposal not found or already decided")
    path = _target(rows[0]["target_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(rows[0]["new_content"], encoding="utf-8")
    run("UPDATE proposals SET status='applied',decided_by=?,decided_at=CURRENT_TIMESTAMP WHERE id=?",
        (admin_id, pid))
    audit(admin_id, "proposal_applied", pid)
    return str(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="omega.proposals")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    s = sub.add_parser("show"); s.add_argument("id")
    a = sub.add_parser("apply"); a.add_argument("id"); a.add_argument("--admin", required=True)
    r = sub.add_parser("reject"); r.add_argument("id")
    args = ap.parse_args(argv)
    if args.cmd == "list":
        for p in execute("SELECT id,status,title,target_path FROM proposals ORDER BY created_at DESC"):
            print(p["id"], p["status"], p["target_path"], "-", p["title"])
    elif args.cmd == "show":
        print(diff_for(args.id))
    elif args.cmd == "apply":
        print("applied:", apply_proposal(args.id, args.admin))
    elif args.cmd == "reject":
        run("UPDATE proposals SET status='rejected' WHERE id=? AND status='pending'", (args.id,))
    return 0


if __name__ == "__main__":
    sys.exit(main())
