import ast
import logging
import re
import sys
import types
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
tree = ast.parse(source)


def literal(name):
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError("no module constant %s" % name)


def func_src(name):
    # the LAST definition wins at runtime, so read the one that actually runs.
    hits = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if not hits:
        raise AssertionError("no function %s" % name)
    return ast.get_source_segment(source, hits[-1])


ns = {
    "_re": re,
    "_PRICE_FILLER": literal("_PRICE_FILLER"),
    "_rel_norm": lambda s: str(s or ""),
    "_evt": lambda *a: "TEST",
    "_time": types.SimpleNamespace(strftime=lambda f: "2026-12-16"),
    "urllib": types.SimpleNamespace(parse=types.SimpleNamespace(quote=lambda s: s)),
    "logging": logging,
}
for n in tree.body:
    if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_LIVE_ONLY_RE" for t in n.targets):
        exec(compile(ast.Module(body=[n], type_ignores=[]), "served-constants", "exec"), ns)
exec(compile(ast.parse(func_src("_live_only_q")), "served-live-only", "exec"), ns)
exec(compile(ast.parse(func_src("_merchant_price_row")), "served-price-row", "exec"), ns)
live_only, price_row = ns["_live_only_q"], ns["_merchant_price_row"]

NEWS = "ايه اللي حصل في مصر النهاردة"
YESTERDAY = "ايه اللي حصل في مصر امبارح"
FUEL = "كام سعر البنزين في مصر دلوقتي"
PHONE = "بكام الآيفون 15"
PAGE = "iphone 15 سعر 42,999 جنيه و 45,000 جنيه و 39,500 جنيه"


class Reached(BaseException):  # not Exception: the row builder swallows Exception by design
    pass


def reaches_page(msg):
    ns["_page_text"] = lambda url: (_ for _ in ()).throw(Reached(url))
    try:
        price_row(msg)
    except Reached:
        return True
    return False


if "--baseline" in sys.argv:
    assert live_only(NEWS) is False, "baseline unexpectedly treats the news ask as a live question"
    assert reaches_page(FUEL) is True, "baseline unexpectedly blocks the fuel ask"
    print("BASELINE FAIL reproduced: the news ask is not a live question, and the fuel ask reaches the merchant page")
    sys.exit(0)

# the live-source hunk, on _live_only_q
assert live_only(NEWS) is True, "the news ask still is not a live question"
assert live_only(YESTERDAY) is True, "the yesterday ask still is not a live question"
assert live_only("ايه اللي حصل في المشروع") is False, "a day-less ask became a live question"
assert live_only("ازيك عامل ايه النهاردة") is False, "a day word alone became a live question"
assert live_only(PHONE) is True, "a price ask that was live before is no longer live"
assert live_only("نتيجة مباراة الزمالك امبارح") is True, "the match-result ask is no longer live"

# the fuel and utility hunk, on _merchant_price_row
assert reaches_page(FUEL) is False, "the fuel ask still reaches the merchant page"
assert reaches_page("كام سعر الكهرباء في مصر") is False, "a utility ask still reaches the merchant page"
assert reaches_page("سعر أنبوبة البوتاجاز النهاردة") is False, "a gas ask still reaches the merchant page"
ns["_page_text"] = lambda url: (PAGE, "jumia")
row = price_row(PHONE)
assert isinstance(row, dict) and row.get("_merchant") is True, "the phone price row stopped being built"
assert "أقل سعر ظاهر" in row.get("snippet", ""), "the phone price line changed shape"
print("PASS: news and yesterday asks are live questions, day-less and day-word-only asks are not, "
      "price and match asks unchanged, fuel/gas/power never reach the merchant page, phone row unchanged (12 checks)")
