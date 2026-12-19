import asyncio
import logging

from .agent import run_agent
from .textfmt import to_plain, to_telegram_html
from .approvals import decide_approval
from .config import get_settings
from .db import audit, execute, init_db

logging.basicConfig(level=logging.INFO)


def _split(text: str, n: int = 3800) -> list:
    """Split on line breaks near the limit so chunks do not cut words."""
    if len(text) <= n:
        return [text]
    parts, buf = [], ""
    for line in text.splitlines(True):
        while len(line) > n:  # a single huge line: hard split
            parts.append(line[:n])
            line = line[n:]
        if len(buf) + len(line) > n:
            parts.append(buf)
            buf = ""
        buf += line
    if buf:
        parts.append(buf)
    return parts or [""]


async def _keep_typing(chat) -> None:
    """Telegram's typing action lasts about five seconds; refresh it while we work."""
    try:
        while True:
            await chat.send_action("typing")
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001 - cosmetic only
        return


def build_application():  # pragma: no cover - needs a real bot token
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

    settings = get_settings()
    if not settings.telegram_bot_token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env")
    if not settings.admin_ids:
        raise SystemExit("Set ADMIN_TELEGRAM_IDS in .env (your own numeric Telegram id)")

    def allowed(update: Update) -> bool:
        u = update.effective_user
        return bool(u and u.id in settings.admin_ids)

    async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if allowed(update):
            await update.message.reply_text("أهلًا! أنا OMEGA. اكتب لي أي طلب. /pending لعرض الموافقات.")

    async def chat(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not allowed(update) or not update.message or not update.message.text:
            return
        uid = str(update.effective_user.id)
        typing = asyncio.create_task(_keep_typing(update.message.chat))
        try:
            # run_agent does blocking network I/O: keep the event loop free
            answer = await asyncio.to_thread(run_agent, "tg:" + uid, update.message.text)
            audit(uid, "telegram_chat", update.message.text[:300])
        except Exception as exc:
            logging.exception("request failed")
            answer = ("حصل خطأ عند المعالجة (" + type(exc).__name__ + "). "
                      "جرّب تاني بعد لحظة.")
        finally:
            typing.cancel()
        for chunk in _split(answer):
            try:
                await update.message.reply_text(to_telegram_html(chunk), parse_mode="HTML")
            except Exception:
                await update.message.reply_text(to_plain(chunk))

    async def pending(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not allowed(update):
            return
        rows = execute("SELECT id,action,details FROM approvals WHERE status='pending' LIMIT 10")
        if not rows:
            await update.message.reply_text("مفيش موافقات معلقة.")
        for r in rows:
            await update.message.reply_text(
                f"{r['action']}\n{r['details']}\n/approve {r['id']}\n/reject {r['id']}")

    def decider(decision: str):
        async def handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
            if not allowed(update) or not ctx.args:
                return
            ok = decide_approval(ctx.args[0], str(update.effective_user.id), decision)
            await update.message.reply_text("تم." if ok else "مش لاقي الطلب أو اتقرر قبل كده.")
        return handler

    init_db()
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pending", pending))
    app.add_handler(CommandHandler("approve", decider("approve")))
    app.add_handler(CommandHandler("reject", decider("reject")))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    return app


def main() -> None:  # pragma: no cover - polling mode (local use)
    build_application().run_polling()


if __name__ == "__main__":
    main()
