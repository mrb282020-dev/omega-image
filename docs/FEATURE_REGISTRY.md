# FEATURE_REGISTRY — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.631, generated on top of commit `f9a347c`, 2026-12-20 12:15.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

One row per feature. A feature is a capability a person can use, not a file. Entry points are
declared routes from `_ROUTE_DECL` (`app/omega/api.py:597-884`, 276 entries). "Level" is the
highest rung of the evidence ladder in `README.md` that the feature has actually reached today;
"status" is the vocabulary from the master prompt.

**Nothing in this table is `VERIFIED` on the strength of its code.** Most rows are `L1 + L4`: the
code exists and the version carrying it is the one the service runs. That is a deploy, not a
working feature, and the note column says so where the difference matters.

Measured 19 Dec 2026 11:26–11:29 EET against live `3.5.562` then `3.5.563` (`/health`) and `main`
`f3fa770`.

## Registry

| ID | feature | entry points | code | tests | status | level | note |
|---|---|---|---|---|---|---|---|
| F-001 | Public site, legal documents, robots/sitemap, PWA icons | `/`, `/privacy`, `/terms`, `/privacy/en`, `/terms/en`, `/robots.txt`, `/sitemap.xml` | `api.py` HTML constants | `tests/test_public_pages.py` (5 functions, 13 cases) | VERIFIED | L5 | measured 200 today: `/` 107,858 B, `/privacy` 7,865 B, `/terms` 6,590 B; English titles asserted by the suite and by `verify.yml` |
| F-002 | Web chat, streaming, image input, TTS, voice, file read, export | `POST /api/webchat`, `/api/webchat/stream`, `/api/chat/image`, `/api/tts`, `/api/voice`, `/api/file`, `/api/export`, `/api/run`, `/api/task` | `_webchat_impl_inner` (1,721 lines, the longest function in the tree) | none | RELEASED | L4 | the product's core and its least tested surface; no end-to-end chat test exists in the repository |
| F-003 | Accounts, sign-in (Google + email/password), sessions, password reset, verification | `/login`, `/signup`, `/forgot`, `/reset`, `/verify`, `/auth/google*`, `/api/auth/*`, `/api/account` | `api.py` auth block | `tests/test_public_pages.py` (login gate only) | RELEASED | L5-partial | `/login` 200 signed out; `/account` 302 signed out; a real sign-in was not performed in this pass |
| F-004 | Second factor (TOTP), enrolment, recovery by mail | `/mfa`, `/mfa/recover`, `/api/mfa/*` | `api.py`, `OMEGA_MFA_KEY` | none | RELEASED | L4 | KNOWN-LIMITS records the lockout trap if `SESSION_SECRET` rotates |
| F-005 | Roles and the append-only audit log | `/owner`, `/api/admin/role`, `/api/admin/audit`, `/diagnostics` | `_PgRoleStore`/`_MemRoleStore`, `omega_audit` + trigger, hash chain (`api.py:59137+`) | none | RELEASED | L5-partial | `/owner` and `/diagnostics` 302 signed out; chain head is per process (K-006) |
| F-006 | Memory, knowledge and reminders | `/api/know`, `/knowledge`, `/api/reminder`, `/api/reminders`, `/api/reminder/done` | `memory.py`, `api.py` | none | RELEASED | L4 | the recall path has a history of silent failures (`BUILD_LESSONS.md` §7); no test holds it |
| F-007 | Search with a fixed source map | (internal) | `app/omega/source_map.py`, 8 kinds (`news, fact, gold, fx, mobile, match, official, any`) | none | RELEASED | L4 | every row returns a title/url/snippet/date/source or nothing; per-kind probing is manual |
| F-008 | Tool catalog and per-tool usage | `/tools`, `/tools/{tid}`, `/api/tools/{tid}`, `/api/tools/usage`, `/api/tools/kill`, `/api/lab/run` | `tools.py`, `api.py` | none | RELEASED | L5-partial | `/tools` 200; the catalog's own count is not pinned anywhere |
| F-009 | Code runner | `POST /api/lab/run` (public, limit 5/min) | `sandbox.py` | none | RELEASED | L4 | external executor; 20 runs/day per visitor |
| F-010 | Site builder (Code Lab): brief → build → edit → publish | `/code-lab`, `/api/codelab/brief|build|audit|actions/callback`, `/build/{tok}`, `/build/{tok}/edit|save|src`, `/p/{slug}`, `/site/{name}`, `/sites/*` | `api.py` `_cl_*` family | none in `tests/`; per-version probe scripts at repo root (history) | TESTING | L5-partial | `/code-lab` and `/sites/nakhla` (title «مطعم النخلة») 200. Content rules: phone = the client's (561), cards/FAQ = the brief's words (563, deployed 11:29 EET, not yet re-measured on production). The publish path is proven locally only (K-004) |
| F-011 | Business product pages | `/business/guard`, `/business/books`, `/business/check` | `overlay_company.py` (97 KB) | none | RELEASED | L5 | all three 200. **`/business/guard` sells a service that does not exist** — K-001, the highest-severity item in this repository |
| F-012 | Plans and pricing | `/plans` | `api.py` | none | RELEASED | L5 | serves 0 / 299 / 999 EGP; three tiers, no separate service prices |
| F-013 | Support bot and store tools for a shop owner | `/api/store/{catalog,orders,photo,shopinfo,upload}`, `/api/shop/ask`, `/api/shop/order`, `/secret/{token}`, `/storeimg/{key}` | `api.py` | none | RELEASED | L4 | per-key credential, not a session; isolation tested by the operator on 12 Dec, not by CI |
| F-014 | Animation studio | `/studio`, `/api/studio/*`, `/api/animation/start|deliver`, `/api/animation/job/{jid}`, `/api/anim/voice` | `api.py`, `media_probe.py` | none | RELEASED | L4 | `/studio` 302 signed out; queue-based; per-plan caps |
| F-015 | LeakWatch secret scanner | `/leakwatch`, `/api/leakwatch/check`, `/api/leakwatch/draft-notice` | `app/omega/lw/` (4 modules) | none | RELEASED | L4 | Pro-plan feature |
| F-016 | Security scan page | `/security`, `/api/security/scan` (public, 3/min), `/security/domains*`, `/security/r/{token}` | `api.py` | none | RELEASED | L5-partial | `/security` 200 |
| F-017 | Jobs and page monitoring | `/api/jobs`, `/api/monitor/{add,check,list,remove}`, `/monitor` | jobs manager in `api.py` | none | RELEASED | L1 | one kind (`page_change`), created only by the chat tool, `every_hours: 24` (`api.py:7639`). No weekly digest, no purchase→watch path (K-001) |
| F-018 | Orders and invoices | `/orders`, `/api/orders/config`, `/invoice/{iid}`, `/api/invoices` | `api.py` | none | RELEASED | L4 | manual transfer + owner confirmation; no gateway (by design) |
| F-019 | Knowledge base | `/knowledge`, `/api/kb/{ask,delete,docs,upload}` | `api.py`, `app/omega_kb.jsonl` (29,818 B) | none | RELEASED | L4 | per-account isolation is a claimed property; no test |
| F-020 | Maintenance and self-heal | `/api/maintain/*`, `/api/selfheal`, `/api/selfheal/selftest` | `api.py` | none | RELEASED | L4 | session-gated |
| F-021 | Capture / review | `/api/capture/review`, `/api/capture/delete` | `api.py` | none | RELEASED | L4 | session-gated |
| F-022 | Personality and reply style | `/personality`, `/api/style-pref`, `/api/style-types`, `/api/house-style` | `api.py` | none | RELEASED | L5-partial | `/personality` 200, 23,542 B, title «التخصيص \| OMEGA AI»; guests get a signed visitor cookie for it |
| F-023 | Prompt Lab | `/prompt-lab`, `/api/prompt-lab` | `api.py` | none | RELEASED | L4 | session-gated |
| F-024 | Photo tool and image serving | `/photo-tool`, `/climg`, `/img/{name}`, `/dl/{name}`, `/audio/{name}` | `api.py` | none | RELEASED | L1 | static year-cache header applied by the middleware |
| F-025 | Game (Egypt 2027) | `/game`, `/game/` | `api.py` | none | RELEASED | L5-partial | 200, title «أوميجا-1: بداية النهاية — مصر 2027» |
| F-026 | Contact and support form | `/contact`, `POST /api/support` | `api.py` | none | RELEASED | L5-partial | 200; serves the transfer number and the WhatsApp line |
| F-027 | External `/v1` API | `/v1/chat`, `/v1/tasks`, `/v1/tasks/run-next`, `/v1/tasks/{id}`, `/v1/approvals`, `/v1/proposals` | `api.py`, `proposals.py`, `tasks.py` | none | RELEASED | L1 | declared `public` in the access table; the credential it expects is not documented anywhere (R-ENG-03) |
| F-028 | Self-test harness | 59 routes under `/selftest` (11 non-GET) | `api.py` | `tests/test_route_table.py` pins the 3 undeclared ones | RELEASED | L5 | `/selftest/keys` → 404 signed out; reads need the owner session or the per-boot harness key, writes need `OMEGA_ADMIN_KEY` (561/563) |
| F-029 | Health and readiness | `/health`, `/ready` | `api.py` | `tests/test_app.py::test_health_reports_the_version_this_module_carries` | VERIFIED | L5 | `/health` `{"status":"ok","version":"3.5.562"}` at 11:26 EET and `3.5.563` at 11:29:09; `/ready` `{"ready":true,"version":"3.5.563"}` |
| F-030 | Telegram bot | `telegram_webhook.py` router, `/api/tgstatus`, `/api/tgcheck` | `telegram_bot.py`, `telegram_webhook.py` | none | RELEASED | L4 | shares the brain with the site by design |
| F-031 | WhatsApp channel | `adapters/whatsapp.py`, env `WHATSAPP_*` | `adapters/whatsapp.py` | none | BLOCKED | L1 | replies blocked until Meta business verification; allowlist in the environment |
| F-032 | Browser service | separate image `ghcr.io/…/omega-browser`, `app/omega_browser_worker.py` | `browser_app.py`, `Dockerfile.browser`, `browser.yml` | `test_omega_browser_worker_extract.py` (repo root, not in `tests/`) | RELEASED | L1 | a second Render service; its liveness was not checked in this pass |
| F-033 | Google connect | `/google/connect`, `/google/status`, `/google/disconnect`, `/google/callback` | `api.py` | none | RELEASED | L4 | session-gated |
| F-034 | Evaluation harness | `/api/eval`, `/api/eval/job`, `/api/maintain/eval` | `api.py` | none | RELEASED | L4 | |
| F-035 | Account deletion | `/account/delete` (GET public, POST session) | `api.py` purge | none | RELEASED | L4 | what it does and does not remove: KNOWN-LIMITS + K-008 |
| F-036 | Vault and secret links | `/vault`, `/vault/probe/dos`, `/secrets/new`, `/secret/{token}`, `/secrets` | `api.py` | none | RELEASED | L5-partial | `/vault` 302 signed out (the login gate's control case in the suite) |
| F-037 | Visitor identity and guest quota | (middleware, no route) | `api.py:1303+` (signed `omega_visitor` cookie) | none | RELEASED | L5 | `Set-Cookie: omega_visitor=…; HttpOnly; Max-Age=15552000; Secure; SameSite=lax` observed live |
| F-038 | Route table, access classes and per-route limits | (middleware, no route) | `_ROUTE_DECL` 276 rows, `_route_declaration`, `_route_who` | `tests/test_route_table.py` (4 functions) | VERIFIED | L2+L5 | the table is the gate: an undeclared path is 404, measured on `/openapi.json` and `/selftest/keys` |
| F-039 | Build and deploy pipeline | GitHub Actions → GHCR → Render | `build.yml`, `verify.yml`, `keepwarm.yml`, `Dockerfile` | the pipeline *is* the test | VERIFIED | L5 | live 3.5.563 matches `main` `f3fa770`; `build-omega-image` run `50470679634` succeeded 09:26:37Z and `/health` advanced at 11:29:09 EET with no person involved |

## Where the coverage is thin

- **17 test functions** exist for the whole product (3+2+3+5+4 across `tests/`), and they cover the
  shell — it imports, it reports its version, strangers get the public pages, the access table is
  well-formed, the dependencies are installed and locked. They do not cover the chat, the builder,
  the store, payments, memory, search or the animation queue.
- **Only 5 of the 39 rows are covered by a test in `tests/`**: F-001, F-029, F-038, and F-003 and
  F-036 through the login-gate control. F-028 is held indirectly by the route-table test; F-032's
  only test sits at the repository root, outside the suite.
- The per-version probe scripts at the repository root (`test_*.py`, `probe_*.py`, ~60 files) are
  history: each asserts exact strings from the version it was written for. They are not a suite and
  do not run in CI.

## How to verify a row

1. `L1` — open the file and line named in the row.
2. `L2` — find the test in `tests/`, and the CI run that executed it (public: GitHub Actions).
3. `L3` — exercise the behaviour (endpoint, browser, probe) and write down the observation.
4. `L4` — `/health` must report the version that carries the change.
5. `L5` — do it on `https://omega-ai-z5fx.onrender.com` and record the time and the observed value.

A row may only move up a rung by doing the rung above it. A row that moves down keeps its history
in `CHANGELOG.md`.
