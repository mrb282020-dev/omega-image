"""Tools the agent may call. Every result is plain data; web/file content is untrusted."""
import hashlib
import json
from pathlib import Path

from . import memory, web
from .approvals import consume_approved, find_pending, request_approval
from .config import get_settings
from .proposals import create_proposal
from .runner import run_allowlisted, safe_workspace_path, set_workspace_user

TOOL_DOCS = """
web_search {"query": str}                      search the web (top results)
web_fetch {"url": str}                         read a public web page as text
list_files {"path": str = "."}                 list files in the workspace
read_file {"path": str}                        read a workspace file
write_file {"path": str, "content": str}       write a workspace file
run_command {"command": [str, ...], "cwd": str = "."}   python/pytest only; needs human approval
run_code {"language": "python"|"bash", "code": str, "timeout": int = 20, "files": {name: content}}
                                               run a snippet in a sandbox (rlimits, no secrets, network on);
                                               needs human approval the first time for each exact snippet
remember {"note": str}                         save a long-term note
recall {"query": str}                          search saved notes
propose_improvement {"title": str, "rationale": str, "target_path": str, "new_content": str}
                                               propose a change to OMEGA's own code; a human must apply it
""".strip()


class ToolContext:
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
            h.update(b"\0")
            h.update(hashlib.sha256(data).digest())
            seen += 1
            if budget <= 0:
                break
        return h.hexdigest()
    except Exception:  # noqa: BLE001 - an unhashable workspace is an empty hash, not an open gate
        return "unhashable"


def _cap(text: str) -> str:
    return text[: get_settings().max_output_chars]


def t_web_search(ctx, a):
    query = str(a["query"])
    results = []
    for _attempt in range(2):  # DuckDuckGo rate-limits cloud hosts; one retry is cheap
        try:
            results = web.search(query)
        except Exception:
            results = []
        if results:
            return {"results": results}
    # Fall back to Gemini's Google Search grounding (current facts, with sources).
    from .llm import get_llm
    llm = get_llm()
    try:
        if hasattr(llm, "search"):
            answer = llm.search(query)
            if answer:
                return {"search_answer": answer}
    except Exception as exc:  # noqa: BLE001 - reported to the model
        return {"error": "search unavailable: " + str(exc)[:200],
                "hint": "Tell the user you could not verify live data instead of guessing."}
    return {"results": [], "hint": "No live results. Say so instead of guessing."}


def t_web_fetch(ctx, a):
    return {"untrusted_page_text": web.fetch(str(a["url"]))}


def t_list_files(ctx, a):
    root = safe_workspace_path(str(a.get("path", ".")))
    if not root.is_dir():
        raise ValueError("Not a directory")
    base = safe_workspace_path(".")
    return {"files": sorted(str(p.relative_to(base)) for p in root.rglob("*") if p.is_file())[:200]}


def t_read_file(ctx, a):
    p = safe_workspace_path(str(a["path"]))
    return {"content": _cap(p.read_text(encoding="utf-8", errors="replace"))}


def t_write_file(ctx, a):
    p = safe_workspace_path(str(a["path"]))
    content = str(a["content"])
    if len(content) > 200_000:
        raise ValueError("File too large")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {"written": str(a["path"]), "bytes": len(content.encode("utf-8"))}


def t_run_command(ctx, a):
    settings = get_settings()
    if not settings.allow_code_execution:
        return {"error": "Code execution is disabled (ALLOW_CODE_EXECUTION=false)."}
    cmd = [str(x) for x in a["command"]]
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


def t_run_code(ctx, a):
    from .sandbox import run_code

    settings = get_settings()
    if not settings.allow_sandbox:
        return {"error": "The sandbox is disabled (ALLOW_SANDBOX=false)."}
    # 3.5.460: the fingerprint covers the whole snippet, every file it writes and its timeout.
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


def t_remember(ctx, a):
    return {"note_id": memory.add_note(ctx.user_id, str(a["note"]))}


def t_recall(ctx, a):
    return {"notes": memory.search_notes(ctx.user_id, str(a["query"]))}


def t_propose(ctx, a):
    pid = create_proposal(str(a["title"]), str(a["rationale"]), str(a["target_path"]),
                          str(a["new_content"]), ctx.user_id)
    return {"proposal_id": pid, "status": "pending",
            "message": "Stored. Not applied. A human must review and apply it."}


TOOLS = {
    "web_search": t_web_search, "web_fetch": t_web_fetch, "list_files": t_list_files,
    "read_file": t_read_file, "write_file": t_write_file, "run_command": t_run_command,
    "run_code": t_run_code,
    "remember": t_remember, "recall": t_recall, "propose_improvement": t_propose,
}


def call_tool(ctx: ToolContext, name: str, args: dict) -> str:
    try:
        set_workspace_user(getattr(ctx, "user_id", "") or "")
    except Exception:  # noqa: BLE001 - an unbound user is an empty directory, not a crash
        pass
    fn = TOOLS.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool {name}"})
    if not isinstance(args, dict):
        return json.dumps({"error": "args must be an object"})
    try:
        return _cap(json.dumps(fn(ctx, args), ensure_ascii=False, default=str))
    except KeyError as exc:
        return json.dumps({"error": f"Missing argument {exc}"})
    except Exception as exc:  # tool errors go back to the model, not to a crash
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"[:500]})
