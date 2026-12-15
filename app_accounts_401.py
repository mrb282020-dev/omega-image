"""3.5.401: an OMEGA account outside the site, and the character saved against it.

Omar's decision (14 Dec 22:07): the 3D app must require an OMEGA account before a visitor
can use it, and the character, name and look must live on the server against that account
rather than in the phone's storage.

This patch adds, and changes nothing else:

  * GET /auth/google?app=1&origin=<app> - the same Google sign-in, told to come back to the
    app's origin with a one-time code instead of setting a session cookie on this host.
  * POST /api/auth/exchange - the app or its Worker swaps that code for a short-lived access
    token and a refresh token. No client secret is involved anywhere but here.
  * POST /api/auth/refresh - rotate; a reused refresh token kills its whole family.
  * POST /api/auth/revoke  - kill the presented token (and its family).
  * Bearer tokens are a second way to say "this is my account" on the API, next to the
    session cookie, so every existing route treats a token holder as that user.
  * GET/PUT /api/avatar - the character, keyed to the account (sub). Server wins.
  * CORS for the app's origin on those routes only, credentials off.
  * GET /api/auth/app - build marker, so a deploy can be proved from outside.

Rules kept: the Google console is untouched (the callback stays on this host), no new paid
service (tokens live in the same Neon store the accounts already use), no secret reaches the
app's bundle or its public Worker source, tokens are hashed at rest, short lived, and useless
once revoked.

The patch refuses to build if an anchor is missing rather than no-opping.
"""
import ast
import os
import sys

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

CHECKS = []


def sub(old, new, label, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %r matched %d times, expected %d - refusing to build"
                         % (label, n, count))
    s = s.replace(old, new, count)
    CHECKS.append(label)


# --- 1. Bearer is an identity, not a separate door ---------------------------
sub(
    'def _read_session(request: Request) -> dict:\n'
    '    # 3.5.000: the signing key comes from _session_secret(), not from the Google config, so\n',
    'def _read_session(request: Request) -> dict:\n'
    '    # 3.5.401: an account\'s own app holds a Bearer token instead of a cookie. A valid\n'
    '    # token is the same identity a session cookie carries, so every route that asks\n'
    '    # "who is this" answers the same way for both. An empty answer falls through to the\n'
    '    # cookie path unchanged, so a browser is never worse off than it was.\n'
    '    try:\n'
    '        _bsess = _api_bearer_session(request)\n'
    '    except Exception:  # noqa: BLE001 - an unreadable token is "not signed in"\n'
    '        _bsess = {}\n'
    '    if _bsess:\n'
    '        return _bsess\n'
    '    # 3.5.000: the signing key comes from _session_secret(), not from the Google config, so\n',
    "read_session bearer",
)

# --- 2. the app's door on the Google flow ------------------------------------
sub(
    'def auth_google(request: Request, connect: str = "", next: str = ""):',
    'def auth_google(request: Request, connect: str = "", next: str = "",\n'
    '                app: str = "", origin: str = ""):',
    "auth_google signature",
)

sub(
    '    elif _connect:\n'
    '        resp.set_cookie(NEXT_COOKIE, "1", max_age=600, httponly=True, samesite="lax", secure=True)\n'
    '    return resp\n',
    '    elif _connect:\n'
    '        resp.set_cookie(NEXT_COOKIE, "1", max_age=600, httponly=True, samesite="lax", secure=True)\n'
    '    # 3.5.401: ?app=1 (or ?origin=<app>) is the same sign-in with a different way home.\n'
    '    # The origin must be on the allowlist; an origin that is not is refused here, not\n'
    '    # silently treated as the site. The cookie remembers the destination across Google.\n'
    '    if str(app or "").strip() or str(origin or "").strip():\n'
    '        _app_org = _api_return_target(origin)\n'
    '        if not _app_org:\n'
    '            logging.getLogger("omega.auth").warning("app sign-in refused: origin not allowed")\n'
    '            return PlainTextResponse("app origin not allowed", status_code=400)\n'
    '        resp.set_cookie(APP_COOKIE, _app_org, max_age=600, httponly=True,\n'
    '                        samesite="lax", secure=True)\n'
    '    return resp\n',
    "auth_google app cookie",
)

sub(
    '    resp = RedirectResponse(_next, status_code=302)\n'
    '    resp.set_cookie(SESSION_COOKIE, _make_session(cfg, user), max_age=SESSION_SECONDS,\n'
    '                    httponly=True, samesite="lax", secure=True)\n'
    '    resp.delete_cookie(STATE_COOKIE)\n'
    '    resp.delete_cookie(NEXT_COOKIE)\n'
    '    return resp\n',
    '    # 3.5.401: a sign-in that started from the app ends at the app, with a one-time code\n'
    '    # in the fragment (a fragment never reaches a server or a referrer). No session cookie\n'
    '    # is set here for that flow: the app keeps a token, not a cookie.\n'
    '    _app_org = _api_return_target(request.cookies.get(APP_COOKIE) or "")\n'
    '    if _app_org:\n'
    '        try:\n'
    '            _ident = {"sub": user["sub"], "email": user["email"],\n'
    '                      "name": user.get("name") or "", "picture": user.get("picture") or "",\n'
    '                      "kind": "google",\n'
    '                      "ev": bool(info.get("email_verified", True))}\n'
    '            _code = _api_store().token_issue("code", _ident, _API_CODE_TTL, origin=_app_org)\n'
    '        except Exception as exc:  # noqa: BLE001 - no code, no silent success\n'
    '            logging.getLogger("omega.auth").warning("app code issue failed: %r", exc)\n'
    '            return RedirectResponse("/?auth=error", status_code=302)\n'
    '        logging.getLogger("omega.auth").info(\n'
    '            "app sign-in code issued for %s*** (ttl %ds)", user["email"][:2], _API_CODE_TTL)\n'
    '        resp = RedirectResponse(\n'
    '            _api_target_url(_app_org, "omega_code=" + urllib.parse.quote(_code, safe="")),\n'
    '            status_code=302,\n'
    '            headers={"cache-control": "no-store",\n'
    '                     "referrer-policy": "no-referrer"})\n'
    '        resp.delete_cookie(STATE_COOKIE)\n'
    '        resp.delete_cookie(APP_COOKIE)\n'
    '        resp.delete_cookie(NEXT_COOKIE)\n'
    '        return resp\n'
    '    resp = RedirectResponse(_next, status_code=302)\n'
    '    resp.set_cookie(SESSION_COOKIE, _make_session(cfg, user), max_age=SESSION_SECONDS,\n'
    '                    httponly=True, samesite="lax", secure=True)\n'
    '    resp.delete_cookie(STATE_COOKIE)\n'
    '    resp.delete_cookie(NEXT_COOKIE)\n'
    '    return resp\n',
    "callback app code",
)

# --- 3. the origin gate learns the app's origin, on our routes only ----------
sub(
    '        if _o:\n'
    '            if _o.lower() == "null" or not _om_host_ok(_o):\n'
    '                return JSONResponse({"ok": False, "error": "bad_origin"}, status_code=403)\n',
    '        if _o:\n'
    '            if _o.lower() == "null" or (not _om_host_ok(_o)\n'
    '                                        and not _api_origin_exempt(request, _o)):\n'
    '                return JSONResponse({"ok": False, "error": "bad_origin"}, status_code=403)\n',
    "origin gate exemption",
)

# --- 3b. a failed app sign-in comes back to the app, never to the site's home page
sub(
    '\n        return RedirectResponse("/?auth=off", status_code=302)\n',
    '\n        return _api_app_fail(request, "/?auth=off")\n',
    "callback failure off",
)
sub(
    '\n        return RedirectResponse("/?auth=state", status_code=302)\n',
    '\n        return _api_app_fail(request, "/?auth=state")\n',
    "callback failure state",
)
sub(
    '\n        return RedirectResponse("/?auth=error", status_code=302)\n',
    '\n        return _api_app_fail(request, "/?auth=error")\n',
    "callback failure error",
    count=2,
)

BLOCK = r'''

# =============================================================================
# 3.5.401 (Main, 14 Dec 22:09): an OMEGA account outside the site.
#
# Omar's decision: the 3D app needs an OMEGA account before a visitor can use it, and the
# character, name and look belong to the account on the server, not to the phone.
#
# Shape, agreed with the app's agent before either side was built:
#   app -> this host's /auth/google?app=1 -> Google -> this host's callback -> app origin
#   with #omega_code=... ; the app (or its Worker) posts that code to /api/auth/exchange and
#   gets a Bearer access token plus a refresh token; GET/PUT /api/avatar take that token.
#
# One identity, three doors: a Google session, an email session and a Bearer token all
# resolve to the same session dict, so sub/email/kind/ev/pv mean the same thing everywhere
# and an account made anywhere is the same account everywhere.
#
# Nothing here holds a secret the app can see. The code is the only credential that crosses
# to the app, it lives 2 minutes, it is single use, and it is bound to the origin it was
# issued to.
# =============================================================================

_API_APP_ORIGINS_DEFAULT = ("https://omega-avatar.omar-services-eg.workers.dev",)
# The APK cannot run the sign-in in its own WebView (Google blocks embedded webviews with
# 403 disallowed_useragent), so it opens a Custom Tab, and an https redirect back would land
# in that tab's storage with the session stranded there. A custom scheme brings the code back
# into the app instead. It is not an OAuth redirect_uri and Google never sees it: the only
# redirect Google knows is this host's callback.
_API_NATIVE_TARGETS = ("omegaavatar://auth",)
APP_COOKIE = "omega_oauth_app"
_API_AUTH_BUILD = "3.5.401"
_API_ACCESS_TTL = 3600
_API_REFRESH_TTL = 30 * 24 * 3600
_API_CODE_TTL = 120
_API_AVATAR_MAX = 32 * 1024
_API_REFRESH_GRACE = 15
_API_PROFILE_MAX_STR = 200
_API_PROFILE_KEYS = frozenset({
    "name", "look", "look_id", "character", "face", "id", "body", "skin", "skin_tone", "hair",
    "hair_color",
    "hair_style", "eyes", "eye_color", "brow", "brows", "eyebrows", "nose", "mouth",
    "lips", "beard", "face", "head", "outfit", "clothes", "shirt", "top", "pants",
    "trousers", "shoes", "hat", "glasses", "accessory", "accessories", "colors",
    "colour", "color", "scale", "height", "weight", "voice", "voice_id", "style",
    "mood", "gender", "sex", "age", "pose", "animation", "idle", "background",
    "theme", "meta", "schema", "version", "v"})
_API_TOKEN_PREFIX = {"code": "omc_", "access": "oma_", "refresh": "omr_"}
_API_SESSION_CACHE = {}
_API_RL = {}
_API_STORE = {"obj": None, "warned": False}
_API_CORS_PATHS = ("/api/auth/exchange", "/api/auth/refresh", "/api/auth/revoke")


class _ApiUnavailable(Exception):
    """The token or avatar store did not answer. The route says so; it never guesses."""


def _api_app_origins() -> tuple:
    """The origins allowed to hold a token. OMEGA_APP_ORIGINS overrides the default list;
    "off" turns the whole app door off, which is the safe answer if the list is ever wrong."""
    raw = (os.environ.get("OMEGA_APP_ORIGINS") or "").strip()
    if not raw:
        return _API_APP_ORIGINS_DEFAULT
    if raw.lower() in ("off", "none", "0", "false"):
        return ()
    out = []
    for part in raw.split(","):
        item = part.strip().rstrip("/")
        if not item:
            continue
        try:
            u = urllib.parse.urlsplit(item)
        except Exception:  # noqa: BLE001 - an unreadable entry is not an origin
            continue
        if u.scheme not in ("https", "http") or not u.netloc:
            continue
        out.append((u.scheme + "://" + u.netloc).lower())
    return tuple(out) or _API_APP_ORIGINS_DEFAULT


def _api_app_origin(raw) -> str:
    """The normalised origin when it is allowed, else "". Exact match only: no prefixes,
    no suffixes, no wildcards, because a wildcard here would hand every site a token."""
    # A cookie value that contains a colon is sent back quoted by some clients, so the
    # quotes are stripped here rather than turning a good origin into an unknown one.
    org = str(raw or "").strip().strip('"').strip().rstrip("/").lower()
    if not org:
        return ""
    allow = _api_app_origins()
    if not allow:
        return ""
    return org if org in allow else ""


def _api_return_target(raw) -> str:
    """Where the app asked to be sent back: an allowed https origin, or the app's own scheme.

    Exact match only, and only against values this server already knows. Nothing free-form
    ever becomes a destination: that is what keeps the OAuth callback from being an open
    redirect.
    """
    val = str(raw or "").strip().strip('"').strip().rstrip("/").lower()
    if not val:
        return ""
    for native in _API_NATIVE_TARGETS:
        if val == native.rstrip("/"):
            return native
    return _api_app_origin(val)


def _api_target_url(target: str, fragment: str) -> str:
    """The redirect for a return target. A scheme carries the fragment directly; a web
    origin gets the fragment on its root, which is where the app's handler lives."""
    target = str(target or "").rstrip("/")
    if "://" in target and not target.startswith(("http://", "https://")):
        return target + "#" + fragment
    return target + "/#" + fragment


def _api_claimed_origin(request) -> str:
    """Which origin this request says it is, checked against the allowlist.

    A browser sends Origin by itself. A Worker calling us server-side sends nothing it did
    not choose to send, so it sends X-Omega-App-Origin. Either way the answer has to be one
    of ours: an empty answer, or one that is not on the list, is not a pass.
    """
    for header in ("origin", "x-omega-app-origin"):
        raw = str(request.headers.get(header) or "").strip()
        if raw:
            return _api_return_target(raw)
    return ""


def _api_token_hash(raw: str) -> str:
    return hashlib.sha256(str(raw).encode("utf-8")).hexdigest()


# --- the store ---------------------------------------------------------------
# Neon Postgres through _neon_sql, with an in-process twin for tests and for a boot with no
# DATABASE_URL. Same arrangement the account store already uses, so a redeploy does not
# erase a character and a test needs no database.
_API_DDL = (
    "CREATE TABLE IF NOT EXISTS omega_api_tokens ("
    " id text PRIMARY KEY, kind text NOT NULL, token_hash text NOT NULL UNIQUE,"
    " sub text NOT NULL, ident jsonb NOT NULL, family text, origin text,"
    " expires_at timestamptz NOT NULL, used_at timestamptz, revoked_at timestamptz,"
    " created_at timestamptz NOT NULL DEFAULT now())",
    "CREATE INDEX IF NOT EXISTS omega_api_tokens_sub ON omega_api_tokens (sub, kind)",
    "CREATE INDEX IF NOT EXISTS omega_api_tokens_family ON omega_api_tokens (family)",
    "CREATE TABLE IF NOT EXISTS omega_avatar ("
    " sub text PRIMARY KEY, profile jsonb NOT NULL, rev integer NOT NULL DEFAULT 1,"
    " updated_at timestamptz NOT NULL DEFAULT now())",
)


class _MemApiStore:
    kind = "memory"

    def __init__(self):
        self.tokens = {}
        self.avatars = {}
        self.lock = threading.Lock()

    def init(self) -> bool:
        return True

    def token_put(self, row: dict) -> None:
        with self.lock:
            self.tokens[row["token_hash"]] = dict(row)

    def token_issue(self, kind: str, ident: dict, ttl: int, origin: str = "", family: str = ""):
        raw = _API_TOKEN_PREFIX[kind] + secrets.token_urlsafe(32)
        now = _time.time()
        self.token_put({"id": "at_" + secrets.token_hex(8), "kind": kind,
                        "token_hash": _api_token_hash(raw),
                        "sub": str(ident.get("sub") or ""), "ident": dict(ident),
                        "family": family or "", "origin": origin or "",
                        "expires_at": now + float(ttl), "used_at": None,
                        "revoked_at": None, "created_at": now})
        return raw

    def token_get(self, kind: str, token_hash: str):
        with self.lock:
            row = self.tokens.get(token_hash)
            if not row or row["kind"] != kind:
                return None
            now = _time.time()
            out = dict(row)
            out["used"] = bool(row.get("used_at"))
            out["revoked"] = bool(row.get("revoked_at"))
            out["expired"] = float(row.get("expires_at") or 0) <= now
            out["secs_left"] = max(0.0, float(row.get("expires_at") or 0) - now)
            return out

    def token_consume(self, kind: str, token_hash: str):
        with self.lock:
            row = self.tokens.get(token_hash)
            now = _time.time()
            if (not row or row["kind"] != kind or row.get("used_at")
                    or row.get("revoked_at")
                    or float(row.get("expires_at") or 0) <= now):
                return None
            row["used_at"] = now
            return dict(row)

    def refresh_spend(self, token_hash: str, grace: int) -> dict:
        """Spend a refresh token and say which case this is, in one step under the lock.

        fresh - not spent before, the normal rotation.
        grace - spent seconds ago, which is a second tab or a request that raced the first;
                it is not theft and must not log anyone out.
        reuse - spent longer ago than the grace window. That is a replay, and the caller
                revokes the family.
        dead  - unknown, revoked or expired.
        """
        with self.lock:
            row = self.tokens.get(token_hash)
            now = _time.time()
            if not row or row["kind"] != "refresh":
                return {"status": "dead"}
            if row.get("revoked_at") or float(row.get("expires_at") or 0) <= now:
                return {"status": "dead"}
            used = row.get("used_at")
            if used is None or (now - float(used)) <= float(grace):
                first = used is None
                row["used_at"] = now
                return {"status": "fresh" if first else "grace",
                        "ident": dict(row["ident"]), "family": row.get("family") or ""}
            return {"status": "reuse", "family": row.get("family") or ""}

    def token_revoke(self, token_hash: str) -> bool:
        with self.lock:
            row = self.tokens.get(token_hash)
            if not row:
                return False
            row["revoked_at"] = row.get("revoked_at") or _time.time()
            return True

    def family_revoke(self, family: str) -> int:
        if not family:
            return 0
        n = 0
        with self.lock:
            for row in self.tokens.values():
                if row.get("family") == family and not row.get("revoked_at"):
                    row["revoked_at"] = _time.time()
                    n += 1
        return n

    def sub_revoke(self, sub: str, kind: str = "") -> int:
        n = 0
        with self.lock:
            for row in self.tokens.values():
                if (row.get("sub") == sub and (not kind or row.get("kind") == kind)
                        and not row.get("revoked_at")):
                    row["revoked_at"] = _time.time()
                    n += 1
        return n

    def avatar_get(self, sub: str):
        with self.lock:
            row = self.avatars.get(sub)
            return dict(row) if row else None

    def avatar_put(self, sub: str, profile: dict):
        with self.lock:
            old = self.avatars.get(sub) or {"rev": 0}
            row = {"sub": sub, "profile": dict(profile),
                   "rev": int(old.get("rev") or 0) + 1, "updated_at": _time.time()}
            self.avatars[sub] = row
            return dict(row)


class _PgApiStore:
    kind = "postgres"

    def init(self) -> bool:
        for ddl in _API_DDL:
            if _neon_sql(ddl) is None:
                raise _ApiUnavailable("ddl")
        return True

    @staticmethod
    def _rows(reply):
        if reply is None:
            raise _ApiUnavailable("query")
        return list(reply.get("rows") or [])

    @staticmethod
    def _ident(raw):
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except Exception:  # noqa: BLE001 - an unreadable identity is no identity
                return {}
        return raw if isinstance(raw, dict) else {}

    def token_put(self, row: dict) -> None:
        self._rows(_neon_sql(
            "INSERT INTO omega_api_tokens (id, kind, token_hash, sub, ident, family, origin,"
            " expires_at) VALUES ($1::text,$2::text,$3::text,$4::text,$5::jsonb,$6::text,"
            "$7::text, now() + ($8::int * interval '1 second')) RETURNING id",
            [row["id"], row["kind"], row["token_hash"], row["sub"],
             json.dumps(row["ident"], ensure_ascii=False), row.get("family") or "",
             row.get("origin") or "", int(row["ttl"])]))

    def token_issue(self, kind: str, ident: dict, ttl: int, origin: str = "", family: str = ""):
        raw = _API_TOKEN_PREFIX[kind] + secrets.token_urlsafe(32)
        self.token_put({"id": "at_" + secrets.token_hex(8), "kind": kind,
                        "token_hash": _api_token_hash(raw),
                        "sub": str(ident.get("sub") or ""), "ident": dict(ident),
                        "family": family or "", "origin": origin or "", "ttl": int(ttl)})
        return raw

    def token_get(self, kind: str, token_hash: str):
        rows = self._rows(_neon_sql(
            "SELECT kind, sub, ident, family, origin,"
            " (used_at IS NOT NULL) AS used, (revoked_at IS NOT NULL) AS revoked,"
            " (expires_at <= now()) AS expired,"
            " EXTRACT(EPOCH FROM (expires_at - now())) AS secs_left"
            " FROM omega_api_tokens WHERE token_hash = $1::text AND kind = $2::text",
            [token_hash, kind]))
        if not rows:
            return None
        row = dict(rows[0])
        row["ident"] = self._ident(row.get("ident"))
        try:
            row["secs_left"] = float(row.get("secs_left") or 0)
        except Exception:  # noqa: BLE001
            row["secs_left"] = 0.0
        return row

    def token_consume(self, kind: str, token_hash: str):
        rows = self._rows(_neon_sql(
            "UPDATE omega_api_tokens SET used_at = now() WHERE token_hash = $1::text"
            " AND kind = $2::text AND used_at IS NULL AND revoked_at IS NULL"
            " AND expires_at > now() RETURNING sub, ident, family, origin",
            [token_hash, kind]))
        if not rows:
            return None
        row = dict(rows[0])
        row["ident"] = self._ident(row.get("ident"))
        return row

    def refresh_spend(self, token_hash: str, grace: int) -> dict:
        """The claim and the decision in one statement, so two callers cannot both read
        "not used yet" and one of them lose the race. The UPDATE is the arbiter: it matches
        only while the token is unspent or was spent inside the grace window, and it says
        which. A caller that matched nothing asks a second question, and only then: was this
        a replay (revoke the family) or a dead token (just refuse)."""
        rows = self._rows(_neon_sql(
            "WITH cur AS (SELECT id, used_at, ident, family FROM omega_api_tokens"
            " WHERE token_hash = $1::text AND kind = 'refresh')"
            " UPDATE omega_api_tokens t SET used_at = now() FROM cur"
            " WHERE t.id = cur.id AND t.revoked_at IS NULL AND t.expires_at > now()"
            " AND (cur.used_at IS NULL"
            "      OR cur.used_at > now() - ($2::int * interval '1 second'))"
            " RETURNING t.ident, t.family, (cur.used_at IS NULL) AS first_use",
            [token_hash, int(grace)]))
        if rows:
            row = dict(rows[0])
            return {"status": "fresh" if row.get("first_use") else "grace",
                    "ident": self._ident(row.get("ident")),
                    "family": str(row.get("family") or "")}
        seen = self._rows(_neon_sql(
            "SELECT family, (used_at IS NULL) AS unused,"
            " (revoked_at IS NOT NULL) AS revoked, (expires_at <= now()) AS expired"
            " FROM omega_api_tokens WHERE token_hash = $1::text AND kind = 'refresh'",
            [token_hash]))
        if not seen:
            return {"status": "dead"}
        row = dict(seen[0])
        if row.get("unused") or row.get("revoked") or row.get("expired"):
            return {"status": "dead"}
        return {"status": "reuse", "family": str(row.get("family") or "")}

    def token_revoke(self, token_hash: str) -> bool:
        rows = self._rows(_neon_sql(
            "UPDATE omega_api_tokens SET revoked_at = now() WHERE token_hash = $1::text"
            " AND revoked_at IS NULL RETURNING id", [token_hash]))
        return bool(rows)

    def family_revoke(self, family: str) -> int:
        if not family:
            return 0
        rows = self._rows(_neon_sql(
            "UPDATE omega_api_tokens SET revoked_at = now() WHERE family = $1::text"
            " AND revoked_at IS NULL RETURNING id", [family]))
        return len(rows)

    def sub_revoke(self, sub: str, kind: str = "") -> int:
        rows = self._rows(_neon_sql(
            "UPDATE omega_api_tokens SET revoked_at = now() WHERE sub = $1::text"
            " AND ($2::text = '' OR kind = $2::text) AND revoked_at IS NULL RETURNING id",
            [sub, kind or ""]))
        return len(rows)

    def avatar_get(self, sub: str):
        rows = self._rows(_neon_sql(
            "SELECT profile, rev, updated_at FROM omega_avatar WHERE sub = $1::text", [sub]))
        if not rows:
            return None
        row = dict(rows[0])
        prof = row.get("profile")
        if isinstance(prof, str):
            try:
                prof = json.loads(prof)
            except Exception:  # noqa: BLE001 - an unreadable row is an empty character
                prof = None
        row["profile"] = prof if isinstance(prof, dict) else None
        return row

    def avatar_put(self, sub: str, profile: dict):
        rows = self._rows(_neon_sql(
            "INSERT INTO omega_avatar (sub, profile, rev, updated_at)"
            " VALUES ($1::text, $2::jsonb, 1, now())"
            " ON CONFLICT (sub) DO UPDATE SET profile = EXCLUDED.profile,"
            " rev = omega_avatar.rev + 1, updated_at = now()"
            " RETURNING profile, rev, updated_at",
            [sub, json.dumps(profile, ensure_ascii=False)]))
        if not rows:
            raise _ApiUnavailable("avatar_put")
        return dict(rows[0])


def _api_store():
    """The token and avatar store, chosen once per process.

    A store that just failed is not retried on every request: a broken DSN would otherwise
    add its whole timeout to each call. Sixty seconds later it tries again.
    """
    if _API_STORE["obj"] is not None:
        return _API_STORE["obj"]
    now = _time.time()
    if _API_STORE.get("failed_at") and now - float(_API_STORE["failed_at"]) < 60:
        raise _ApiUnavailable("recent_failure")
    dsn = (os.environ.get("DATABASE_URL") or "").strip()
    if not dsn or (os.environ.get("OMEGA_AUTH_STORE") or "").strip().lower() == "memory":
        if not _API_STORE["warned"]:
            _API_STORE["warned"] = True
            logging.getLogger("omega.api_auth").warning(
                "app tokens and characters are in memory: they will not survive a restart")
        store = _MemApiStore()
        store.init()
        _API_STORE["obj"] = store
        _API_STORE["failed_at"] = 0
        return store
    try:
        store = _PgApiStore()
        store.init()
    except Exception:
        _API_STORE["failed_at"] = now
        raise
    _API_STORE["obj"] = store
    _API_STORE["failed_at"] = 0
    return store


def _api_store_reset() -> None:
    """Tests only."""
    _API_STORE["obj"] = None
    _API_STORE["warned"] = False
    _API_SESSION_CACHE.clear()


# --- tokens ------------------------------------------------------------------

def _api_bearer_raw(request) -> str:
    h = str(request.headers.get("authorization") or "").strip()
    if not h:
        return ""
    parts = h.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return ""
    tok = parts[1].strip()
    return tok if tok.startswith(_API_TOKEN_PREFIX["access"]) else ""


def _api_bearer_session(request) -> dict:
    """The session a Bearer token stands for, or {}.

    Cached for at most 15 seconds per token, so a turn that asks "who is this" five times
    costs one store read. Revoking clears the cache here at once; another process could
    honour the token for those few seconds, which is why it is also short lived.
    """
    raw = _api_bearer_raw(request)
    if not raw:
        return {}
    h = _api_token_hash(raw)
    now = _time.time()
    hit = _API_SESSION_CACHE.get(h)
    if hit and hit[1] > now:
        return dict(hit[0])
    try:
        row = _api_store().token_get("access", h)
    except Exception as exc:  # noqa: BLE001 - an unreadable store is not a signed-in caller
        _guard_err("api_bearer")
        logging.getLogger("omega.api_auth").warning("token read failed: %r", exc)
        return {}
    if not row or row.get("revoked") or row.get("expired") or row.get("used"):
        return {}
    ident = row.get("ident") or {}
    if not isinstance(ident, dict) or not str(ident.get("sub") or ""):
        return {}
    sess = dict(ident)
    sess["exp"] = int(now + 60)
    try:
        ttl = min(15.0, max(0.0, float(row.get("secs_left") or 0)))
    except Exception:  # noqa: BLE001
        ttl = 15.0
    if ttl > 0:
        if len(_API_SESSION_CACHE) > 4000:
            _API_SESSION_CACHE.clear()
        _API_SESSION_CACHE[h] = (dict(sess), now + ttl)
    return sess


def _api_issue_pair(store, ident: dict, family: str = "") -> dict:
    fam = family or ("fam_" + secrets.token_hex(8))
    access = store.token_issue("access", ident, _API_ACCESS_TTL, family=fam)
    refresh = store.token_issue("refresh", ident, _API_REFRESH_TTL, family=fam)
    return {"ok": True, "token_type": "Bearer", "access_token": access,
            "expires_in": _API_ACCESS_TTL, "refresh_token": refresh,
            "refresh_expires_in": _API_REFRESH_TTL,
            "user": {"sub": ident.get("sub"), "email": ident.get("email"),
                     "name": ident.get("name") or "", "picture": ident.get("picture") or ""}}


def _api_rate_ok_key(key, per_minute: int) -> bool:
    """One bucket per key. The key is a code, a token or a named global, never an address
    when something better exists: the app's traffic all arrives from Cloudflare's egress,
    so an address bucket is one bucket shared by every user, and one script could spend it
    and lock everyone out. Memory only: a restart clearing it is fine."""
    try:
        key = (str(key or "?"),)
    except Exception:  # noqa: BLE001
        key = ("?",)
    now = _time.time()
    hits = [t for t in _API_RL.get(key, []) if now - t < 60.0]
    if len(hits) >= per_minute:
        _API_RL[key] = hits
        return False
    hits.append(now)
    _API_RL[key] = hits
    if len(_API_RL) > 5000:
        _API_RL.clear()
    return True


def _api_rate_ok(request, kind: str, per_minute: int) -> bool:
    """A bucket per caller address, for the one route that has no better identity."""
    try:
        ip = _client_ip(request) or "?"
    except Exception:  # noqa: BLE001
        ip = "?"
    return _api_rate_ok_key(kind + ":ip:" + ip, per_minute)


def _api_origin_exempt(request, origin: str) -> bool:
    """The origin gate lets the app's own origin through, on the token routes only, and
    only when the request carries no session cookie. A cookie-bearing request from another
    origin stays refused, so this cannot become a cross-site write with someone's session."""
    try:
        path = str(request.url.path or "")
        if path not in _API_CORS_PATHS and not path.startswith("/api/avatar"):
            return False
        if str(request.cookies.get(SESSION_COOKIE) or ""):
            return False
        return bool(_api_app_origin(origin))
    except Exception:  # noqa: BLE001 - a doubt here keeps the refusal
        return False


def _api_cors_headers(origin: str) -> dict:
    return {
        "access-control-allow-origin": origin,
        "access-control-allow-methods": "GET, PUT, POST, OPTIONS",
        "access-control-allow-headers": "authorization, content-type",
        "access-control-max-age": "600",
        "cache-control": "no-store",
    }


def _api_vary_origin(resp) -> None:
    """Origin is part of what this response depends on, so a cache must not reuse one
    origin's answer for another. Appended, never replaced: the page headers already carry
    Cookie on some paths."""
    try:
        have = str(resp.headers.get("vary") or "").strip()
        if "origin" not in have.lower():
            resp.headers["vary"] = (have + ", Origin") if have else "Origin"
    except Exception:  # noqa: BLE001 - a cache header never fails a response
        pass


@app.middleware("http")
async def _api_cors_gate(request, call_next):
    """CORS for the app's origin on the token and avatar routes, and nowhere else.

    Credentials are off on purpose: the token travels in the Authorization header, so no
    cookie has to be shared across origins and nothing here depends on the browser's
    third-party cookie policy. A preflight from an origin that is not on the list gets 403,
    which is the honest answer, and no route is reachable from it in a browser.
    """
    path = str(request.url.path or "")
    if path not in _API_CORS_PATHS and not path.startswith("/api/avatar"):
        return await call_next(request)
    origin = _api_app_origin(request.headers.get("origin"))
    if request.method == "OPTIONS":
        if not origin:
            return Response(status_code=403, headers={"cache-control": "no-store",
                                                      "vary": "Origin"})
        head = _api_cors_headers(origin)
        head["vary"] = "Origin"
        return Response(status_code=204, headers=head)
    resp = await call_next(request)
    _api_vary_origin(resp)
    if origin:
        for key, val in _api_cors_headers(origin).items():
            resp.headers[key] = val
    return resp


def _api_app_fail(request, fallback: str):
    """Where a sign-in that started from the app goes when it fails.

    The app is a different page from this site: dropping its visitor on /?auth=state leaves
    him looking at OMEGA's home page with no way back, which is exactly the report we got.
    The destination is the origin we stored at request time, re-checked against the allowlist
    here - never a value from the callback's query string, or our own OAuth callback would be
    an open redirect.
    """
    org = _api_return_target(request.cookies.get(APP_COOKIE) or "")
    if not org:
        return RedirectResponse(fallback, status_code=302)
    resp = RedirectResponse(_api_target_url(org, "auth=failed"), status_code=302,
                            headers={"cache-control": "no-store",
                                     "referrer-policy": "no-referrer"})
    resp.delete_cookie(STATE_COOKIE)
    resp.delete_cookie(APP_COOKIE)
    resp.delete_cookie(NEXT_COOKIE)
    return resp


# --- the routes --------------------------------------------------------------

@app.get("/api/auth/app")
def api_auth_app(request: Request, probe: str = ""):
    """A build marker a stranger can read: whether this door exists on the running build,
    and whether its store is durable. Nothing else - not the origins, not the lifetimes,
    because a stranger has no use for either and a scanner does.

    ?probe=1 also times one trivial query, so "is the store fast enough" is a number taken
    from the live build instead of a theory. The plain call touches no store at all.
    """
    out = {"ok": True, "build": _API_AUTH_BUILD,
           "store": (os.environ.get("DATABASE_URL") or "").strip() != ""}
    if str(probe or "").strip().lower() in ("1", "true", "yes"):
        if not _api_rate_ok(request, "probe", 60):
            return _auth_json({"ok": False, "error": "too_many_requests"}, 429)
        t0 = _time.time()
        try:
            reply = _neon_sql("SELECT 1 AS one")
        except Exception:  # noqa: BLE001 - a probe that errors reports, never raises
            reply = None
        out["store_ok"] = reply is not None
        out["store_ms"] = int(round((_time.time() - t0) * 1000))
    return _auth_json(out)


@app.post("/api/auth/exchange")
async def api_auth_exchange(request: Request):
    """A one-time code becomes a token pair. The code is the only credential, it is single
    use, it lives two minutes, and it is bound to the origin it was issued to."""
    body = await _auth_body(request)
    code = str(body.get("code") or "").strip()
    if not code or not code.startswith(_API_TOKEN_PREFIX["code"]):
        return _auth_json({"ok": False, "error": "bad_code"}, 400)
    claimed = _api_claimed_origin(request)
    if not claimed:
        # The code is only ever delivered to the app's own origin, so a request that will
        # not say which origin it is has no business spending it. A Worker calling
        # server-side sends X-Omega-App-Origin; a browser sends Origin for free.
        return _auth_json({"ok": False, "error": "bad_origin"}, 403)
    if not _api_rate_ok_key("exchange:" + _api_token_hash(code)[:16], 10):
        return _auth_json({"ok": False, "error": "too_many_requests"}, 429)
    if not _api_rate_ok_key("exchange_all", 300):
        return _auth_json({"ok": False, "error": "too_many_requests"}, 429)
    try:
        store = _api_store()
        row = store.token_consume("code", _api_token_hash(code))
    except Exception as exc:  # noqa: BLE001 - no store, no token, and it says so
        _guard_err("api_exchange")
        logging.getLogger("omega.api_auth").warning("exchange store failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    if not row:
        return _auth_json({"ok": False, "error": "bad_code"}, 401)
    bound = _api_return_target(row.get("origin"))
    native = bound.startswith("omegaavatar://")
    if not bound or not (claimed == bound or (native and claimed in _api_app_origins())):
        # Spent, and refused: a code offered from somewhere it was not issued to is dead
        # either way, and burning it is the right answer rather than leaving it live.
        logging.getLogger("omega.api_auth").warning(
            "exchange refused: origin does not match the one the code was issued to")
        return _auth_json({"ok": False, "error": "bad_origin"}, 403)
    ident = row.get("ident") or {}
    if not isinstance(ident, dict) or not str(ident.get("sub") or ""):
        return _auth_json({"ok": False, "error": "bad_code"}, 401)
    try:
        out = _api_issue_pair(store, ident)
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_exchange_issue")
        logging.getLogger("omega.api_auth").warning("token issue failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    # The character rides back with the tokens: the app already waited through consent and
    # this one call, so a normal sign-in never needs a separate read to know what to draw.
    # It is read from the store every time. There is no cache here on purpose: a second
    # phone must never be handed the character from before a save it did not see, and the
    # store is the only thing that cannot be wrong about that. A read that fails here does
    # not fail the sign-in; the app falls back to GET.
    try:
        _sub = str(ident.get("sub") or "")
        _row = _api_store().avatar_get(_sub) if _sub else None
        out["profile"] = (_row or {}).get("profile") or None
        out["rev"] = int((_row or {}).get("rev") or 0)
    except Exception:  # noqa: BLE001 - no character is better than no sign-in
        _guard_err("api_exchange_avatar")
        out["profile"] = None
        out["rev"] = 0
    logging.getLogger("omega.api_auth").info(
        "app token issued for %s***", str(ident.get("email") or "")[:2])
    return _auth_json(out)


@app.post("/api/auth/refresh")
async def api_auth_refresh(request: Request):
    """Rotate. The old refresh token is spent in the same step, and a token that is offered
    a second time is treated as stolen: its whole family is revoked."""
    body = await _auth_body(request)
    raw = str(body.get("refresh_token") or "").strip()
    if not raw or not raw.startswith(_API_TOKEN_PREFIX["refresh"]):
        return _auth_json({"ok": False, "error": "bad_refresh"}, 400)
    h = _api_token_hash(raw)
    if not _api_rate_ok_key("refresh:" + h[:16], 20):
        return _auth_json({"ok": False, "error": "too_many_requests"}, 429)
    try:
        store = _api_store()
        res = store.refresh_spend(h, _API_REFRESH_GRACE)
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_refresh")
        logging.getLogger("omega.api_auth").warning("refresh store failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    st = str((res or {}).get("status") or "")
    if st == "reuse":
        try:
            store.family_revoke(str((res or {}).get("family") or ""))
        except Exception:  # noqa: BLE001 - a failed revoke is said out loud, not hidden
            _guard_err("api_refresh_revoke")
        logging.getLogger("omega.api_auth").warning(
            "refresh replay: family revoked, spent more than %ds ago", _API_REFRESH_GRACE)
        return _auth_json({"ok": False, "error": "bad_refresh"}, 401)
    if st not in ("fresh", "grace"):
        return _auth_json({"ok": False, "error": "bad_refresh"}, 401)
    if st == "grace":
        logging.getLogger("omega.api_auth").info(
            "refresh inside the %ds grace window: second tab or a lost race", _API_REFRESH_GRACE)
    ident = (res or {}).get("ident") or {}
    if not isinstance(ident, dict) or not str(ident.get("sub") or ""):
        return _auth_json({"ok": False, "error": "bad_refresh"}, 401)
    try:
        out = _api_issue_pair(store, ident, family=str((res or {}).get("family") or ""))
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_refresh_issue")
        logging.getLogger("omega.api_auth").warning("refresh issue failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    return _auth_json(out)


@app.post("/api/auth/revoke")
async def api_auth_revoke(request: Request):
    """Kill the token that was used to call this, and its family when a refresh token is
    given. After this the token is useless here: the cache entry is dropped in the same
    breath, and every other process stops honouring it within seconds."""
    body = await _auth_body(request)
    access = _api_bearer_raw(request)
    refresh = str(body.get("refresh_token") or "").strip()
    killed = 0
    try:
        store = _api_store()
        if access:
            h = _api_token_hash(access)
            if store.token_revoke(h):
                killed += 1
            _API_SESSION_CACHE.pop(h, None)
        if refresh and refresh.startswith(_API_TOKEN_PREFIX["refresh"]):
            h2 = _api_token_hash(refresh)
            row = store.token_get("refresh", h2)
            if row:
                killed += store.family_revoke(str(row.get("family") or "")) or 0
            if store.token_revoke(h2):
                killed += 1
        if body.get("all") and access:
            _row = store.token_get("access", _api_token_hash(access))
            _sub = str(((_row or {}).get("ident") or {}).get("sub") or "")
            if _sub:
                killed += store.sub_revoke(_sub)
                _API_SESSION_CACHE.clear()
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_revoke")
        logging.getLogger("omega.api_auth").warning("revoke failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    return _auth_json({"ok": True, "revoked": killed})


def _api_profile_value_ok(val) -> bool:
    """A scalar a character is made of. Not a picture, not a blob."""
    if val is None or isinstance(val, bool) or isinstance(val, (int, float)):
        return True
    if not isinstance(val, str):
        return False
    if len(val) > _API_PROFILE_MAX_STR:
        return False
    low = val.strip().lower()
    if low.startswith("data:") or "base64," in low or ";base64" in low:
        return False
    # A long run with no spaces, no slashes and no dots is an encoded blob, not a value.
    if len(val) > 80 and " " not in val and "/" not in val and "." not in val:
        return False
    return True


_API_FACE_MAX = 4096
_API_FACE_KEYS = ("grid", "skin", "hair")
_API_FACE_LEN = {"grid": 98, "skin": 3, "hair": 3}


def _api_face_number(val) -> bool:
    """A finite number, and not a boolean pretending to be one."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    try:
        num = float(val)
    except Exception:  # noqa: BLE001
        return False
    if num != num or num in (float("inf"), float("-inf")):
        return False
    return -10000.0 <= num <= 10000.0


def _api_face_problem(face) -> str:
    """The face is numbers, in a fixed shape, and nothing else.

    Two forms are accepted, because the client does not care which it sends:
      a bare list of 98 numbers, or an object {"grid": [98 numbers],
      "skin": [3 numbers], "hair": [3 numbers]}.
    A grid is a 7x7 displacement field: 49 cells of two numbers. Three ratios each for skin
    and hair. Nothing in it reconstructs a photograph, which is the point of the boundary:
    the profile carries numbers, never an image. Anything else - a string, a nested object, a
    wrong length, a value that is not finite - is refused by name.
    """
    if isinstance(face, list):
        if len(face) != _API_FACE_LEN["grid"]:
            return "face_wrong_length"
        for val in face:
            if not _api_face_number(val):
                return "face_value_not_allowed"
        return ""
    if not isinstance(face, dict):
        return "face_not_object"
    if not face:
        return "face_empty"
    for key in face:
        if key not in _API_FACE_KEYS:
            return "face_key_not_allowed"
    if "grid" not in face:
        return "face_without_grid"
    for key, want in _API_FACE_LEN.items():
        if key not in face:
            continue
        vals = face[key]
        if not isinstance(vals, list) or len(vals) != want:
            return "face_wrong_length"
        for val in vals:
            if not _api_face_number(val):
                return "face_value_not_allowed"
    try:
        blob = json.dumps(face, separators=(",", ":"))
    except Exception:  # noqa: BLE001
        return "face_not_json"
    if len(blob.encode("utf-8")) > _API_FACE_MAX:
        return "face_too_large"
    return ""


def _api_profile_problem(profile):
    """The character as the server will store it, or the reason it will not.

    A character is a small object of named choices: a look id, a name, a colour. It is not a
    place to keep a picture, so keys outside the list are refused and any value that looks
    like an encoded image is refused whatever key it hides under. The refusal names the key,
    so the app can fix it in one try instead of guessing at a 400.
    """
    if not isinstance(profile, dict):
        return "profile_not_object", ""
    if not profile:
        return "profile_empty", ""
    if len(profile) > 40:
        return "profile_too_many_keys", ""
    for key, val in profile.items():
        if not isinstance(key, str) or key not in _API_PROFILE_KEYS:
            return "profile_key_not_allowed", str(key)[:40]
        if key == "face":
            why = _api_face_problem(val)
            if why:
                return why, key
            continue
        if isinstance(val, dict):
            if len(val) > 20:
                return "profile_too_many_keys", key
            for k2, v2 in val.items():
                if not isinstance(k2, str) or len(k2) > 40:
                    return "profile_key_not_allowed", key
                if not _api_profile_value_ok(v2):
                    return "profile_value_not_allowed", key
        elif isinstance(val, list):
            if len(val) > 20:
                return "profile_too_many_values", key
            for item in val:
                if not _api_profile_value_ok(item):
                    return "profile_value_not_allowed", key
        elif not _api_profile_value_ok(val):
            return "profile_value_not_allowed", key
    try:
        blob = json.dumps(profile, ensure_ascii=False, separators=(",", ":"))
    except Exception:  # noqa: BLE001 - unserialisable is a refusal, not a 500
        return "profile_not_json", ""
    if len(blob.encode("utf-8")) > _API_AVATAR_MAX:
        return "profile_too_large", ""
    return "", ""


@app.get("/api/avatar")
def api_avatar_get(request: Request):
    """The character that belongs to this account. An account with none gets an empty
    profile, not an error, so a first visit and a returning one take the same path."""
    user = _read_session(request)
    if not user:
        return _auth_json({"error": "login_required", "login": "/login"}, 401)
    sub = str(user.get("sub") or "")
    if not sub:
        return _auth_json({"error": "login_required", "login": "/login"}, 401)
    try:
        row = _api_store().avatar_get(sub)
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_avatar_get")
        logging.getLogger("omega.api_auth").warning("avatar read failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    if not row:
        return _auth_json({"ok": True, "profile": None, "rev": 0, "updated_at": None})
    return _auth_json({"ok": True, "profile": row.get("profile") or {},
                       "rev": int(row.get("rev") or 0),
                       "updated_at": str(row.get("updated_at") or "")})


@app.put("/api/avatar")
async def api_avatar_put(request: Request):
    """Save the character against the account. The server is the record: whatever the
    device holds is replaced by this, and every other device reads it next time."""
    user = _read_session(request)
    if not user:
        return _auth_json({"error": "login_required", "login": "/login"}, 401)
    sub = str(user.get("sub") or "")
    if not sub:
        return _auth_json({"error": "login_required", "login": "/login"}, 401)
    body = await _auth_body(request)
    profile = body.get("profile") if isinstance(body.get("profile"), dict) else body
    why, bad_key = _api_profile_problem(profile)
    if why:
        out = {"ok": False, "error": why}
        if bad_key:
            out["key"] = bad_key
        return _auth_json(out, 400)
    try:
        row = _api_store().avatar_put(sub, profile)
    except Exception as exc:  # noqa: BLE001
        _guard_err("api_avatar_put")
        logging.getLogger("omega.api_auth").warning("avatar write failed: %r", exc)
        return _auth_json({"ok": False, "error": "store_unavailable"}, 503)
    return _auth_json({"ok": True, "profile": row.get("profile") or profile,
                       "rev": int(row.get("rev") or 0),
                       "updated_at": str(row.get("updated_at") or "")})
'''

# --- 4. write it, and refuse to write something that does not parse ----------
s = s.rstrip("\n") + "\n\n" + BLOCK.strip("\n") + "\n"

ver = (os.environ.get("OMEGA_PATCH_VERSION") or "").strip()
before = ""
for line in s.splitlines():
    if line.startswith('VERSION = "'):
        before = line.split('"')[1]
        break
if ver:
    old = 'VERSION = "%s"' % before
    if s.count(old) != 1:
        raise SystemExit("version anchor %r matched %d times - refusing to build"
                         % (old, s.count(old)))
    s = s.replace(old, 'VERSION = "%s"' % ver, 1)
    CHECKS.append("version %s -> %s" % (before, ver))

ast.parse(s)

need = ('_api_bearer_session(request)', '"/api/auth/exchange"', '"/api/auth/refresh"',
        '"/api/auth/revoke"', '"/api/avatar"', '_api_origin_exempt(request, _o)')
for frag in need:
    if frag not in s:
        raise SystemExit("post-check missing %r - refusing to build" % frag)

open(p, "w", encoding="utf-8").write(s)
print("3.5.401 applied on %s: %s" % (before or "?", ", ".join(CHECKS)))
print("api.py now %d lines, %d bytes" % (s.count("\n") + 1, len(s.encode("utf-8"))))
