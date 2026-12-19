"""Keep a free Render web service awake by requesting its own public URL.

Free Render services sleep after ~15 minutes without inbound traffic. A request to the
service's public URL counts as traffic. This only works while the process is running;
Telegram messages (webhook) wake it again if it ever sleeps.
"""
import logging
import os
import threading
import urllib.request

log = logging.getLogger("omega.keepalive")


def target_url() -> str:
    base = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
    return base + "/health" if base else ""


def ping_once(url: str, timeout: float = 15.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - own https URL
            return 200 <= r.status < 300
    except Exception as exc:  # network blips are expected
        log.warning("keepalive ping failed: %s", exc)
        return False


def loop(stop: threading.Event, interval: int = 600) -> None:
    url = target_url()
    if not url.startswith("https://"):
        return
    while not stop.wait(interval):
        ping_once(url)


def start(stop: threading.Event) -> None:
    if os.environ.get("KEEPALIVE", "true").lower() in {"0", "false", "no"}:
        return
    threading.Thread(target=loop, args=(stop,), daemon=True).start()
