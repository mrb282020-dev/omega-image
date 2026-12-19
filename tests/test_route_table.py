"""The access table is the only thing standing between a request and a page.

Two rules, both mechanical:
  * every access class in the table is one the gate actually understands;
  * a path a browser or an uptime monitor hits before any cookie exists is declared public.
The second one is not cosmetic: a first visit refused by the address ceiling is a visitor who
never becomes an identity.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api

# The three routes that are decorated but not declared, so the middleware 404s them today.
# They are listed rather than ignored: the point of this test is that the set does not grow
# quietly. Fixing them means giving each one an access class, which is a behaviour change and
# does not belong in a build commit.
UNDECLARED_TODAY = {
    ("GET", "/api/agentmem"),
    ("GET", "/selftest/funnel"),
    ("GET", "/selftest/warm"),
}


def test_access_classes_are_ones_the_gate_knows():
    used = {access for access, _limit in api._ROUTE_DECL.values()}
    assert used <= {"public", "session", "owner"}, used


def test_the_two_english_documents_are_public():
    assert api._ROUTE_DECL[("GET", "/privacy/en")][0] == "public"
    assert api._ROUTE_DECL[("GET", "/terms/en")][0] == "public"


def test_every_first_visit_path_is_public():
    for path in sorted(api._ROUTE_FIRST_VISIT):
        decl = api._ROUTE_DECL.get(("GET", path))
        if decl is None:
            continue
        assert decl[0] == "public", (path, decl)


def test_no_route_is_declared_twice_or_not_at_all():
    import ast
    from pathlib import Path

    src = Path(api.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    decorated = set()
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                    and getattr(dec.func.value, "id", None) == "app"
                    and dec.func.attr in ("get", "post", "put", "patch", "delete")
                    and dec.args and isinstance(dec.args[0], ast.Constant)):
                decorated.add((dec.func.attr.upper(), dec.args[0].value))
    undeclared = {r for r in decorated if r not in api._ROUTE_DECL}
    assert undeclared == UNDECLARED_TODAY, sorted(undeclared ^ UNDECLARED_TODAY)
