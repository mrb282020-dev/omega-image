"""3.5.348: the style block carries no personal name.

Main 13:23: the name appears only in the vocative inside advice answers («يا عمر» in a code
block, «عمر، إزيك؟» at the start of an answer, «هتبقى فنان فيها يا عمر»), while «انت مين؟»,
«عرفني بنفسك», a plain product question and «مين عمر؟» all come back without it. That is the
shape of a style instruction or example written in the owner's own voice with his name still
in it, and the one block that reaches every visitor is the house style.

This scrubs personal names out of the house style before it is cached and sent, logs at warning
level when it had to change something (so the stored text is identified instead of guessed at),
and reports a flag on the per-turn diagnostic. Nothing else about the block changes.
Applies after 3.5.347.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.348"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    'def _house_style() -> str:\n',
    '# 3.5.348 (Main 13:23): no personal name reaches a visitor through the style block.\n'
    '_HS_PERSONAL = re.compile(\n'
    '    r"(?:عمر\\s+عبده\\s+عوض|عبده\\s+عوض|عمر|Omar|OMAR)")\n'
    '_HS_SCRUBBED = {"hit": False, "n": 0}\n'
    '\n'
    '\n'
    'def _hs_scrub(text: str) -> str:\n'
    '    """Remove the owner\'s name from a block that is sent to every visitor."""\n'
    '    try:\n'
    '        out, n = _HS_PERSONAL.subn("صاحب المشروع", str(text or ""))\n'
    '        if n:\n'
    '            _HS_SCRUBBED["hit"] = True\n'
    '            _HS_SCRUBBED["n"] = int(_HS_SCRUBBED.get("n") or 0) + int(n)\n'
    '            logging.getLogger("omega.style").warning(\n'
    '                "house style carried a personal name: %d replacement(s); the block is "\n'
    '                "scrubbed before it reaches a visitor", int(n))\n'
    '        return out\n'
    '    except Exception:  # noqa: BLE001 - a style scrub never costs an answer\n'
    '        return str(text or "")\n'
    '\n'
    '\n'
    'def _house_style() -> str:\n',
    "hs-scrub-def",
)

s = swap(
    '        with _HS_LOCK:\n'
    '            _HS["text"] = text\n'
    '            _HS["at"] = now\n'
    '        _apply_repo_style(text)\n'
    '        return text\n',
    '        # 3.5.348: the one block every visitor receives, with no personal name in it.\n'
    '        text = _hs_scrub(text)\n'
    '        with _HS_LOCK:\n'
    '            _HS["text"] = text\n'
    '            _HS["at"] = now\n'
    '        _apply_repo_style(text)\n'
    '        return text\n',
    "hs-apply",
)

s = swap(
    '        "me_sub": str(_STORE_DIAG.get("me_sub") or "")[:80],\n',
    '        "me_sub": str(_STORE_DIAG.get("me_sub") or "")[:80],\n'
    '        "house_style_scrubbed": dict(_HS_SCRUBBED),\n',
    "diag-flag",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.348 (no personal name in the style block)")
