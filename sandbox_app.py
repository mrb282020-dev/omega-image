"""OMEGA sandbox runner: a separate, secret-free container that runs short snippets.

Deployed as its own service so experiments never share a process, disk or environment with
the assistant. Limits: CPU/memory/file-size rlimits, a wall-clock timeout, output caps.
Network is allowed. It holds no user data and no assistant secrets.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

KEY = os.environ.get("SANDBOX_KEY", "")
MAX_TIMEOUT = int(os.environ.get("MAX_TIMEOUT", "30"))
MAX_OUTPUT = int(os.environ.get("MAX_OUTPUT", "12000"))
MEM_MB = int(os.environ.get("MEM_MB", "512"))
BLOCKED = ("rm -rf /", "mkfs", "shutdown", "reboot", ":(){", "dd if=/dev/zero of=/dev")

app = FastAPI(title="OMEGA sandbox")


class RunRequest(BaseModel):
    language: str = "python"
    code: str
    timeout: int = 20
    files: dict = {}


def _limits(cpu: int, mem_mb: int):  # pragma: no cover - child process
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 2))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    except Exception:
        pass


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "omega-sandbox", "key_set": bool(KEY)}


@app.post("/run")
def run(req: RunRequest, x_sandbox_key: str = Header(default="")):
    if not KEY or x_sandbox_key != KEY:
        raise HTTPException(403, "bad key")
    lang = (req.language or "python").lower().strip()
    if lang not in {"python", "bash"}:
        return {"error": "supported languages: python, bash"}
    if any(b in req.code for b in BLOCKED):
        return {"error": "blocked by safety policy"}
    timeout = max(1, min(int(req.timeout or 20), MAX_TIMEOUT))
    workdir = tempfile.mkdtemp(prefix="sbx-")
    try:
        for name, content in (req.files or {}).items():
            target = os.path.realpath(os.path.join(workdir, name))
            if not target.startswith(os.path.realpath(workdir) + os.sep):
                return {"error": "file paths must stay inside the sandbox"}
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(str(content))
        if lang == "python":
            with open(os.path.join(workdir, "main.py"), "w", encoding="utf-8") as fh:
                fh.write(req.code)
            cmd = [sys.executable, "-I", "-B", "main.py"]
        else:
            with open(os.path.join(workdir, "main.sh"), "w", encoding="utf-8") as fh:
                fh.write(req.code)
            cmd = ["/bin/sh", "main.sh"]
        env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
               "HOME": workdir, "TMPDIR": workdir, "LANG": "C.UTF-8",
               "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1"}
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, text=True,
                                  timeout=timeout, check=False,
                                  preexec_fn=lambda: _limits(timeout, MEM_MB))
            out, err, rc = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
            err, rc = "Timed out after %ds" % timeout, 124
        produced = sorted(f for f in os.listdir(workdir) if f not in {"main.py", "main.sh"})[:40]
        return {"returncode": rc, "stdout": (out or "")[-MAX_OUTPUT:], "stderr": (err or "")[-MAX_OUTPUT:],
                "files": produced, "duration_seconds": round(time.monotonic() - started, 2),
                "isolation": "separate container, no assistant secrets, network allowed"}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
