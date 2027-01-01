# OMEGA AI

The source and the build for the site at <https://omega-ai-z5fx.onrender.com>.

This README describes the system that is running, at 3.5.571. It is not the v0.2 README that
used to sit in `/app` and describe a DuckDuckGo-backed SQLite assistant with a Telegram approval
queue; that program does not exist any more, and the file describing it is gone from the image.

## What the system is

One FastAPI application, served by uvicorn, in one file: `app/omega/api.py`, 65,487 lines,
3.86 MB, 1,613 functions of which 155 are `async`. The router, the HTML, the CSS and the
JavaScript are all inside that file as string constants. There is no `templates/` directory and
no `static/` directory, in the repo or in the image: the served tree is the Python tree.

- 276 routes, each with an access class (`public`, `session`, `owner`) in one table,
  `_ROUTE_DECL`. The middleware refuses any path that table does not name, so a route without a
  class is a 404, not an open door.
- Longest function: `_webchat_impl_inner`, 1,721 lines. Second: `_core_answer`, 931.
- 469 exceptions swallowed by `pass`/`continue`, 108 raw `urlopen` calls. `ci_guard.py` holds
  those two counts at their current number and fails the build on the next one; it does not ask
  for the existing ones to be rewritten.

Support modules in `app/omega/`: `providers.py` (model providers and the fallback pool),
`tools.py`, `web.py` (fetching and the SSRF guard), `llm.py`, `agent.py`, `runner.py`,
`sandbox.py`, `source_map.py` (which source answers which kind of question), `media_probe.py`,
`overlay_company.py` / `overlay_suite.py` (business product pages), `lw/` (LeakWatch, the secret
scanner), `adapters/whatsapp.py`, `memory.py`, `db.py`, `approvals.py`, `config.py`.
`app/omega/Cairo-Bold.ttf` is the Arabic font used when the app renders an image; `app/omega_kb.jsonl`
is the knowledge-base rows it reads at boot.

`app/omega_browser_worker.py` is the separate browser service. It imports `playwright`, which is
deliberately **not** installed in this image: that worker has its own image and its own Render
service (`Dockerfile.browser`).

Data lives in Neon Postgres (`DATABASE_URL`). With no `DATABASE_URL` the app starts and serves
public pages on in-process stores, which is what makes the tests below possible without a database.

## Build

```sh
docker build -t omega:local .
```

- `FROM python:3.12-slim`. No previous app image anywhere in the ancestry: from 3.5.541 to
  3.5.549 every build started `FROM` the image before it, copied the app over itself and
  inherited dependencies that existed nowhere in the repo. Five deploys died on that chain for
  reasons nothing in the repo could explain. 3.5.549 proved the flat base boots and serves.
- Dependencies: `pip install -r requirements.lock`. The lock is the exact package set of the
  image that is live, read one `*.dist-info` at a time from it, not a wish list. It has 62 pins
  and no apt packages: the live image's apt set is byte-for-byte `python:3.12-slim`'s own.
  `pytesseract` is in it, but the `tesseract` binary is not installed, so OCR through it fails
  today; `requirements.lock` says how to add it if that path should work.
- The app is copied to `/app` and imported from there. It is not installed as a package, and the
  old `omega-ai==0.2.0` artifact that used to sit in `site-packages` and shadow `/app/omega` is
  not part of this build.
- `HEALTHCHECK` polls `/health` on `$PORT` every 30s (45s start period).
- `WORKDIR /app`, `USER 10001`, `CMD uvicorn omega.api:app --host 0.0.0.0 --port $PORT` with one
  `--no-server-header`.
- No md5 of any file is pinned. The build compiles `api.py` and imports it, which is a real
  check; a hash of one file only tells you that file has not changed.

**The version lives in two places and they must agree**: the first line of the `Dockerfile`
(`# version 3.5.571`) is the image tag, and `VERSION` in `app/omega/api.py` is what the app
reports on `/health`. `verify.yml` fails if they disagree. The app reporting one version while
the tag says another cost an hour on 19 December and is not allowed again.

## Deploy

Push to `main` → `.github/workflows/build.yml` builds and pushes
`ghcr.io/mrb282020-dev/omega:<version>` → the Render service pulls that tag. A deploy is a tag
change, not a rebuild. The services, ids, health paths and the rollback steps are in
`DEPLOY_RUNBOOK.md`; the known limits are in `KNOWN-LIMITS.md`.

## Tests

```sh
docker build --target test -t omega:test .
docker run --rm omega:test
```

`.github/workflows/verify.yml` does this on any `build/**` branch, and before that it builds the
runtime image, starts it, and curls the pages a stranger gets. What the suite holds:

| test file | what it holds |
|---|---|
| `test_app.py` | the app imports, exposes an app, and `/health` reports the same version the module carries |
| `test_public_pages.py` | `/`, `/privacy`, `/terms`, `/privacy/en`, `/terms/en`, `/health`, `/ready` answer 200 to a signed-out visitor with no redirect, the English documents are the English documents, and `/vault` still bounces to `/login` |
| `test_route_table.py` | every access class is one the gate knows; the two English documents are public; every first-visit path is public; the set of routes that are decorated but not declared has not grown |
| `test_dependencies.py` | every third-party import in the tree is installed, and the one allowance (`playwright`, the browser service) is still the only one |
| `test_lock_matches_environment.py` | the installed environment is exactly `requirements.lock`, in both directions |

The `test_5xx.py` and gate scripts at the repo root are the per-version shape checks each build
ran: they assert exact strings from the version they were written for, they are history, and they
are not a suite. The suite is `tests/`.

## Configuration

Values live in the Render environment, never in this repo. Names, by area:

- **App**: `PORT`, `PUBLIC_BASE_URL`, `OMEGA_PUBLIC_URL`, `OMEGA_APP_ORIGINS`, `SESSION_SECRET`,
  `OMEGA_TOKEN_KEY`, `SECRET_BOX_KEY`, `OMEGA_MFA_KEY`, `OMEGA_OWNER_EMAIL`, `ENVIRONMENT`.
- **Models**: `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_API_KEY_2`,
  `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`,
  `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `HF_SPACE_URL`.
- **Search and fetch**: `SEARCH_TOKEN`, `OMEGA_SEARCH_URL`, `OMEGA_SEARCH_TOKEN`,
  `SERPER_API_KEY`, `EXA_API_KEY`, `TAVILY_API_KEY`, `FIRECRAWL_API_KEY`, `GOOGLE_CSE_KEY`,
  `GOOGLE_CSE_CX`, `SEARXNG_URL`, `OMEGA_ROUTER_URL`, `OMEGA_ROUTER_TOKEN`, `JINA`.
- **Accounts**: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`,
  `OMEGA_AUTH_STORE`, `OMEGA_AUTH_REQUIRE_VERIFY`.
- **Mail**: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_TLS`, `SMTP_SSL`,
  `OMEGA_MAIL_FROM`, `OMEGA_MAIL_FROM_NAME`, `OMEGA_EMAIL_PROVIDER`, `OMEGA_MAIL_ENABLED`.
- **Data**: `DATABASE_URL` (Neon), `OMEGA_MEMORY`, `STORE_KV_NS`.
- **Channels**: `TELEGRAM_BOT_TOKEN`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`,
  `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_ALLOWED_NUMBERS`.
- **Services**: `SANDBOX_URL`, `SANDBOX_KEY`, `OMEGA_LIFE_SHARED_KEY`, `OMEGA_TTS_SHARED_KEY`,
  `GITHUB_PUBLISH_TOKEN`, `RENDER_EXTERNAL_URL`, `OMEGA_SELF_PING`.

## What is known to be wrong

Not a backlog, just what a reader should not be surprised by:

- The monolith is a monolith: HTML in string constants, `_core_answer` defined more than once and
  re-bound by assignment later in the file, 24 `globals()[...] = ...` reassignments at runtime.
  Behaviour depends on load order. Nothing here fixes that; this change only makes the build
  reproducible.
- 469 swallowed exceptions and 108 raw `urlopen` calls are grandfathered. New ones fail the build.
- Three routes are decorated but missing from `_ROUTE_DECL`, so they answer 404 today:
  `/api/agentmem`, `/selftest/funnel`, `/selftest/warm`. `test_route_table.py` pins that list so
  it cannot grow quietly.
- OCR needs the `tesseract` binary, which the image does not have.
- `KNOWN-LIMITS.md` covers the rest: what account deletion does and does not remove, the
  per-process audit chain head, and the free-tier ceilings.

## Layout

```
app/                     the served tree, copied to /app
  omega/api.py           the application
  omega/*.py             support modules
  omega/lw/              LeakWatch
  omega_browser_worker.py  the browser service's worker (not used by the site image)
requirements.lock        the exact runtime dependencies, with provenance
requirements-dev.txt     test-only (pytest)
Dockerfile               base → test → app
tests/                   the suite CI runs
pytest.ini
ci_guard.py              the build's three rules and their baseline
ci_baseline.json
KNOWN-LIMITS.md
DEPLOY_RUNBOOK.md
BUILD_LESSONS.md
api_3.5.*.py             the version-named snapshots each build was made from (history)
Dockerfile.523 .legacy .life .browser   the older build recipes (history, not used by the site)
```

## Known debt

- Two orphan images sit in GHCR for commits whose tests failed (`sha-bb8709fa…`, `sha-5da7778c…`),
  left by the pipeline that pushed before it tested. Nothing tags them `latest` and no rollback
  reaches them. They cannot be deleted from here: the registry API answers 405 UNSUPPORTED and the
  token in use has no packages scope. Left in place on purpose (Main, 1 Jan 05:15) - the pipeline
  no longer creates more of them.
