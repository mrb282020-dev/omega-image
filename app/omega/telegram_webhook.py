"""Telegram webhook mode, for hosts that sleep when idle (e.g. Render free).

Telegram POSTs updates to /telegram/<path>. The path and the secret header are both
derived from the bot token, so nobody else can feed updates to the bot.
"""
import asyncio
import hashlib
import logging
import os

from fastapi import APIRouter, HTTPException, Request

from .config import get_settings

router = APIRouter()
log = logging.getLogger("omega.webhook")
_state = {"app": None}
_background: set = set()


def _derive(token: str, label: str) -> str:
    return hashlib.sha256(f"{label}:{token}".encode()).hexdigest()[:48]


def webhook_path(token: str) -> str:
    return "/telegram/" + _derive(token, "path")


def secret_header(token: str) -> str:
    return _derive(token, "secret")


def public_url() -> str:
    return (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")


async def start_webhook() -> bool:
    """Start the bot in webhook mode if token, admin ids and a public URL are set."""
    s = get_settings()
    if not (s.telegram_bot_token and s.admin_ids and public_url()):
        log.info("telegram webhook not started (missing token, admin ids or public url)")
        return False
    from .telegram_bot import build_application

    app = build_application()
    await app.initialize()
    await app.start()
    await app.bot.set_webhook(
        url=public_url() + webhook_path(s.telegram_bot_token),
        secret_token=secret_header(s.telegram_bot_token),
        drop_pending_updates=False,
    )
    _state["app"] = app
    return True


async def stop_webhook() -> None:
    app = _state.get("app")
    if app:
        await app.stop()
        await app.shutdown()
        _state["app"] = None


@router.post("/telegram/{path}")
async def telegram_update(path: str, request: Request):
    s = get_settings()
    token = s.telegram_bot_token
    app = _state.get("app")
    if not token or app is None:
        raise HTTPException(404)
    got = request.headers.get("x-telegram-bot-api-secret-token", "")
    import secrets as _sec

    if not (_sec.compare_digest(path, _derive(token, "path"))
            and _sec.compare_digest(got, secret_header(token))):
        raise HTTPException(403)
    from telegram import Update

    update = Update.de_json(await request.json(), app.bot)
    # Telegram retries an update that is not acknowledged quickly, and a chat turn can take a
    # minute: acknowledge now, process in the background.
    _background.add(asyncio.create_task(app.process_update(update)))
    return {"ok": True}
