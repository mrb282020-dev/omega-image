"""Scope the filed facts block to the visitor whose turn built it.

Cause, measured on live 3.5.454 on 15 Dec: `_mem_note` files this turn's facts block in
`_MEM_BY_MSG` keyed by the message text alone, and `_mem_prompt` prepends any filed block
whose text appears in the prompt, whoever is asking. So a caller with no identity at all
was told another visitor's name and preference:

  POST /api/webchat {"message":"إيه اسمي وإليه اللي بحبه؟"} with no cookie
  -> «اسمك سامي وبتحب القهوة السادة»

and the same text gave the same answer to a fresh cookie that had just introduced itself as
someone else. The block is stored data (the name is not in api.py), and the memory read
itself is identity-gated; the leak is the text-keyed handoff between the request and the
worker threads that build the prompt.

What this changes: the block is filed with the identity that built it, and attached only to a
prompt whose turn carries that same identity. No identity means no block - the old behaviour
for a cookie-less visitor, which answered without personal facts.

Applies to /app/omega/api.py. Refuses to build if an anchor has moved.
"""
import os
import sys

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

if "_mem_block_for(" in s:
    raise SystemExit("already applied: scoped facts block")

ANCHOR_FILE = '''            _MEM_BY_MSG[str(msg or "")[:600]] = blk'''
NEW_FILE = '''            # 3.5.456: a facts block belongs to the visitor whose turn built it. Filing it
            # under the message text alone let any caller who asked the same words receive it.
            _cid_note = str((_TURN.get() or {}).get("sub") or "")[:120]
            if _cid_note:
                _MEM_BY_MSG[str(msg or "")[:600]] = (_cid_note, blk)'''

ANCHOR_READ = '''        blk = ""
        for m, b in list(_MEM_BY_MSG.items()):
            if m and m in txt:
                blk = b
                break
        if not blk:
            # 3.4.831: the block may still be in flight. Only a model leg gets here, and it
            # would have blocked on the same read before, so waiting changes no answer.
            for m, ev in list(_MEM_PENDING.items()):
                if m and m in txt:
                    ev.wait(3.0)
                    break
            for m, b in list(_MEM_BY_MSG.items()):
                if m and m in txt:
                    blk = b
                    break'''
NEW_READ = '''        blk = _mem_block_for(txt)
        if not blk:
            # 3.4.831: the block may still be in flight. Only a model leg gets here, and it
            # would have blocked on the same read before, so waiting changes no answer.
            for m, ev in list(_MEM_PENDING.items()):
                if m and m in txt:
                    ev.wait(3.0)
                    break
            blk = _mem_block_for(txt)'''

ANCHOR_HELPER = '''def _mem_prompt(prompt: str) -> str:'''
NEW_HELPER = '''def _mem_block_for(txt: str) -> str:
    """The filed facts block for this turn, or "" when it belongs to someone else.

    3.5.456: the block used to be handed over by message text alone, so a caller with no
    identity could be handed another visitor's facts. The identity that filed it is stored
    with it, and only that identity gets it back.
    """
    try:
        cid = str((_TURN.get() or {}).get("sub") or "")[:120]
    except Exception:  # noqa: BLE001 - no identity is simply no block
        return ""
    if not cid:
        return ""
    for m, v in list(_MEM_BY_MSG.items()):
        if not m or m not in txt:
            continue
        if isinstance(v, tuple) and len(v) == 2 and str(v[0]) == cid:
            return str(v[1] or "")
        return ""
    return ""


def _mem_prompt(prompt: str) -> str:'''

for anchor, new, label in (
    (ANCHOR_FILE, NEW_FILE, "file the block with its identity"),
    (ANCHOR_READ, NEW_READ, "read the block by identity"),
    (ANCHOR_HELPER, NEW_HELPER, "the identity-scoped reader"),
):
    n = s.count(anchor)
    if n != 1:
        raise SystemExit("anchor %r matched %d times, expected 1 - refusing to build" % (label, n))
    s = s.replace(anchor, new, 1)

open(p, "w", encoding="utf-8").write(s)
import ast
ast.parse(s)
print("applied: scoped facts block ->", p, len(s), "bytes", s.count("\n"), "lines")
