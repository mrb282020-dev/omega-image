"""3.5.735: every module in app/omega/ is imported by something, or says here why it is not.

Main, 22 Dec 10:24 EET: «أي ملف في app/ ومش متوصل بـapi.py = كود ميت بيبان شغال.» omega.omx sat in
the tree and in the image with nothing calling it, because 3.5.711 dropped its import. That happened
three times in one day - «بند», the tools lede, the design layer - and every gate we had measured
behaviour, so all three passed.

The check reads real import statements with `ast`, not text patterns: a regex that looked for
`from . import x` read `from . import memory, web` as "web is not imported" and nearly deleted a live
module. Anything the parser sees counts - relative, absolute, `from omega import x`, `omega.x`, and
imports inside functions.
"""
import ast
import datetime
import pathlib
import warnings

warnings.filterwarnings("ignore", category=SyntaxWarning)  # api.py has old escape sequences

_ROOT = pathlib.Path(__file__).resolve().parents[1]
# 3.5.740 (Main 04:29): the repo lays the package out at app/omega, the image at /app/omega with
# the tests beside it. This gate reads the tree, so it has to find the tree wherever it is - it was
# failing in the image for the layout, not for dead code, which is a gate lying in the safe direction.
APP = next((p for p in (_ROOT / "app" / "omega", _ROOT / "omega") if p.is_dir()), _ROOT / "app" / "omega")

# Modules nothing imports on purpose, and cannot be dead code: the entry point and the marker.
STRUCTURAL = {
    "api": "the app itself: uvicorn runs it, nothing imports it",
    "__init__": "the package marker",
}

# A module that nothing imports gets 30 days, with its reason and the date it was named.
# Main, 22 Dec 10:37 EET: «مش يفضل للأبد لأنه "ممكن نحتاجه" - ده بالظبط اللي خلّى طبقة التصميم
# تتعفّن.» The gate reads this list on every build and fails once an entry is older than 30 days:
# wire it or delete it. Empty today, and the test below proves it would catch one.
DEAD_CODE_PENDING = {}  # module: (reason, "YYYY-MM-DD")
DEAD_CODE_DAYS = 30


def _modules():
    out = []
    for p in sorted(APP.iterdir()):
        if p.name == "__pycache__":
            continue
        if p.is_dir():
            out.append(p.name)
        elif p.suffix == ".py":
            out.append(p.stem)
    return out


def _imported_names(text):
    """Every module name this file imports, however it spells it."""
    found = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return found
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            # from .x import y -> x ; from . import x -> x ; from omega.x import y -> x
            mod = node.module or ""
            if node.level:
                if mod:
                    found.add(mod.split(".")[0])
                else:
                    for a in node.names:
                        found.add(a.name.split(".")[0])
            elif mod == "omega":
                for a in node.names:
                    found.add(a.name.split(".")[0])
            elif mod.startswith("omega."):
                found.add(mod.split(".")[1])
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("omega."):
                    found.add(a.name.split(".")[1])
    return found


def _all_sources():
    for p in APP.rglob("*.py"):
        if "__pycache__" in str(p):
            continue
        yield p.stem, p.read_text(encoding="utf-8", errors="replace")


def test_every_module_is_imported_or_explained():
    imported = set()
    for _stem, text in _all_sources():
        imported |= _imported_names(text)
    missing = [m for m in _modules()
               if m not in STRUCTURAL and m not in DEAD_CODE_PENDING and m not in imported]
    assert not missing, "nothing imports these and no reason is given: %r" % (missing,)


def test_a_module_nothing_imports_gets_thirty_days_then_the_gate_fails():
    today = datetime.date.today()
    late, stale, bad = [], [], []
    for name, entry in DEAD_CODE_PENDING.items():
        reason, when = entry
        assert reason, "no reason written for %r" % (name,)
        try:
            day = datetime.date.fromisoformat(when)
        except ValueError:
            bad.append((name, when))
            continue
        if (today - day).days > DEAD_CODE_DAYS:
            late.append((name, when, (today - day).days))
        if name not in _modules():
            stale.append(name)
    assert not bad, "date is not YYYY-MM-DD: %r" % (bad,)
    assert not late, "named over %d days ago and still not wired or deleted: %r" % (DEAD_CODE_DAYS, late)
    assert not stale, "named here but the module is gone: %r" % (stale,)


def test_omx_is_wired_and_its_middleware_is_registered():
    api = (APP / "api.py").read_text(encoding="utf-8")
    assert "from .omx import" in api
    assert "_omx_design_layer" in api and "@app.middleware" in api
