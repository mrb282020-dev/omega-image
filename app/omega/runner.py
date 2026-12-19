import contextvars
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

from .config import get_settings

ALLOWED_COMMANDS = {"python", "python3", "pytest"}
BLOCKED_FRAGMENTS = (
    "rm -rf", "sudo", "shutdown", "reboot", "mkfs", "dd if=", "chmod 777",
    "docker.sock", "/etc/shadow", "| sh", "| bash",
)


_WS_USER = contextvars.ContextVar("omega_ws_user", default="")


def set_workspace_user(user_id: str):
    """Bind this turn's user to the thread. call_tool sets it before every tool call (3.5.459)."""
    return _WS_USER.set(str(user_id or "")[:200])


def workspace_user() -> str:
    return str(_WS_USER.get() or "")


def _user_root(user_id: str) -> Path:
    """The root this user may touch. Never the shared legacy root (3.5.459).

    A user id is hashed, never interpolated, so a crafted id cannot walk out of the tree.
    """
    settings = get_settings()
    root = Path(settings.workspace_root).resolve()
    uid = str(user_id or "").strip()
    if not uid:
        return root / "_unbound"
    return root / hashlib.sha256(uid.encode("utf-8")).hexdigest()[:16]


def safe_workspace_path(relative_path: str, user_id: str = "") -> Path:
    """Resolve a path inside this user's own directory, and nowhere else.

    Before 3.5.459 every path resolved against one root, so one user read and wrote another
    user's files. The legacy shared root is not reachable from here at all: it carries no owner
    and handing it to everyone is the leak this closes.
    """
    uid = str(user_id or workspace_user() or "")
    root = _user_root(uid)
    root.mkdir(parents=True, exist_ok=True)
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Path escapes the configured workspace")
    return candidate


def write_project_file(relative_path: str, content: str) -> str:
    path = safe_workspace_path(relative_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return str(path)


def _limits():  # pragma: no cover - runs in the child process
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
        resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024 ** 2, 20 * 1024 ** 2))
    except Exception:
        pass


def run_allowlisted(command: list, cwd_relative: str = ".") -> dict:
    """Run an allowlisted command without a shell. NOT a security sandbox:
    python code can still read files the OS user can read. Use Docker for isolation."""
    if not command or command[0] not in ALLOWED_COMMANDS:
        raise ValueError("Command is not allowlisted (python, python3, pytest only)")
    joined = " ".join(command).lower()
    if any(f in joined for f in BLOCKED_FRAGMENTS):
        raise ValueError("Command rejected by safety policy")
    cwd = safe_workspace_path(cwd_relative)
    if not cwd.is_dir():
        raise ValueError("Working directory must exist inside the workspace")
    settings = get_settings()
    cmd = list(command)
    if cmd[0] in ("python", "python3"):
        cmd[0] = sys.executable
    elif cmd[0] == "pytest":
        cmd = [sys.executable, "-m", "pytest"] + cmd[1:]
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8",
           "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(cwd)}
    started = time.monotonic()
    kwargs = {"preexec_fn": _limits} if os.name == "posix" else {}
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                           timeout=max(1, min(settings.max_command_seconds, 60)),
                           check=False, **kwargs)
        return {"returncode": r.returncode,
                "stdout": r.stdout[-settings.max_output_chars:],
                "stderr": r.stderr[-settings.max_output_chars:],
                "duration_seconds": round(time.monotonic() - started, 3)}
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return {"returncode": 124, "stdout": out[-settings.max_output_chars:],
                "stderr": "Command timed out",
                "duration_seconds": round(time.monotonic() - started, 3)}
