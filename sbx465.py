"""3.5.465: the sandbox runs only in the separate service, and a sandbox that cannot be reached
is a refusal rather than a local run. Run from /app.

Measured on 3.5.464: omega/sandbox.py fell back to subprocess.run inside the API container, as
root, whenever the remote service was unconfigured or failed - and the scrubbed environment did
not stop that child reading /proc/<api pid>/environ, which holds every service secret. The path
had never run in production (the sandbox service's log has no POST /run), so removing it costs
nothing real.
"""
import hashlib
import re
import sys

SANDBOX = "omega/sandbox.py"

NEW = '''"""The sandbox: a snippet runs in the separate sandbox service, or it does not run.

3.5.465 (Main 06:13): the local process jail is gone. It ran the snippet inside this container,
as the same OS user as the service, and a scrubbed environment does not stop a child reading
/proc/<parent>/environ - which holds every secret this service has. A sandbox that cannot be
reached is now a refusal with a reason a person can read, never a quiet run in here.
"""
import json
import logging

from .config import get_settings

_log = logging.getLogger("omega.sandbox")

BLOCKED = ("rm -rf /", "mkfs", "shutdown", "reboot", ":(){", "dd if=/dev/zero of=/dev")


def _call_remote(s, language: str, code: str, timeout: int, files: dict | None):
    """(result, error). One HTTP call to the sandbox service; no local execution, ever."""
    if not (s.sandbox_url and s.sandbox_key):
        return None, "the sandbox service is not configured (SANDBOX_URL/SANDBOX_KEY)"
    import urllib.error
    import urllib.request
    payload = json.dumps({"language": language, "code": code,
                          "timeout": timeout, "files": files or {}}).encode()
    req = urllib.request.Request(s.sandbox_url.rstrip("/") + "/run", data=payload,
                                 headers={"Content-Type": "application/json",
                                          "X-Sandbox-Key": s.sandbox_key})
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as r:  # noqa: S310 - our own service
            raw = r.read().decode("utf-8", "replace")
        out = json.loads(raw or "{}")
        if not isinstance(out, dict):
            return None, "the sandbox service returned %s, not a result" % type(out).__name__
        return out, ""
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:200]
        except Exception:  # noqa: BLE001
            detail = ""
        return None, "the sandbox service answered %s %s" % (exc.code, detail)
    except Exception as exc:  # noqa: BLE001 - any failure is a refusal, never a local run
        return None, "the sandbox service is unreachable (%s)" % (str(exc)[:160] or exc.__class__.__name__)


def run_code(language: str, code: str, timeout: int = 20, files: dict | None = None) -> dict:
    s = get_settings()
    language = (language or "python").lower().strip()
    if language not in {"python", "bash"}:
        return {"error": "Supported languages: python, bash", "sandbox": "refused"}
    if any(b in code for b in BLOCKED):
        return {"error": "Blocked by safety policy", "sandbox": "refused"}
    timeout = max(1, min(int(timeout), s.max_sandbox_seconds))
    started = __import__("time").monotonic()
    out, why = _call_remote(s, language, code, timeout, files)
    took = round(__import__("time").monotonic() - started, 2)
    if out is None:
        _log.warning("sandbox refused: %s language=%s timeout=%d", why, language, timeout)
        return {"error": "The sandbox is unavailable right now, so the snippet was not run. "
                         "Reason: " + why,
                "sandbox": "refused", "duration_seconds": took}
    out = dict(out)
    out["sandbox"] = "remote"
    _log.info("sandbox call path=remote language=%s timeout=%d rc=%s duration=%ss",
              language, timeout, out.get("returncode"), took)
    return out
'''


def main() -> int:
    src = open(SANDBOX, encoding="utf-8").read()
    if 'path=remote' in src:
        print("omega/sandbox.py: already applied")
        return 1
    if "def run_code" not in src:
        print("omega/sandbox.py: no run_code, refusing")
        return 1
    md5 = hashlib.md5(NEW.encode("utf-8")).hexdigest()
    open(SANDBOX, "w", encoding="utf-8").write(NEW)
    api = "omega/api.py"
    a = open(api, encoding="utf-8").read()
    m = re.search(r'^VERSION = "3[.]5[.][0-9]+"', a, re.M)
    if not m:
        print("no VERSION line")
        return 1
    a = a[:m.start()] + 'VERSION = "3.5.465"' + a[m.end():]
    open(api, "w", encoding="utf-8").write(a)
    print("applied: sandbox is remote-only, refusal on any failure, VERSION 3.5.465")
    print("omega/sandbox.py md5 %s bytes %d" % (md5, len(NEW.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
