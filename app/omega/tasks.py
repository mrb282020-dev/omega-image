"""Task planning and a simple SQLite-backed queue (one worker, one task at a time)."""
import json
import threading
import time
import uuid
from typing import Optional

from .agent import parse_action, run_agent
from .db import audit, execute, run
from .llm import LLM, get_llm

PLAN_PROMPT = ("Break this task into 3-7 short concrete steps. Output ONE JSON object: "
               '{"final": "<numbered plan as text>"} . Note any step that needs human approval.\n\nTask:\n')


def enqueue(user_id: str, prompt: str) -> str:
    tid = str(uuid.uuid4())
    run("INSERT INTO tasks(id,user_id,prompt,status) VALUES(?,?,?,?)", (tid, user_id, prompt, "queued"))
    audit(user_id, "task_queued", tid)
    return tid


def _set(tid: str, **fields) -> None:
    cols = ",".join(f"{k}=?" for k in fields)
    run(f"UPDATE tasks SET {cols},updated_at=CURRENT_TIMESTAMP WHERE id=?", tuple(fields.values()) + (tid,))


def process_next(llm: Optional[LLM] = None) -> Optional[str]:
    """Claim and run the oldest queued task. Returns its id, or None if the queue is empty."""
    llm = llm or get_llm()
    rows = execute("SELECT * FROM tasks WHERE status='queued' ORDER BY created_at LIMIT 1")
    if not rows:
        return None
    task = rows[0]
    if not run("UPDATE tasks SET status='planning' WHERE id=? AND status='queued'", (task["id"],)):
        return None
    try:
        plan_raw = llm.generate("You are a planning assistant.", PLAN_PROMPT + task["prompt"])
        action = parse_action(plan_raw)
        plan = str(action["final"]) if action and "final" in action else plan_raw.strip()
        _set(task["id"], status="running", plan=plan)
        report = run_agent(task["user_id"], task["prompt"], llm=llm, task_id=task["id"],
                           extra_context="Approved plan to follow:\n" + plan, save=False)
        pending = execute("SELECT count(*) AS n FROM approvals WHERE task_id=? AND status='pending'",
                          (task["id"],))[0]["n"]
        _set(task["id"], status="needs_approval" if pending else "done", report=report)
    except Exception as exc:
        _set(task["id"], status="failed", report=f"{type(exc).__name__}: {exc}"[:1000])
    audit("system", "task_processed", task["id"])
    return task["id"]


def worker_loop(stop: threading.Event, interval: float = 2.0) -> None:  # pragma: no cover
    while not stop.is_set():
        try:
            if process_next() is None:
                stop.wait(interval)
        except Exception:
            stop.wait(interval)
