"""Turn simple Markdown from the model into Telegram-safe HTML, or plain text."""
import html
import re

_CODE_BLOCK = re.compile(r"```(?:[a-zA-Z0-9_+-]*)\n?(.*?)```", re.S)
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
_ITALIC = re.compile(r"(?<![*\w])\*([^*\n]+)\*(?!\w)")
_HEAD = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$", re.M)
_BULLET = re.compile(r"^\s*[-*]\s+", re.M)


def _esc(t: str) -> str:
    return html.escape(t, quote=False)


def to_telegram_html(text: str) -> str:
    """Markdown -> Telegram HTML. Code blocks are protected first."""
    blocks: list = []

    def keep_block(m):
        blocks.append(m.group(1).rstrip("\n"))
        return "\x00B%d\x00" % (len(blocks) - 1)

    out = _CODE_BLOCK.sub(keep_block, text)
    out = _esc(out)
    out = _INLINE_CODE.sub(lambda m: "<code>" + m.group(1) + "</code>", out)
    out = _BOLD.sub(r"<b>\1</b>", out)
    out = _ITALIC.sub(r"<i>\1</i>", out)
    out = _HEAD.sub(lambda m: "<b>" + m.group(1).strip() + "</b>", out)
    out = _BULLET.sub("• ", out)
    out = re.sub(r"\[(.+?)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', out)
    for i, code in enumerate(blocks):
        out = out.replace("\x00B%d\x00" % i, "<pre>" + _esc(code) + "</pre>")
    return out


def to_plain(text: str) -> str:
    """Fallback when the HTML send is rejected: drop the markup, keep the words."""
    out = _CODE_BLOCK.sub(lambda m: m.group(1), text)
    out = _INLINE_CODE.sub(r"\1", out)
    out = _BOLD.sub(r"\1", out)
    out = _HEAD.sub(lambda m: m.group(1).strip(), out)
    out = _BULLET.sub("• ", out)
    return out
