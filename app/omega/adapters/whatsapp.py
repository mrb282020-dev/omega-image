"""WhatsApp Cloud API adapter (Meta Graph API).

Receiving: GET verification handshake + POST webhook with X-Hub-Signature-256 check.
Sending: POST /<version>/<phone_number_id>/messages with the Cloud API access token.
Meta wants the webhook acknowledged in a couple of seconds, so a message is accepted,
acknowledged, and then answered in a background thread.
"""
import hashlib
import hmac
import json
import logging
import threading
import urllib.request

from fastapi import APIRouter, HTTPException, Query, Request

from ..agent import run_agent
from ..config import get_settings

router = APIRouter()
log = logging.getLogger("omega.whatsapp")

MAX_CHARS = 3900  # WhatsApp rejects text bodies over 4096 characters


def verify_signature(secret: str, body: bytes, header: str) -> bool:
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])


def extract_messages(payload: dict) -> list:
    """Every inbound message as a dict: sender, text, id, kind."""
    out = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []):
                kind = m.get("type", "")
                if kind == "text":
                    text = (m.get("text") or {}).get("body", "")
                elif kind in {"audio", "voice"}:
                    text = "[voice note]"
                elif kind in {"image", "video", "document", "sticker"}:
                    text = "[" + kind + "]"
                elif kind == "button":
                    text = (m.get("button") or {}).get("text", "")
                elif kind == "interactive":
                    it = m.get("interactive") or {}
                    text = ((it.get("button_reply") or it.get("list_reply") or {}).get("title", ""))
                else:
                    text = ""
                out.append({"from": m.get("from", ""), "text": text,
                            "id": m.get("id", ""), "kind": kind})
    return out


def _post(payload: dict) -> bool:
    s = get_settings()
    if not (s.whatsapp_token and s.whatsapp_phone_number_id):
        log.info("WhatsApp send skipped: token or phone number id not set")
        return False
    url = (f"https://graph.facebook.com/{s.whatsapp_api_version}/"
           f"{s.whatsapp_phone_number_id}/messages")
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + s.whatsapp_token,
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed Meta host
            return 200 <= r.status < 300
    except Exception as exc:  # noqa: BLE001 - reported to the log, never fatal
        detail = ""
        try:
            detail = exc.read().decode()[:400]  # type: ignore[attr-defined]
        except Exception:
            pass
        log.error("whatsapp send failed: %s %s", exc, detail)
        return False


def send_text(to: str, text: str) -> bool:
    ok = True
    for i in range(0, len(text) or 1, MAX_CHARS):
        chunk = text[i:i + MAX_CHARS]
        ok = _post({"messaging_product": "whatsapp", "to": to, "type": "text",
                    "text": {"preview_url": True, "body": chunk}}) and ok
    return ok


def mark_read(message_id: str) -> None:
    if message_id:
        _post({"messaging_product": "whatsapp", "status": "read",
               "message_id": message_id, "typing_indicator": {"type": "text"}})


def _allowed(sender: str) -> bool:
    allowed = get_settings().whatsapp_numbers
    if not allowed:
        return True  # empty allowlist means the business line answers everyone
    return sender in allowed or ("+" + sender) in allowed


def _answer(sender: str, text: str, message_id: str) -> None:
    try:
        mark_read(message_id)
        reply = run_agent("wa:" + sender, text)
    except Exception as exc:  # noqa: BLE001 - the user gets a clear message instead of silence
        log.exception("whatsapp turn failed")
        reply = "حصل خطأ عند المعالجة (" + type(exc).__name__ + "). جرّب تاني بعد لحظة."
    send_text(sender, reply)


@router.get("/webhooks/whatsapp")
def verify(mode: str = Query(None, alias="hub.mode"),
           token: str = Query(None, alias="hub.verify_token"),
           challenge: str = Query(None, alias="hub.challenge")):
    s = get_settings()
    if mode == "subscribe" and s.whatsapp_verify_token and token == s.whatsapp_verify_token:
        return int(challenge) if challenge and challenge.isdigit() else challenge
    raise HTTPException(403, "Verification failed")


@router.post("/webhooks/whatsapp")
async def inbound(request: Request):
    s = get_settings()
    body = await request.body()
    if s.whatsapp_app_secret:
        if not verify_signature(s.whatsapp_app_secret, body,
                                request.headers.get("x-hub-signature-256", "")):
            raise HTTPException(403, "Bad signature")
    else:
        log.warning("WHATSAPP_APP_SECRET is not set: accepting unsigned webhook calls")
    handled = 0
    for m in extract_messages(json.loads(body or b"{}")):
        sender = m["from"]
        if not sender or not _allowed(sender) or not m["text"]:
            continue
        if m["kind"] in {"audio", "voice"}:
            send_text(sender, "الصوت مش مدعوم لسه. اكتب طلبك في رسالة وأنا أنفذه.")
            handled += 1
            continue
        threading.Thread(target=_answer, args=(sender, m["text"], m["id"]),
                         daemon=True).start()
        handled += 1
    return {"handled": handled}
