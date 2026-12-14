#!/usr/bin/env python3
"""Our own catalogue price is not an unsourced market claim.

Live 3.5.387, «عايز أترجم ملف PDF، أعمل ايه؟»:
    streamed: «ابعت الملف وأنا أقراه وأعدّ كلماته وأقولك سعر الوحدة (80 جنيه لكل 250 كلمة).»
    final   : «مش لاقي مصدر لحظي دلوقتي.»

The model answered, the answer was streamed to the visitor, and the money guard from
3.5.366 deleted it at the exit:

    if answer and not sources and _dg_hit(_DG_MONEY_PATS, _dg_norm(answer)):
        resp["answer"] = _NO_SOURCE_LINE

«80 جنيه لكل 250 كلمة» is OUR price, from the price list the prompt is built from, and it
has no web card because it is not on the web. The exemption: a question about one of our
own services is answered from our own list, and an answer whose every figure appears in
that list is sourced by it.

Run:  OMEGA_API=/app/omega/api.py python fix15_own_price.py
"""
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
VER = "3.5.391"
ERRFILE = "/tmp/fix15_error.txt"
MARK = "_own_price_ask_mine"


def die(msg):
    line = "fix15 FAILED: " + msg
    try:
        open(ERRFILE, "w", encoding="utf-8").write(line + "\n")
    except Exception:  # noqa: BLE001
        pass
    print(line)
    print(line, file=sys.stderr)
    sys.exit(1)


src = open(API, encoding="utf-8").read()
if MARK in src:
    print("fix15: already applied (%s is present), nothing to do" % MARK)
    sys.exit(0)

# a new name must not already exist: the base already has _own_price_answer(msg), and
# redefining a top-level name is what refused a build earlier tonight.
for _new in ("_own_price_ask_mine", "_own_price_figures"):
    if ("def %s(" % _new) in src:
        die("the name %s is already defined in this tree - pick another" % _new)

HELPER = '''# 3.5.391 (Main 21:44): our own price is not an unsourced claim. The money guard at the
# exit refuses a price with no card behind it, and it was deleting the whole answer when the
# model quoted our own list - «80 جنيه لكل 250 كلمة» comes from the price list the prompt is
# built from, and it has no web card because it is not on the web.
def _own_price_ask_mine(msg) -> bool:
    """True when the question is about one of our own services, not a market rate."""
    try:
        low = str(msg or "").strip().lower()
        if not low:
            return False
        if any(w in low for w in _MARKET_WORDS):
            return False
        if any(w in low for w in _SERVICE_WORDS):
            return True
        # an unclear price ask («السعر كام؟») is answered from our list too
        return bool(_service_price_ask(msg))
    except Exception:  # noqa: BLE001 - an unreadable question is not an exemption
        return False


def _own_price_figures(ans) -> bool:
    """True when every figure in the answer appears in our own price list."""
    try:
        a = str(ans or "")
        _nums = _re.findall(r"\\d[\\d,\\.]*", a)
        if not _nums:
            return False
        _ref = str(_price_list_sentence() or "")
        _ref += " " + " ".join(
            "%s %s" % (str(_r.get("price_text") or ""), str(_r.get("line") or ""))
            for _r in SERVICE_CATALOG)
        # 3.5.391: the prompt carries its own price sentences, and one of them gives the
        # translation unit price the list does not («80 لكل 250 كلمة»). A figure the prompt
        # itself tells the model to say is ours. Only price sentences are read, so a market
        # rate cannot hide in an unrelated number.
        try:
            _ref += " " + " ".join(
                _ln for _ln in str(_WEB_SYSTEM_TPL or "").split("\\n")
                if ("سعر" in _ln) or ("جنيه" in _ln))
        except Exception:  # noqa: BLE001
            pass
        _rnums = _re.findall(r"\\d[\\d,\\.]*", _ref)
        return bool(_rnums) and all(n in _rnums for n in _nums)
    except Exception:  # noqa: BLE001
        return False


'''

_route = '@app.post("/api/webchat")'
_i = src.find(_route)
if _i < 0:
    die("the webchat route is missing")
src = src[: _i] + HELPER + src[_i:]

OLD = (
    '            if (isinstance(resp, dict) and resp.get("answer")\n'
    '                    and not (resp.get("sources") or [])\n'
    '                    and _dg_hit(_DG_MONEY_PATS, _dg_norm(resp.get("answer")))):'
)
NEW = (
    '            _own_msg = ""\n'
    '            try:\n'
    '                _own_msg = str(_LAST_MSG[0] or "")\n'
    '            except Exception:  # noqa: BLE001\n'
    '                _own_msg = ""\n'
    '            if (isinstance(resp, dict) and resp.get("answer")\n'
    '                    and not (resp.get("sources") or [])\n'
    '                    and not _own_price_ask_mine(_own_msg)\n'
    '                    and not _own_price_figures(resp.get("answer"))\n'
    '                    and _dg_hit(_DG_MONEY_PATS, _dg_norm(resp.get("answer")))):'
)

if OLD in src:
    src = src.replace(OLD, NEW, 1)
else:
    parts = re.split(r"\s+", OLD.strip())
    pat = re.compile(r"\s+".join(re.escape(p) for p in parts))
    m = pat.search(src)
    if not m:
        die("the money guard's condition was not found - the tree is not the shape this expects")
    src = src[: m.start()] + NEW + src[m.end():]
    print("fix15 note: placed the exemption by whitespace-tolerant match")

_found = re.findall(r'"3\.5\.(\d+)"', src)
if not _found:
    die("no version literal to bump")
_cur = "3.5." + str(max(int(x) for x in _found))
if _cur != VER:
    src = src.replace('"' + _cur + '"', '"' + VER + '"')

open(API, "w", encoding="utf-8").write(src)

import ast

try:
    ast.parse(src)
except SyntaxError as exc:
    die("patched file does not parse: %s" % exc)

for need in ("_own_price_ask_mine", "_own_price_figures", VER):
    if need not in src:
        die("missing after patch: " + need)
if src.count("def _own_price_figures(") != 1:
    die("_own_price_figures is defined more than once")
print("patched: %s %s (our own price is sourced by our own list)" % (API, VER))
