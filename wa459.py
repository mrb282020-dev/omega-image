"""3.5.459: the WhatsApp door closes, the workspace splits per user, and a reply cannot load an
external image.

Measured on the deployed 3.5.458 bytes:
  - the webhook fails closed when WHATSAPP_APP_SECRET is unset (503), but _wa_allowed() is
    `return True`, and settings.whatsapp_allowed_numbers is never read: any sender who reaches
    the number gets a full agent turn under wa:<number>.
  - wa_inbound passes the provider message id to _wa_answer, which uses it for mark-read only,
    so a Meta resend runs the whole turn again.
  - runner.safe_workspace_path resolves every path against one root, so one user reads and
    writes another user's files.
  - the chat JS turns ![alt](url) in a model reply into an img tag and the CSP allows
    img-src https:, so an injected reply makes the browser fetch an external URL.

Run from /app. Idempotent: it refuses a second run.
"""
import hashlib
import re
import sys

API = "omega/api.py"
RUNNER = "omega/runner.py"
TOOLS = "omega/tools.py"

# ---------------------------------------------------------------- api.py
OLD_WA_ALLOWED = '''def _wa_allowed(sender: str) -> bool:
    """3.4.334 (Omar via Main 17:53): this was a hard gate. Every client who wrote to the
    number was dropped with one log line and never got a reply, which made the launch
    cosmetic. Omar approved a reply to anyone who messages the number, so the gate is open.

    What still holds the door, and is what replaces the list: the X-Hub-Signature-256 check
    on the webhook, which rejects anything that is not Meta posting for this app (an unsigned
    POST gets 403, verified live), and Meta only delivers messages addressed to Omar's own
    number. There is no per-sender rate limit in this path today."""
    return True
'''

NEW_WA_ALLOWED = '''_WA_REFUSED = set()
_WA_EMPTY_LOGGED = {"n": 0}
_WA_SEEN = {}
_WA_SEEN_MAX = 4000


def _wa_allowed(sender: str) -> bool:
    """3.5.459: the allowlist is the gate, and an empty allowlist answers nobody.

    Until now this returned True for everyone and settings.whatsapp_allowed_numbers was never
    read, so a stranger who reached the number drove a full agent turn under wa:<number> and
    spent the model budget. The signature check stays as the first door; this is the second.
    """
    try:
        numbers = get_settings().whatsapp_numbers()
    except Exception:  # noqa: BLE001 - an unreadable setting is a closed door, not an open one
        return False
    if not numbers:
        try:
            if not _WA_EMPTY_LOGGED["n"]:
                _WA_EMPTY_LOGGED["n"] = 1
                wa_log.warning(
                    "whatsapp: WHATSAPP_ALLOWED_NUMBERS is empty, every inbound message is "
                    "refused and nobody gets a reply until it lists the numbers to answer")
        except Exception:  # noqa: BLE001
            pass
        return False
    digits = "".join(ch for ch in str(sender or "") if ch.isdigit())
    if not digits:
        return False
    for n in numbers:
        if "".join(ch for ch in str(n) if ch.isdigit()) == digits:
            return True
    return False


def _wa_duplicate(message_id: str) -> bool:
    """True when this provider message id was already handled (3.5.459).

    Meta retries a delivery, so the same id can arrive twice; before this the whole turn ran
    again and the reply was sent twice. The in-process set catches the common case and the
    store marker catches a retry that arrives after a restart.
    """
    key = str(message_id or "").strip()[:120]
    if not key:
        return False
    now = _time.time()
    try:
        if len(_WA_SEEN) > _WA_SEEN_MAX:
            _WA_SEEN.clear()
        for k in [k for k, t in list(_WA_SEEN.items()) if now - float(t or 0) > 86400][:200]:
            _WA_SEEN.pop(k, None)
        if key in _WA_SEEN:
            return True
    except Exception:  # noqa: BLE001 - the store check still runs
        pass
    try:
        if _kv_get("wa:msg:" + key):
            _WA_SEEN[key] = now
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        _kv_set("wa:msg:" + key, str(int(now)))
    except Exception:  # noqa: BLE001
        pass
    _WA_SEEN[key] = now
    return False
'''

OLD_WA_LOOP = '''        if not _wa_allowed(sender):
            # 3.4.334: never fires now; kept so any future policy has one place to live and
            # names the sender it refused instead of dropping them silently.
            wa_log.warning("wa webhook: sender %s refused by policy", sender)
            continue
        threading.Thread(target=_wa_answer, args=(sender, m["text"], m.get("id") or ""),
                         daemon=True).start()
        handled += 1
'''

NEW_WA_LOOP = '''        if not _wa_allowed(sender):
            # 3.5.459: refused and named once per sender, not once per message, so a stranger
            # cannot fill the log by writing twice.
            try:
                if sender not in _WA_REFUSED:
                    _WA_REFUSED.add(sender)
                    wa_log.warning("wa webhook: sender %s refused: not in "
                                   "WHATSAPP_ALLOWED_NUMBERS", sender)
            except Exception:  # noqa: BLE001
                pass
            continue
        _mid = str(m.get("id") or "")
        if _wa_duplicate(_mid):
            wa_log.info("wa webhook: duplicate message id ...%s skipped", _mid[-10:])
            continue
        threading.Thread(target=_wa_answer, args=(sender, m["text"], _mid),
                         daemon=True).start()
        handled += 1
'''

IMG_BLOCK = '''# 3.5.459: a reply never makes the browser fetch an external image. The chat JS turns
# ![alt](url) into an img tag and the page CSP allows img-src https:, so an injected reply could
# put conversation text in a URL and have the browser send it. The markdown is stripped here, on
# the server, before any client renders it; the alt text stays, the fetch does not.
_EXT_IMG = re.compile(r"!\\[([^\\]\\n]{0,160})\\]\\(\\s*(?:https?:)?//[^)\\s]+\\s*\\)", re.I)


def _strip_external_images(text: str) -> str:
    """Drop markdown images that point off this host, keeping their alt text."""
    try:
        return _EXT_IMG.sub(lambda m: (m.group(1) or "").strip(), str(text or ""))
    except Exception:  # noqa: BLE001 - a reply is never lost to this
        return str(text or "")


'''

OLD_IMPL = '''    res = await _webchat_impl_inner(request)
    # 3.5.361 (Main 15:46): no invented date, countdown or price leaves this function.
    try:
        if isinstance(res, dict) and isinstance(res.get("answer"), str):
'''

NEW_IMPL = '''    res = await _webchat_impl_inner(request)
    # 3.5.459: no external image URL leaves this function in a reply.
    try:
        if isinstance(res, dict) and isinstance(res.get("answer"), str):
            res["answer"] = _strip_external_images(res["answer"])
    except Exception:  # noqa: BLE001 - a reply is never lost to this
        pass
    # 3.5.361 (Main 15:46): no invented date, countdown or price leaves this function.
    try:
        if isinstance(res, dict) and isinstance(res.get("answer"), str):
'''

# ---------------------------------------------------------------- runner.py
OLD_SAFE = '''def safe_workspace_path(relative_path: str) -> Path:
    settings = get_settings()
    root = Path(settings.workspace_root).resolve()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Path escapes the configured workspace")
    return candidate
'''

NEW_SAFE = '''_WS_USER = contextvars.ContextVar("omega_ws_user", default="")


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
'''

# ---------------------------------------------------------------- tools.py
OLD_CALL = '''def call_tool(ctx: ToolContext, name: str, args: dict) -> str:
    fn = TOOLS.get(name)
'''
NEW_CALL = '''def call_tool(ctx: ToolContext, name: str, args: dict) -> str:
    try:
        set_workspace_user(getattr(ctx, "user_id", "") or "")
    except Exception:  # noqa: BLE001 - an unbound user is an empty directory, not a crash
        pass
    fn = TOOLS.get(name)
'''

OLD_IMPORT = '''from .runner import run_allowlisted, safe_workspace_path'''
NEW_IMPORT = '''from .runner import run_allowlisted, safe_workspace_path, set_workspace_user'''

OLD_RUNNER_IMPORT = '''import os
import subprocess
import sys
import time
from pathlib import Path
'''
NEW_RUNNER_IMPORT = '''import contextvars
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path
'''


def patch(path, edits, insertions):
    src = open(path, encoding="utf-8").read()
    for name, old, new, want in edits:
        n = src.count(old)
        if n != want:
            print("%s: anchor %s matched %d, expected %d" % (path, name, n, want))
            return None
    for name, old, new, want in edits:
        src = src.replace(old, new, want)
    for name, anchor, block, want in insertions:
        n = src.count(anchor)
        if n != want:
            print("%s: insertion anchor %s matched %d, expected %d" % (path, name, n, want))
            return None
        src = src.replace(anchor, block + anchor, want)
    return src


def main() -> int:
    api = open(API, encoding="utf-8").read()
    if "_wa_duplicate" in api:
        print("already applied: _wa_duplicate is present")
        return 2

    api = patch(API, [
        ("wa_allowed", OLD_WA_ALLOWED, NEW_WA_ALLOWED, 1),
        ("wa_loop", OLD_WA_LOOP, NEW_WA_LOOP, 1),
        ("impl", OLD_IMPL, NEW_IMPL, 1),
    ], [
        ("img_block", 'def _wa_allowed(sender: str) -> bool:\n    """3.5.459: the allowlist',
         IMG_BLOCK, 1),
    ])
    if api is None:
        return 1
    m = re.search(r'^VERSION = "3\.5\.[0-9]+"', api, re.M)
    if not m:
        print("no VERSION line")
        return 1
    api = api[:m.start()] + 'VERSION = "3.5.459"' + api[m.end():]
    import ast
    ast.parse(api)

    runner = patch(RUNNER, [
        ("imports", OLD_RUNNER_IMPORT, NEW_RUNNER_IMPORT, 1),
        ("safe_path", OLD_SAFE, NEW_SAFE, 1),
    ], [])
    if runner is None:
        return 1
    ast.parse(runner)

    tools = patch(TOOLS, [
        ("import", OLD_IMPORT, NEW_IMPORT, 1),
        ("call_tool", OLD_CALL, NEW_CALL, 1),
    ], [])
    if tools is None:
        return 1
    ast.parse(tools)

    for path, text in ((API, api), (RUNNER, runner), (TOOLS, tools)):
        open(path, "w", encoding="utf-8").write(text)
    print("applied: api.py 3 anchors + image block, runner.py per-user root, tools.py contextvar")
    print("api.py md5 %s bytes %d lines %d" % (
        hashlib.md5(api.encode("utf-8")).hexdigest(), len(api.encode("utf-8")),
        api.count("\n") + 1))
    print("runner.py md5 %s" % hashlib.md5(runner.encode("utf-8")).hexdigest())
    print("tools.py md5 %s" % hashlib.md5(tools.encode("utf-8")).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
