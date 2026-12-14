#!/usr/bin/env python3
"""3.5.388 - two live defects a stranger meets in his first minute.

1. A how-to that ends in «أعمل ايه؟» was read as an instruction to build a page.
   `_is_build_request()` counted a bare «اعمل/أعمل» as an imperative with no object,
   so «عايز أترجم ملف PDF، أعمل ايه؟» went to the builder, the builder found no
   reference material, and the turn ended on «مش لاقي مصدر لحظي دلوقتي.»
   Fix is the class: an imperative counts only when the message names something
   buildable. «اعمل موقع لمشروعي» and «بكام أعمل موقع؟» behave as before.

2. Every anonymous caller received the internal store diagnostic from
   /api/webchat and the final event of /api/webchat/stream: last_key (the KV key
   schema), me_sub (the caller's own bucket id), the provider caps and any Neon
   error string. The diagnostic is still built and now logged on every turn; it is
   attached only for an owner session or the probe key.

Run:  OMEGA_API=/app/omega/api.py python gate388.py
"""
import ast
import os
import re
import sys

API = os.environ.get("OMEGA_API", "/app/omega/api.py")
VER = "3.5.388"
MARK = "3.5.388-store-gate"

src = open(API, encoding="utf-8").read()

if MARK in src and "_BUILD_OBJECTS" in src:
    print("already at " + VER + ", nothing to do")
    sys.exit(0)

# ---------------------------------------------------------------- 1. the predicate
NEW = '''# 3.5.388: things a build request can name. An imperative without one of these is a
# question («أعمل ايه؟» = what do I do), not an instruction, and routing it to the builder
# ended the turn on a no-source line for questions that need no source at all.
_BUILD_OBJECTS = ("موقع", "مواقع", "سايت", "site", "website", "متجر", "ستور", "store",
                  "shop", "تطبيق", "ابليكيشن", "أبليكيشن", "app", "بوت", "bot",
                  "بروفايل", "بورتفوليو", "portfolio", "صفحة", "صفحه", "لاندنج",
                  "landing", "بيدج", "page")


def _is_build_request(msg):
    """A request to build a page is the work itself, not a question about its price."""
    low = str(msg or "").lower()
    if _price_word(low):
        return False
    if any(n in low for n in _BUILD_PAGE_NOUNS):
        return True
    if not any(v in low for v in _BUILD_IMPERATIVES):
        return False
    return any(o in low for o in _BUILD_OBJECTS)'''

pat = re.compile(r"def _is_build_request\(msg\):.*?any\(n in low for n in _BUILD_PAGE_NOUNS\)\)", re.S)
m = pat.search(src)
if not m:
    sys.exit("fix12 FAILED: _is_build_request is not the shape this patch expects")
src = src[:m.start()] + NEW + src[m.end():]

# ---------------------------------------------------------------- 2. the store gate
HELP = '''def _sd_attach(request, resp):
    """3.5.388-store-gate: the diagnostic is built and logged on every turn, and attached
    only for an owner session or the probe key. Anonymous callers were getting last_key
    (the KV key schema), me_sub (their own bucket id) and the provider caps."""
    try:
        _sd = _store_diag()
    except Exception:  # noqa: BLE001 - a diagnostic never costs an answer
        return
    try:
        logging.getLogger("omega.store").info(
            "store diag %s", json.dumps(_sd, ensure_ascii=False, default=str))
    except Exception:  # noqa: BLE001 - logging never costs an answer
        pass
    _own = False
    try:
        _own = bool(_probe_ok(request))
    except Exception:  # noqa: BLE001
        _own = False
    if not _own:
        try:
            _own = bool(_is_owner_email(str((_read_session(request) or {}).get("email") or "")))
        except Exception:  # noqa: BLE001 - an unreadable session is not the owner
            _own = False
    if _own and isinstance(resp, dict):
        resp["store"] = _sd


def _store_diag():'''

if "def _store_diag():" not in src:
    sys.exit("store gate FAILED: _store_diag is not in the file")
src = src.replace("def _store_diag():", HELP, 1)

old = 'resp["store"] = _store_diag()'
n = src.count(old)
if n == 0:
    sys.exit("store gate FAILED: no resp[\"store\"] site found")
src = src.replace(old, '_sd_attach(request, resp)  # ' + MARK)

src = re.sub(r'^VERSION = "3\.5\.\d+"', 'VERSION = "' + VER + '"', src, count=1, flags=re.M)

try:
    ast.parse(src)
except SyntaxError as exc:
    sys.exit("patched file does not parse: %s" % exc)
if src.count("def _is_build_request(") != 1:
    sys.exit("fix12 FAILED: _is_build_request is defined more than once")
if src.count("def _sd_attach(") != 1 or src.count("def _store_diag(") != 1:
    sys.exit("store gate FAILED: a definition is duplicated")

open(API, "w", encoding="utf-8").write(src)
print("patched: %s %s predicate=fix12 store_gate_sites=%d" % (API, VER, n))
