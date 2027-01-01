"""3.5.741 (Main 04:35): a route the app mounts and the door does not declare is a 404.

The overlay suite mounted /robots.txt, /sitemap.xml and twenty-two more, /health reported the suite
installed, and every one of them answered {"error":"not_found"} because _ROUTE_DECL - the table the
3.5.461 gate reads - never heard of them. This test asks the app what it serves and asks the table
what it allows, so the next mounted route cannot be born unreachable.
"""
import pytest

from omega import api


def _concrete(path: str) -> str:
    """A path a request could actually carry: every {template} becomes one plain segment."""
    out = []
    for part in path.strip("/").split("/"):
        out.append("x1" if part.startswith("{") else part)
    return "/" + "/".join(p for p in out if p != "")


# FastAPI mounts its own documentation UI. The door does not declare it on purpose: the API
# surface is not published to strangers, and /openapi.json (which the harness gate guards) is the
# only machine-readable door we keep.
HIDDEN_ON_PURPOSE = {"/docs", "/docs/oauth2-redirect", "/redoc"}


def test_every_mounted_route_is_declared():
    missing = []
    for route in api.app.routes:
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", None) or set()
        if not path or path.startswith("/static") or path in HIDDEN_ON_PURPOSE:
            continue
        for method in sorted(m for m in methods if m in {"GET", "POST", "PUT", "PATCH", "DELETE"}):
            if api._route_declaration(method, _concrete(path)) is None:
                missing.append("%s %s" % (method, path))
    assert not missing, "mounted but undeclared (the door answers 404): %s" % sorted(missing)[:12]


def test_the_seo_and_bot_routes_specifically_are_reachable():
    """The five that were actually broken on 3.5.740."""
    for method, path in (("GET", "/robots.txt"), ("GET", "/sitemap.xml"),
                         ("GET", "/seo"), ("GET", "/api/bot/config")):
        assert api._route_declaration(method, path) is not None, "%s %s" % (method, path)
    # /manifest.json is the mirror case: nothing serves it (the PWA was dropped and
    # /manifest.webmanifest answers 404 by its own hand), so the door must not promise it either.
    assert api._route_declaration("GET", "/manifest.json") is None
