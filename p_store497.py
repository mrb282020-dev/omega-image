#!/usr/bin/env python3
"""3.5.497: an instruction at the END of a message is followed (Main 14:10).

Measured on 3.5.495, same facts and same instruction, separate sessions:
  instruction LAST  -> 13.858s, no sentence about patience: FAIL
  instruction FIRST ->  9.001s, the sentence present: PASS
So a customer who writes «رد في سطر واحد» at the end of a long message is talking to nobody.
The fix is in the prompt assembly, not a nudge to the model: the last sentence of the message,
when it reads as an instruction, is lifted into the prompt as a directive that outranks the
shape rules - which is where the length rules already live, at the end, so they were beating it.
"""
import hashlib
import sys

BASE_MD5 = "71134e933545bb98cf2f188324900d3b"  # served 3.5.496

HELPERS = '''_TAIL_VERBS = ("رد", "اكتب", "اختصر", "لخص", "قول", "اذكر", "خليك", "استخدم", "بصيغة",
               "في سطر", "من غير", "بالعربي", "بالمصري", "بالانجليزي", "بالإنجليزي",
               "reply", "answer in", "keep it", "one line", "be brief")


def _tail_instruction(text) -> str:
    """3.5.497 (Main 14:10): the instruction at the end of a message, or empty.

    A customer who adds «رد في سطر واحد» to the end of a long message is giving an order. The
    shape rules live at the end of the prompt, so an instruction buried in the user's text lost
    to them. Only the last sentence is considered, it must be short, and it must read like an
    order rather than a fact: everything else is left alone.
    """
    t = str(text or "").strip()
    if not t:
        return ""
    _bits = [p.strip() for p in _re.split(r"[.!؟\\n]+", t) if p.strip()]
    if len(_bits) < 2:
        return ""
    last = _bits[-1]
    if len(last) > 90:
        return ""
    low = last.lower()
    if any(v in low for v in _TAIL_VERBS):
        return last
    return ""


def _tail_block(tail, en=False) -> str:
    """The lifted instruction, as a rule that outranks the shape rules."""
    if en:
        return ("The last line of the client's message is an instruction to you. Follow it "
                "exactly, above every shape rule in this prompt: " + str(tail))
    return ("آخر سطر في رسالة العميل تعليمات ليك. نفّذها بالحرف، وأهم من أي قاعدة شكل في "
            "التعليمات دي: " + str(tail))


'''

A_HELPER = "def _sys_prompt(base, text=None, history=None, cap=None, typed=False) -> str:"

A_APPEND = '''    if not _en:
        parts.append(
            "قواعد أخيرة، وأهم من أي حاجة فوق: الكلام بالمصري اللي الناس بتقوله - «خد» مش «خذ»، "'''
A_APPEND_NEW = '''    # 3.5.497 (Main 14:10): the client's own instruction at the END of the message. It goes
    # last, after the shape and length rules, because those rules sit here and were beating an
    # order buried in the message text.
    _ti = _tail_instruction(text)
    if _ti:
        parts.append(_tail_block(_ti, en=_en))
    if not _en:
        parts.append(
            "قواعد أخيرة، وأهم من أي حاجة فوق: الكلام بالمصري اللي الناس بتقوله - «خد» مش «خذ»، "'''

PAIRS = [
    (A_HELPER, HELPERS + A_HELPER),
    (A_APPEND, A_APPEND_NEW),
    ('                logging.getLogger("omega.cards").info(\n                    "probe answer kept its own source card(s)=%d %s",\n                    len(resp["sources"]), _evt("probe_card", "WC036"))', '                logging.getLogger("omega.cards").info(\n                    "probe answer kept its own source card(s)=%d %s",\n                    len(resp["sources"]), _evt("probe_card", "WC036"))\n                # 3.5.497 (Main 14:18): one provenance line, only when a wiki card is attached.\n                # The stale-name question is whether the model wrote the sentence or a leg did;\n                # this records that and nothing else - no user id, no session, no memory - and\n                # only for a public-entity answer carrying a Wikipedia card.\n                _wiki = [x for x in resp["sources"]\n                         if "wikipedia.org" in str(x.get("url") or "")]\n                if _wiki:\n                    logging.getLogger("omega.cards").warning(\n                        "probe_card wiki q=%s direct_out=%s answer60=%s url=%s %s",\n                        str(_turn.get("msg") or "")[:120].replace("\\n", " "),\n                        str((_SEARCH_DIAG or {}).get("direct_out") or "-")[:40],\n                        str(resp.get("answer") or "")[:60].replace("\\n", " "),\n                        str(_wiki[0].get("url") or "")[:80],\n                        _evt("probe_card", "WC036"))'),
    ('VERSION = "3.5.496"', 'VERSION = "3.5.497"'),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.496 bytes (%s)" % (path, md5))
        return 2
    for anchor, _new in PAIRS:
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR appears %d times (expected 1): %r" % (n, anchor[:70]))
            return 3
    out = src
    for anchor, new in PAIRS:
        out = out.replace(anchor, new, 1)
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: %d anchors, version 3.5.497, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
