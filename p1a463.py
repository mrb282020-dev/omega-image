"""3.5.463: Phase 1 first landing, third cut. HEAD mirrors GET on the probe routes, and no Every route declares its access and its limit; a route with
no declaration is refused instead of served. Run from /app.

The declaration table is computed from the route decorators in this same file, so it cannot
drift from the routes it describes, and access is taken from the gate each route already sits
behind, so this landing changes nothing a visitor can see. What changes is that a path nobody
declared is now a 404 by default rather than a route that exists because someone forgot a gate,
and every route gets a per-address budget with an explicit exemption list.
"""
import ast
import hashlib
import re
import sys

API = "omega/api.py"

ASSET_PREFIXES = ("/favicon", "/apple-touch", "/omega-logo", "/icon", "/img/", "/dl/",
                  "/audio/", "/climg", "/static/", "/storeimg/")
PUBLIC_API_LIMIT = 30      # per address per route per minute, default for a public POST
PUBLIC_PAGE_LIMIT = 240
SESSION_LIMIT = 120

# The abuse and spend surface gets its real budget here, not the class default. These are the
# doors a stranger can reach with no account; the numbers are per address per route per minute.
PUBLIC_POST_LIMITS = {
    "POST /api/webchat": 20,
    "POST /api/webchat/stream": 20,
    "POST /api/chat/image": 10,
    "POST /api/security/scan": 3,
    "POST /api/shop/ask": 20,
    "POST /api/shop/order": 10,
    "POST /api/store/upload": 5,
    "POST /api/store/photo": 10,
    "POST /api/store/catalog": 20,
    "POST /api/store/shopinfo": 20,
    "POST /api/store/orders/seen": 30,
    "POST /api/support": 5,
    "POST /api/lab/run": 5,
    "POST /api/tts": 10,
    "POST /api/anim/voice": 5,
    "POST /api/bot/ask": 20,
}

# limit 0 is only for things that must never be refused: assets, health, and the harness doors
# that carry their own key. The build test refuses a public route with limit 0 outside this list.
EXEMPT_PREFIXES = ("/favicon", "/apple-touch", "/omega-logo", "/icon", "/img/", "/dl/",
                   "/audio/", "/climg", "/static/", "/storeimg/", "/selftest")


HEAD_BLOCK = '\n# 3.5.463 (Main 06:00): HEAD mirrors GET on the routes a monitor probes. FastAPI answers 405 to a\n# HEAD on a GET-only route, and a monitor that gets 405 on the health route decides the site is\n# down. These three are registered for HEAD against the same handler, so the status and headers\n# match GET exactly; they are not in the schema because they add no API surface.\nfor _hp, _hfn in (("/", landing), ("/health", health), ("/ready", ready)):\n    try:\n        app.add_api_route(_hp, _hfn, methods=["HEAD"], include_in_schema=False)\n    except Exception:  # noqa: BLE001 - a missing HEAD must never stop the app from starting\n        _guard_err("startup:head_route")\n'


def main() -> int:
    src = open(API, encoding="utf-8").read()

    if "_ROUTE_DECL" in src:
        print("omega/api.py: already applied")
        return 1

    tree = ast.parse(src)
    pub_exact, pub_prefix = (), ()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "_PUBLIC_EXACT":
                    pub_exact = ast.literal_eval(node.value)
                elif isinstance(t, ast.Name) and t.id == "_PUBLIC_PREFIX":
                    pub_prefix = ast.literal_eval(node.value)
    if not pub_exact or not pub_prefix:
        print("omega/api.py: could not read the public path lists")
        return 1

    def is_public(p):
        return p in pub_exact or any(p.startswith(x) for x in pub_prefix)

    rows = []
    seen = set()
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            if getattr(dec.func.value, "id", None) not in ("app", "router"):
                continue
            if dec.func.attr not in ("get", "post", "put", "patch", "delete", "head", "options"):
                continue
            if not dec.args or not isinstance(dec.args[0], ast.Constant):
                continue
            path = dec.args[0].value
            method = dec.func.attr.upper()
            key = (method, path)
            if key in seen:
                continue
            seen.add(key)
            public = is_public(path)
            _key = "%s %s" % (method, path)
            if path.startswith(EXEMPT_PREFIXES) or path in ("/health", "/ready"):
                limit = 0
            elif _key in PUBLIC_POST_LIMITS:
                limit = PUBLIC_POST_LIMITS[_key]
            elif public and method == "POST":
                limit = PUBLIC_API_LIMIT
            elif public:
                limit = PUBLIC_PAGE_LIMIT
            else:
                limit = SESSION_LIMIT
            rows.append((method, path, "public" if public else "session", limit))

    if len(rows) < 200:
        print("omega/api.py: only %d routes found, refusing to write a table this short" % len(rows))
        return 1

    table = "\n".join(
        '    ("%s", "%s"): ("%s", %d),' % (m, p, a, l) for m, p, a, l in sorted(rows))
    block = '''

# --- 3.5.461 (Phase 1, first landing): every route declares its access and its limit --------
# A route that is not in this table is refused, not served, so an endpoint cannot open because
# someone forgot a gate. Access is the gate the route already sits behind, so nothing a visitor
# sees changes here; the limit is a per-address budget per route, 0 meaning exempt. Generated
# from the decorators in this file: the build test fails if a route is missing a declaration.
_ROUTE_DECL = {
__ROUTE_TABLE__
}
_ROUTE_DECL_PARTS = tuple(
    (m, tuple(p.strip("/").split("/")), a, l) for (m, p), (a, l) in _ROUTE_DECL.items())
_ROUTE_UNDECLARED = {}


def _route_declaration(method: str, path: str):
    """The declaration for this request, or None. Templates match segment by segment."""
    hit = _ROUTE_DECL.get((method, path))
    if hit is not None:
        return hit
    if method == "HEAD":
        # Starlette answers HEAD on a GET route, so a HEAD probe is that route's request.
        hit = _ROUTE_DECL.get(("GET", path))
        if hit is not None:
            return hit
    parts = tuple(str(path or "").strip("/").split("/"))
    if method == "OPTIONS":
        # A preflight for a path we serve must never be a 404; it carries no work of its own.
        for _m, tmpl, _a, _l in _ROUTE_DECL_PARTS:
            if len(tmpl) != len(parts):
                continue
            if all(w.startswith("{") or w == g for w, g in zip(tmpl, parts)):
                return ("public", 0)
    for m, tmpl, access, limit in _ROUTE_DECL_PARTS:
        if m != method or len(tmpl) != len(parts):
            continue
        ok = True
        for want, got in zip(tmpl, parts):
            if want.startswith("{") and want.endswith("}"):
                continue
            if want != got:
                ok = False
                break
        if ok:
            return (access, limit)
    return None


_ROUTE_HITS = {}
_ROUTE_ADDR = {}
_ROUTE_ADDR_IDS = {}
# Routes a browser or an uptime monitor hits BEFORE any cookie exists. Refusing a first visit
# creates a visitor who never becomes an identity, so these are never refused by the address
# ceiling or the mint cap - they still carry their own per-identity limit. 3.5.463 (Main 06:00).
_ROUTE_FIRST_VISIT = frozenset((
    "/", "/chat", "/login", "/signup", "/forgot", "/reset", "/verify", "/plans", "/services",
    "/services/", "/privacy", "/terms", "/contact", "/tools", "/security", "/robots.txt",
    "/sitemap.xml", "/manifest.json", "/health", "/ready", "/favicon.ico", "/favicon.png",
    "/omega-logo.png", "/apple-touch-icon.png", "/bot/demo",
))
# POSTs a caller makes before any cookie exists: the auth doors, a customer on a shop's own site,
# the widget on a client page, the first chat message from a webview, and the support form.
_FIRST_VISIT_POSTS = frozenset((
    "/api/shop/ask", "/api/shop/order", "/api/bot/ask", "/api/webchat", "/api/webchat/stream",
    "/api/support", "/api/chat/image", "/api/tts", "/api/anim/voice", "/auth/google/gsi",
))
_ROUTE_ADDR_MAX = 300     # coarse ceiling per address per minute, all routes together
_ROUTE_ID_MAX = 60        # new identities one address may create per minute


def _route_who(request):
    """(identity, address) for the route limiter (3.5.461, Main 05:51).

    The identity is the visitor: the signed-in subject, else the visitor id the door mints and
    the browser keeps. The address is NOT the identity - Egyptian mobile carriers put thousands
    of unrelated people behind one CGNAT address, so a per-address limit is a per-carrier limit.
    The address is only a coarse ceiling and a cap on how many identities one host may mint.
    """
    ident = ""
    addr = ""
    try:
        _sub, _sid = _mem_ident(request)
        ident = str(_sub or "")
    except Exception:  # noqa: BLE001 - no identity is still a limitable request
        ident = ""
    if not ident:
        try:
            _v = str(_mem_vid(request) or "")
            if _v:
                ident = "v:" + _v
        except Exception:  # noqa: BLE001
            ident = ""
    try:
        addr = str(_client_ip(request) or "")
    except Exception:  # noqa: BLE001
        addr = ""
    if not ident:
        ident = "ip:" + addr if addr else "?"
    return ident, addr


_ROUTE_REFUSED = {}


def _route_refuse_note(key: str, reason: str) -> None:
    """One line per route per reason, so a CGNAT refusal and an attack never look the same."""
    try:
        k = (key, reason.split(" ")[0])
        if k in _ROUTE_REFUSED:
            return
        if len(_ROUTE_REFUSED) < 500:
            _ROUTE_REFUSED[k] = 1
        logging.getLogger("omega.rl").info(
            "route refused: %s reason=%s", key, reason)
    except Exception:  # noqa: BLE001 - reporting never changes the answer
        pass


def _route_limit_ok(key: str, limit: int, ident: str, addr: str) -> str:
    """Per-identity, per-route, per-minute, with a coarse per-address ceiling above it.

    A limiter that errors never blocks a request: the failure mode of this door must be "serve".
    An exempt route (limit 0) is decided before anything is counted: /health and /ready must not
    be refusable by a ceiling or by a mint cap, whatever a caller's identity looks like.
    """
    if not limit:
        return ""
    try:
        now = _time.time()
        _m, _p = str(key or "").split(" ", 1)
        # A page or an asset a person can land on directly has no cookie yet by definition, so a
        # GET outside the in-page API is a first visit. API GETs are called by a page that already
        # has the cookie, and /selftest carries its own harness key.
        _first = (_p in _ROUTE_FIRST_VISIT
                  or _p.startswith("/api/auth/")
                  or _p in _FIRST_VISIT_POSTS
                  or (_m in ("GET", "HEAD")
                      and not _p.startswith(("/api/", "/v1/", "/selftest"))))
        if addr and not _first:
            slot = _ROUTE_ADDR.get(addr)
            if not slot or now - slot[0] >= 60:
                _ROUTE_ADDR[addr] = (now, 1)
            elif slot[1] >= _ROUTE_ADDR_MAX:
                return "address %d/%d" % (slot[1], _ROUTE_ADDR_MAX)
            else:
                _ROUTE_ADDR[addr] = (slot[0], slot[1] + 1)
            ids = _ROUTE_ADDR_IDS.get(addr)
            if not ids or now - ids[0] >= 60:
                _ROUTE_ADDR_IDS[addr] = (now, {ident})
            elif ident not in ids[1]:
                if len(ids[1]) >= _ROUTE_ID_MAX:
                    return "mint %d/%d" % (len(ids[1]), _ROUTE_ID_MAX)
                ids[1].add(ident)
        if len(_ROUTE_ADDR) > 20000:
            _ROUTE_ADDR.clear()
            _ROUTE_ADDR_IDS.clear()
        bucket = _ROUTE_HITS.setdefault(key, {})
        if len(bucket) > 4000:
            bucket.clear()
        stamp = bucket.get(ident)
        if not stamp or now - stamp[0] >= 60:
            bucket[ident] = (now, 1)
            return ""
        if stamp[1] >= limit:
            return "identity %d/%d" % (stamp[1], limit)
        bucket[ident] = (stamp[0], stamp[1] + 1)
        return ""
    except Exception:  # noqa: BLE001 - a limiter that errors must never block a real request
        return ""
'''.replace("__ROUTE_TABLE__", table)

    # insert right after the _PUBLIC_PREFIX assignment, located by AST line offsets
    end_line = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "_PUBLIC_PREFIX":
                    end_line = node.end_lineno
    if not end_line:
        print("omega/api.py: _PUBLIC_PREFIX anchor not found")
        return 1
    lines = src.splitlines(keepends=True)
    src = "".join(lines[:end_line]) + block + "\n" + "".join(lines[end_line:])

    # default deny + declaration-driven login gate
    old_gate = '''    if not _is_public_path(request.url.path):
        try:'''
    new_gate = '''    _decl = _route_declaration(request.method, str(request.url.path or ""))
    if _decl is None:
        # 3.5.461: nobody declared this path, so it is not served. Logged once per path so a
        # missing declaration is visible without letting a stranger fill the log.
        try:
            _p = str(request.url.path or "")[:120]
            if _p not in _ROUTE_UNDECLARED and len(_ROUTE_UNDECLARED) < 200:
                _ROUTE_UNDECLARED[_p] = 1
                logging.getLogger("omega.rl").warning(
                    "route undeclared, refused: %s %s", request.method, _p)
        except Exception:  # noqa: BLE001 - reporting never changes the answer
            pass
        return JSONResponse({"error": "not_found"}, status_code=404,
                            headers={"cache-control": "no-store"})
    try:
        _who, _addr = _route_who(request)
        _why = _route_limit_ok("%s %s" % (request.method, request.url.path), _decl[1],
                               _who, _addr)
        if _why:
            _route_refuse_note("%s %s" % (request.method, request.url.path), _why)
            return JSONResponse({"error": "too_many_requests", "retry_after": 60},
                                status_code=429, headers={"cache-control": "no-store",
                                                          "retry-after": "60"})
    except Exception:  # noqa: BLE001 - a limiter that errors must never block a real request
        _guard_err("middleware:route_limit")
    if _decl[0] != "public":
        try:'''
    if src.count(old_gate) != 1:
        print("omega/api.py: login gate anchor matched %d, expected 1" % src.count(old_gate))
        return 1
    src = src.replace(old_gate, new_gate)

    m = re.search(r'^VERSION = "3\.5\.[0-9]+"', src, re.M)
    if not m:
        print("no VERSION line")
        return 1
    src = src[:m.start()] + 'VERSION = "3.5.463"' + src[m.end():]

    src = src.rstrip("\n") + "\n" + HEAD_BLOCK + "\n"
    open(API, "w", encoding="utf-8").write(src)
    print("applied: %d route declarations, default deny, per-route limit, VERSION 3.5.463" % len(rows))
    print("omega/api.py md5 %s bytes %d" % (hashlib.md5(src.encode("utf-8")).hexdigest(),
                                            len(src.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
