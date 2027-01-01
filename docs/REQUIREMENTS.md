# REQUIREMENTS — OMEGA AI

<!-- stamp:begin -->
**Measured 20 Dec 2026, 16:19–16:21 EET, against live `3.5.647`** (`/ready`: `started_at 2026-12-20T14:04:47Z`, read twice) and `main` `833ac46`. The R-* rows in §A–§J were derived by the 19 Dec session against `3.5.578`; they are kept with their IDs and their own evidence, and where today's measurement contradicts one, §N says so.
<!-- stamp:end -->

## Which file is authoritative for what

- **This file (`docs/REQUIREMENTS.md`) is the product record**: what the owner asked for, the state of each ask with its evidence, the evidence inventory of the application, and the test baseline.
- **`docs/ENGINEERING.md`** (the operating agent's file) is authoritative for shipped builds, the test that proved each one, the open queue in order, and the lessons that changed the code. Do not restate its rows here; reference them.
- **The live `/ready` pair** (`version` and `started_at`, read twice) is authoritative for what is serving. Prose in `docs/` is never authoritative for the version.
- Where this file and the code disagree, the code plus a measurement wins. Fix the row in the same pass; do not leave both.

Status vocabulary: `VERIFIED` (a named test or a live measurement proves it today), `MEASURED-BAD` (measured today, and the behaviour is wrong), `IMPLEMENTED` (mechanism exists, acceptance not exercised), `PARTIAL`, `OPEN` (named, not started), `BLOCKED` (an external dependency or an owner decision), `DEFERRED` (deliberately not now, reason given), `REFUSED` (declined, reason given), `DEPRECATED` (dropped, reason given), `RESOLVED` (settled by a named decision, with its date and its policy). `COMPLETE` is not a status.

IDs are permanent. `R-*` are the requirements decomposed from the owner's 19 Dec master prompt. `O-*` are the owner's own asks in the order they were made, from the first conversation on 3 Dec 2026.

## The four things that matter today

1. **One defect explains three failures.** A specific string with no source behind it: an invented book author, an invented ministry hotline, and a transfer number given before a price was agreed. Measured on 3.5.647 at 16:20 (§K O-01, O-05, O-28). Fixing it is one guard at the finish of the answer path, not three routing rules (§O).
2. **Two `VERIFIED` rows are false.** `/robots.txt` and `/sitemap.xml` are 404, with no handler in the code (§N 1).
3. **The suite is green only inside the image.** From a checkout it is 3 failed / 22 passed, because the lock test looks for a path the Dockerfile creates (§M).
4. **The record lags the service by 69 builds.** `docs/` is stamped 3.5.636 and re-derived against 3.5.578; the service is 3.5.647, and the changelog stops at 3.5.600 (§N 5–6).

## How the O-* ledger was built

The owner has sent 2,247 messages since 3 Dec (counted from the message store, `author='user'`, 3 Dec–20 Dec). They repeat: the same demand arrives in five phrasings across a week. The ledger below is therefore **deduplicated at requirement level**, not message level: one row per thing he asked for, with the first date he asked and the words that settled it. The 12 Dec audit he asked for found 55 distinct requests (9 done, 19 partial, 17 not done, 5 refused, 5 stopped) — that count is the earlier snapshot of this same table, taken before 19–20 Dec added a further product set.

Sources for each row are named: `memory` (the operating record at `/memory/...`), `obs` (the message store), or a repository path. A row whose evidence is another agent's report says so; a row measured in this pass names the time and the value.

## Status at 3.5.578 — kept from the 19 Dec derivation

The section below is the previous derivation's own summary and requirement tables, kept whole so its measurements and its stable IDs are not lost. It describes **3.5.578**; the service runs **3.5.647**. §N lists the rows that have drifted.

Every requirement has an ID that does not change between sessions, a source, a mechanical
acceptance test, a status and its evidence. IDs are permanent: if a requirement is dropped it goes
to `DEPRECATED` with the reason, and the number is never reused.

Status vocabulary and the evidence ladder are defined in `README.md`. `COMPLETE` is not a status.

Source codes:
- **MP-§n** — the owner's master prompt, 19 Dec 2026 11:24, section n (app chat, the message that
  opened this file set).
- **OWN-<date>** — a stated owner instruction recorded in the operator's memory
  (`/memory/…`, quoted in the row).
- **REPO** — a rule the repository already enforces or records (`ci_guard.py`, `verify.yml`,
  `KNOWN-LIMITS.md`, a code comment with a date).

## Status at a glance (19 Dec 2026, live 3.5.578)

Updated against 3.5.578 (Main, 13:51: keep this file current a line at a time, not by rewrite).
What moved since the 3.5.563 baseline, each with the measurement behind it:

- **Forms work at all.** `await request.form()` returned an EMPTY form because `python-multipart` is
  not in the image, so `/account/delete`, `/studio/decide`, `/owner/support` and `/owner/sub` all
  behaved as if nothing was typed. One shared `_form_body()` now serves all four (3.5.577).
- **Account deletion is exercised end to end** - three real clicks on the live page: partial failure,
  partial failure, then «حسابك اتحذف»; `/account` redirected to `/login?next=/account` and the
  credentials were refused afterwards (3.5.578). One cleanup step still fails and is not yet named
  in the log; the customer can leave regardless, after three attempts.
- **`/health` is cheap and countable**: six public fields in ~0.05s median (was 0.51s), including
  `process_id`, a random constant made at boot, so processes can be counted from outside (3.5.574,
  3.5.576).
- **The guard alert reached a real address once**: order `grd_56c06e5cc649`, `last_alert_at`
  2026-12-19 14:11:31 EET, `last_alert_via email:ok`, `last_alert_ok true` (3.5.573 record shape,
  fired on 3.5.577). The provider's message id is not persisted yet - that is the next gap.
- **The price class still refuses**: six of six on 3.5.575 for car, fuel, appliance, rent, furniture
  and ticket, though a furniture question answered from a shop page in an independent check. The
  classifier now names `car` and `fuel`; neither has a source that returns a priced row.
- **A known authorization hole is closed**: a job could name an order it did not own and make the
  product send that order's alert; reserved chat ids are refused now, proven by a click on the live
  page (3.5.575).

| status | count | meaning here |
|---|---|---|
| VERIFIED | 19 | a named test or a live measurement proves it today |
| IMPLEMENTED | 15 | the mechanism exists; acceptance not yet exercised end to end |
| IN_PROGRESS | 4 | partly there, partly owed |
| BLOCKED | 2 | an external dependency or a decision the owner holds |
| NEW | 11 | named, not started |
| TESTING | 0 | built, gate green, not yet exercised on the live service |
| RELEASED | 2 | deployed; the acceptance check is a post-deploy step |
| DEPRECATED | 0 | — |

Where a row is `IMPLEMENTED` but its behaviour was never exercised, the evidence cell says
**UNVERIFIED** and why. That is not a status of its own: it is the honest label on an evidence
cell.

---

## A. Memory and governance (MP-§2)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-GOV-01 | The project keeps a durable, documented record inside the repository covering charter, requirements, feature registry, plan, decisions, changelog, testing, known issues, security and handoff. | MP-§2 | The ten files exist in `docs/`, none is an empty template, and a fresh session can answer "what is true now" from them alone. | IMPLEMENTED | this directory; not yet proven with a fresh session |
| R-GOV-02 | Every requirement and feature has a stable ID that survives sessions. | MP-§2.3 | IDs here and in `FEATURE_REGISTRY.md` are unique and never reused; a dropped one is marked `DEPRECATED`. | VERIFIED | this file and the registry |
| R-GOV-03 | Nothing is called `COMPLETE` or `VERIFIED` on impression or on code existing. | MP-§2 | A row marked `VERIFIED` names its test or measurement. Enforced by review, **not mechanically**. | IN_PROGRESS | every row here carries an evidence cell; no CI check prevents a false `VERIFIED` (see R-QA-04) |
| R-GOV-04 | A new session reads the project files, git state, tests and known issues before deciding anything. | MP-§2 | `README.md` "Read in this order" is the procedure; a session that skips it produces claims that contradict `HANDOFF.md`. | IN_PROGRESS | procedure written; not enforceable |
| R-GOV-05 | Every task records its actual result and evidence, and updates status, dependencies and next steps. | MP-§2.8–9 | The change and its row land in the same commit: `CHANGELOG.md` entry + `FEATURE_REGISTRY.md` status. | NEW | no commit has yet carried a docs update |
| R-GOV-06 | A new instruction is decomposed into explicit and implicit requirements, each given an ID, before implementation. | MP-§2 cycle | The instruction has rows here before the code commit. | IN_PROGRESS | this file is the first instance |

## B. Autonomy and limits (MP-§1)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-GOV-07 | Decide technical questions without asking the owner: architecture, file layout, UI, libraries, tests, performance, refactors, priorities. | MP-§1, OWN-2026-12-11 «كل القرارت خدها من نفسك» | A session that asks the owner for a technical detail it could settle itself has failed this row. | VERIFIED | the 555→563 chain was decided and shipped inside one morning without asking |
| R-GOV-08 | Never buy a service, create a paid account or take on a money commitment without explicit permission. | MP-§1, OWN-2026-12-03 | No card, no paid tier, no paid API in any config. | VERIFIED | free-tier-only build; `requirements.lock` is all public packages; no billing integration exists (KNOWN-LIMITS) |
| R-GOV-09 | On a real blocker, finish the independent work and then state the blocker and the fix it needs. | MP-§1 | The blocker appears in `KNOWN_ISSUES.md` with what was done instead. | VERIFIED | K-001…K-015 each state the workaround done and what is owed |
| R-GOV-10 | Do not claim anything the environment cannot do. | MP-§1 | No row claims a check that was not run; unrun checks say `UNVERIFIED` and why. | VERIFIED | `TESTING.md` states that the pytest suite was **not** run in this session and why |
| R-GOV-11 | Do not remove a feature or change accepted behaviour without checking the impact. | MP-§1, §9 | The change names the dependent features and the regression test that covers them. | IMPLEMENTED | `verify.yml` re-checks public pages and the login gate on every build; no broader regression net |

## C. Product completeness (MP-§4)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-PROD-01 | No decorative buttons and no feature that looks present but is not. | MP-§4 «لا تترك أزرارًا زخرفية توحي بوظائف غير موجودة» | Every button on a paid page has a handler and an observable effect. | BLOCKED | K-001: `/business/guard` sells hourly monitoring + a weekly report that the code does not do |
| R-PROD-02 | An API-backed feature is complete only with a real integration, a valid key and correct permissions. | MP-§4 | The integration has been called once with production credentials and the result recorded. | IN_PROGRESS | providers and search are live; per-integration proof is not recorded anywhere per feature |
| R-PROD-03 | A feature that needs a paid service that is unavailable ships as a declared stub, never a fake result. | MP-§4 | The stub says so in the UI and in the registry. | IMPLEMENTED | no fake-result path found; the missing pieces are marked in KNOWN-LIMITS rather than faked |
| R-PROD-04 | Saving persists across a reload where the spec says it must. | MP-§4 | Save, reload, read back — recorded. | IMPLEMENTED | **UNVERIFIED**: not exercised in this session |
| R-PROD-05 | A client's built page contains only what the client said. | MP-§4, OWN-2026-12-19 11:20 (builder finding) | A brief with name/place/hours/phone/price renders no feature card and no FAQ entry; a brief that states a claim renders it in the client's words. | RELEASED | deployed in `3.5.563` (merge `f3fa770`, `/health` 3.5.563 at 11:29:09 EET). Gate evidence is the branch probe: 8 failures on 3.5.562, 81 passes on 3.5.563. **The acceptance test has not been run on the live service** — no build was submitted there |
| R-PROD-06 | A client page carries the client's phone number and never OMEGA's transfer number. | OWN-2026-12-19 (561) | The page's `tel:` link and its schema telephone both equal the brief's number; a brief carrying OMEGA's number is refused with a question. | RELEASED | `3.5.561`, api.py `_cl_phone_ok`; live 3.5.562 carries it |

## D. Design (MP-§5)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-DES-01 | One design system: palette, Arabic+Latin fonts, visual hierarchy, spacing scale, button/field/table/dialog rules, consistent icons, interaction states, RTL and LTR, responsive down to a phone. | MP-§5 | A page-by-page audit against the list; the same component looks the same on two pages. | NEW | no design-system document exists; the CSS lives inside `api.py` |
| R-DES-02 | Design quality is verified by looking at the rendered page, not by the code being correct. | MP-§5 «لا تقل إن التصميم احترافي لمجرد أن الكود صحيح» | Screenshots at phone and desktop widths, inspected, attached to the report. | NEW | not done in this session; the only visual evidence today is HTML bodies fetched over HTTP |
| R-DES-03 | No placeholder text or temporary elements in a shipped page. | MP-§5 | A grep of the served HTML for TODO/lorem/coming-soon on paid pages. | NEW | audit not run; one «قريبًا» item on the plans page is recorded in the operator's memory, not re-checked here |

## E. Engineering and architecture (MP-§6, §9)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-ENG-01 | Business logic separated from the UI; no duplicated logic. | MP-§6 | A change touches one place for one rule. | BLOCKED | the monolith: `_core_answer` and `_services_html` are defined twice and re-bound by assignment (`ci_baseline.json` "duplicates") |
| R-ENG-02 | Database changes go through reviewable migrations. | MP-§6 | A `migrations/` directory with ordered files. | NEW | none exists; 25 `CREATE TABLE IF NOT EXISTS` statements run inline from `api.py` (K-011) |
| R-ENG-03 | A used API contract is not changed without agreement or a transition plan. | MP-§6 | `/v1/*` has a version and a changelog entry per change. | NEW | `/v1/chat`, `/v1/tasks`, `/v1/approvals`, `/v1/proposals` exist with no versioning note |
| R-ENG-04 | Useful logs that do not leak sensitive data. | MP-§6, §7 | No token, key, password or full phone number in a log line. | IMPLEMENTED | harness key is explicitly never logged (`api.py:3517-3524`); audit stores a salted address hash (`_audit_addr_hash`); a full log audit has not been run |
| R-ENG-05 | A baseline and a rollback point exist before a large change. | MP-§9 | The branch, the base md5 and the rollback tag are written in the change's report. | VERIFIED | every version today names its base commit + md5 and its tag; `DEPLOY_RUNBOOK.md` §7 holds the rollback tags |
| R-ENG-06 | Old core features are re-tested after a change. | MP-§9 | `verify.yml` green plus the post-deploy checks run. | IMPLEMENTED | `verify.yml` runs on every build branch; the eight post-deploy checks are manual and were not run today (they are scheduled for after the January deploy) |

## F. Security and privacy (MP-§7)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-SEC-01 | Secrets live outside the source. | MP-§7 | A pattern scan of the tree finds no credential. | VERIFIED | scan of `app/` for `sk-…`, `ghp_…`, `AKIA…`, `AIza…`, private-key blocks returned **0 files**; the only matches are LeakWatch's own detector queries (`app/omega/lw/leakwatch.py:805-806`). Config names, not values, are in `README.md` |
| R-SEC-02 | Identity and permission are checked on the server. | MP-§7 | A signed-out request to a private route is refused. | VERIFIED | live 19 Dec 11:26: `/account`, `/vault`, `/studio`, `/diagnostics`, `/owner` → 302 to login; `/selftest/keys` and `/openapi.json` → 404 |
| R-SEC-03 | No unauthorised access to another user's data. | MP-§7 | Two accounts cannot see each other's rows; the access table names the class of every route. | IMPLEMENTED | deny-by-default table (`_ROUTE_DECL`, 276 routes); a per-route cross-account test does not exist |
| R-SEC-04 | Validate input, render output safely. | MP-§7 | The malformed-header and oversize-body cases are refused, not raised. | VERIFIED | `_harness_ok` compares bytes and returns False on a non-ASCII header (3.5.551); body caps declared (`api.py:1168-1169`: 2 MB general, 24 MB upload) and enforced while the body is read in the middleware (`api.py:1303-1380`) |
| R-SEC-05 | Rate-limit where needed, per identity, not per address. | MP-§7 | A limit trips on one visitor and not on the carrier's other customers. | VERIFIED | `_route_who` keys on the visitor id because of CGNAT (`api.py:950`); per-route limits in `_ROUTE_DECL` (204 of 276 routes carry one) |
| R-SEC-06 | No API key reaches the frontend or the logs. | MP-§7 | The served HTML contains no key; the harness key is not logged. | VERIFIED | live homepage HTML inspected: no key material; `api.py:3517-3523` issues the harness key without logging it |
| R-SEC-07 | Dependencies are reviewed and updated. | MP-§7 | A CVE scan in CI. | NEW | `requirements.lock` is pinned and CI proves it matches the image, but **nothing scans for CVEs** (no pip-audit/dependabot in `.github/workflows/`) |
| R-SEC-08 | Uploads are bounded and handled safely. | MP-§7 | Oversize and wrong-type uploads are refused before storage. | IMPLEMENTED | `_BODY_MAX_UPLOAD` for the upload paths, cap enforced during read; storage-side validation not exercised here |
| R-SEC-09 | Cost and usage caps exist to stop abuse. | MP-§7 | A single client cannot drain the pool; the cap is per identity. | IMPLEMENTED | `_TOOL_DAILY_PER_TOOL` at `api.py:3599`, `_TOOL_DAILY_PER_CLIENT` at `api.py:3615` (200/day per identity), code-runner 20/day, guest turn caps |
| R-SEC-10 | Collect the minimum, and document the residual risk. | MP-§7 | `KNOWN_ISSUES.md` lists what survives a deletion and what cannot be guaranteed. | VERIFIED | KNOWN-LIMITS "Account deletion" + K-006…K-008 |

## G. Testing (MP-§8)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-QA-01 | Every feature has tests for the happy path, bad input, limits, external failure, permissions and persistence. | MP-§8 | The feature's registry row names its test files. | NEW | 6 test files cover the shell of the app (import, version, public pages, route table, dependencies, lock). The answer engine, the builder, payments and the store have **no** automated tests |
| R-QA-02 | Tests are actually run and the results recorded; a failing test is fixed, never deleted. | MP-§8 | CI run id in the changelog entry. | VERIFIED | `verify.yml` runs the suite inside the image on every build branch; run history is public (1,170 runs). One failure today was a real version disagreement, caught at 08:56Z and fixed |
| R-QA-03 | A required test is not skipped without recording why. | MP-§8 | Every skipped check appears in `TESTING.md` with a reason. | VERIFIED | `TESTING.md` §4 lists what was not run and why |
| R-QA-04 | A gate exists for the registry itself, so a status cannot be raised without evidence. | derived from R-GOV-03 | A script fails the build when a `VERIFIED` row has no evidence cell. | NEW | proposed in `IMPLEMENTATION_PLAN.md` phase 1 |

## H. Delivery and reporting (MP-§11, §12, §14)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-DEL-01 | Completion means the acceptance criteria are met across the five levels — code, tests, behaviour, deploy, live. | MP-§11 | The row shows the highest level reached and what is missing to the next. | IMPLEMENTED | this file and the registry use the ladder; no row claims a level it has not reached |
| R-DEL-02 | Before a release: the twelve-item review (requirements, incomplete features, tests, logs, UI, security, performance, config, docs, regressions, delivery report). | MP-§12 | The checklist is answered in the release report. | NEW | no release report has been produced in this form |
| R-DEL-03 | Each cycle ends with the ten-item status report, each claim tied to evidence. | MP-§14 | The report names files, tests, run ids, versions. | IMPLEMENTED | the 555→563 reports each name a version, an md5 and an endpoint result |
| R-DEL-04 | A project that fails its quality gate is not called production-ready. | MP-§12 | A failed gate is stated as failed. | VERIFIED | the 561 build failed CI at 08:56Z and was not deployed until green |

## I. Ownership and licensing (MP-§13)

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-IP-01 | Third-party code, fonts and assets are licensed for commercial use, and the licences are recorded. | MP-§13 | A licence table with a row per dependency family and per bundled asset. | NEW | `app/omega/Cairo-Bold.ttf` is bundled and its licence is **not** recorded in the repository; the Python set is public PyPI but licences are not listed (K-016) |
| R-IP-02 | No backdoors, hidden accounts or secret access paths. | MP-§13 | Every privileged path needs the owner session or a key from the environment. | VERIFIED | `/selftest` (59 routes) needs the owner session or the per-boot harness key; writes additionally need `OMEGA_ADMIN_KEY` since 3.5.561/563 |
| R-IP-03 | Repositories, accounts and keys stay under the owner's control. | MP-§13 | The repo, GHCR, Render and the domains are on his accounts. | VERIFIED | repository `mrb282020-dev/omega-image`, image `ghcr.io/mrb282020-dev/omega`, Render service in his workspace; no credential held outside |

## J. Product rules the code already carries

These are not in the master prompt; they are the product's own accepted rules. They are
requirements because breaking one is a regression.

| ID | requirement | source | acceptance test | status | evidence |
|---|---|---|---|---|---|
| R-P-01 | One transfer number, `01032861841`, everywhere a customer is asked to pay. | REPO (runbook §8 check) | Grep the served pages: only that number appears as a wallet. | VERIFIED | live 19 Dec 11:26: `/`, `/business/guard`, `/business/books`, `/business/check`, `/contact` each serve `01032861841` and no other wallet |
| R-P-02 | Three plans only — Free 0 / Pro 299 / Business 999 EGP — with features inside them and no separate per-service prices. | OWN-2026-12-11 «ضيف كل المميزات في الباقات متحطش اي اسعار منفصله» | `/plans` shows exactly three prices and no standalone service price. | VERIFIED | live `/plans` serves `0`, `299`, `999` |
| R-P-03 | A fact stated in an answer carries its source and date, or the answer refuses. | REPO (`source_map.py`, `_dated` rule 3.5.488) | A factual question returns a source line; a question with no source refuses instead of guessing. | IMPLEMENTED | `app/omega/source_map.py` (8 kinds, per-kind source); no end-to-end sample was run in this session |
| R-P-04 | Answer in the language the question was asked in. | OWN-2026-12-08 | An English question gets an English answer; an Arabic one gets Egyptian Arabic. | IMPLEMENTED | **UNVERIFIED** behaviour: not exercised here; the 3.5.547 "English office guard" suggests the rule is real and was recently patched |
| R-P-05 | A guest gets a bounded free allowance before being asked to sign in. | OWN-2026-12-12 (60 messages/day) | The 61st guest message asks for sign-in, not an error. | IMPLEMENTED | **UNVERIFIED** number: the cap exists in code (`VISITOR_COOKIE_MAXAGE`, anon turn window); 60/day was not re-measured |
| R-P-06 | The support bot is self-serve per account: an owner creates, edits and deletes only their own bot. | OWN-2026-12-12 «التاني» | Two accounts cannot see each other's bots. | IMPLEMENTED | `/api/store/*` routes exist with per-key credentials; isolation was tested by the operator on 12 Dec, not by this session |

---

## K. The owner's asks, from the first conversation (O-*)

`memory` = the operating record under `/memory/…`; `obs` = the message store. Times are EET. Every "measured" line below was taken in this pass at 16:19–16:21 on live `3.5.647`.

| ID | What he asked for (first date, his words) | State | Evidence | Next |
|---|---|---|---|---|
| O-01 | Reach Instinct's level in writing, voice, tools and behaviour, then keep evolving by itself (3 Dec, repeated 4 Dec) | PARTIAL | measured 16:20: «مين مؤلف كتاب الأيام؟» → an invented author («ناجي محفوظ»), `sources: []`, 13.66 s. Voice and tools exist; the answer layer is the gap | the fact guard (ENGINEERING.md open item 4) |
| O-02 | The website and the Telegram bot are the same brain (3 Dec) | PARTIAL | `telegram_webhook.py` + `telegram_bot.py` share `api.py`; unsigned `POST /telegram/<x>` → 403 `Forbidden` at 3.5.647 (correct gate, no delivery) | one real message end to end |
| O-03 | Egyptian Arabic, short, not encyclopedic (3–4 Dec, 11 Dec) | PARTIAL | the three probes above answer in Egyptian Arabic and stay short; no tone test exists | a fixed 10-question tone review |
| O-04 | Every search returns an answer, never «مش لاقي» (12 Dec 06:25) | RESOLVED by policy | collides with R-P-03 (a fact needs a source) in exactly one case: a source was found and its figure could not be verified. **Policy, Main 20 Dec 16:22:** the product answers with what it found and says why it will not state the figure — the shape the petrol answer already has («لقيت المصدر بس مش متأكد من الرقم، فمش هخمّن», live 16:15). It never returns a bare «مش لاقي» and never states an unverified figure | the fact guard implements three outcomes, not two (§O) |
| O-05 | Every fact carries its source and date (8–12 Dec) | MEASURED-BAD | 16:20 probe: `sources: []` with a named author. `source_map.py` (8 kinds) exists but the fact path does not use it | guard at the finish, not another route |
| O-06 | Search quality: a 20-question sample scored 6 right / 10 wrong / 4 not-found (12 Dec 22:10) | PARTIAL | not re-run since 3.5.228; no harness in `tests/` | re-run the same 20, one row each |
| O-07 | OMEGA's own search engine, packaged as an API (8 Dec 15:55, 13 Dec 12:13) | OPEN | `source_map.py` is a source map, not an API; no `/v1/search` route | decide: sell the map or build one |
| O-08 | Scrape Google through Tor «على مسؤوليتي» (13 Dec 05:00) | REFUSED | ToS; the server would be blocked (memory 13 Dec) | — |
| O-09 | A browser on its own server, with every capability (13 Dec 05:05, 12:19) | PARTIAL | **two different apps, and this row used to blur them.** (a) The deployed service `omega-browser.onrender.com` runs `browser_app.py` 1.5.0 with `/read` `/act` `/shot` `/pdf` `/collect` `/fingerprint` `/health` — measured 1 Jan 06:13 EET from its own `/openapi.json`. (b) `app/omega_browser_worker.py` serves a different contract, `POST /browser-run` + `/browser-health`, HMAC-signed. The client is **embedded** in `api.py` (base64 `_EMBED` entry `omega_browser`, `api.py:1877`, installed into `sys.modules` at boot) and posts to `{BROWSER_WORKER_URL}/browser-run` — a route (a) does not have, so that call 404s. The one caller that does use (a) is `source_map._browser_read` (`/health` + `/read`), and until 1.5.1 it sent no key at all. Measured live 1 Jan 06:20 EET: «افتح https://example.com» answered «مش بقدر أفتح لينكات خارجية مباشرة», no tool ran | key the deployed app (1.5.1), then decide whether the chat's tool points at (a) or (b) |

| O-10 | Page monitoring with alerts (10 Dec, 13 Dec) | PARTIAL | one kind `page_change`, `every_hours: 24`, created only by the chat tool; no digest; the alert reaches the owner, not the customer (K-023) | per-customer watch and address |
| O-11 | Persistent memory and reminders (4 Dec) | VERIFIED | 3.5.645: «افتكر إن اسمي كريم» then «اسمك كريم» in a fresh session on the same cookie (ENGINEERING.md) | — |
| O-12 | A natural, non-AI voice; Salma and Shakir; spoken conversation (10 Dec 19:06, 11 Dec 21:59) | PARTIAL | voices and talk mode shipped (3.5.133 / 3.5.135); "not AI-sounding" is unmeasured; cloning needs a GPU the project does not have | a blind listen test |
| O-13 | Read files, images and PDFs (4 Dec) | PARTIAL | extraction paths exist; OCR fails, the `tesseract` binary is not in the image (K-007) | two Dockerfile lines |
| O-14 | Code runner (4 Dec) | IMPLEMENTED | `/api/lab/run`, public, 5/min, 20 runs/day per visitor, external executor | one run with its output recorded |
| O-15 | Animation studio driven from the chat (9–10 Dec) | IMPLEMENTED | `/studio`, `/api/animation/*`, `media_probe.py`; Pro 50 / Business 500 a month | one delivered video inspected |
| O-16 | Egypt 2027 game (4 Dec) | DEFERRED | parked by him 13 Dec 12:09 «سيبها»; `/game` → 307 `/game/` (measured) | only on his word |
| O-17 | 100 tools, "like a complete company" (11 Dec 22:22) | PARTIAL | `/tools` lists 28 tools (measured 16:20 by link count) | the next ten, each with a test |
| O-18 | A marketplace / plugins for tools (19 Dec 08:40) | OPEN | nothing in the tree | after O-17 |
| O-19 | Provider failover and limits (19 Dec 08:40; 429s 10 and 16 Dec) | PARTIAL | Gemini primary, Groq fallback, a free pool; no circuit breaker named anywhere in code | the chain with one measured failover |
| O-20 | Fix the security and structure list he pasted (16 Dec 05:15, 19 Dec 08:36) | PARTIAL | shipped 3.5.458–466, 551, 561, 575; still open: 81 `exec(` sites, 24 `globals()[...]` rebindings, base64 modules executed at run time, no CVE scan (K-019) | one embedded module extracted per build |
| O-21 | Deny by default; limits per identity (16 Dec) | VERIFIED | `_ROUTE_DECL` 287 rows: 174 public / 107 session / 6 owner; undeclared path → 404 (`/openapi.json`, `/p/test` measured) | — |
| O-22 | A vulnerability scan page (repeated from 10 Dec) | PARTIAL | `/security` 200 (2,622 B); the scan itself is still «قريبًا» (R-DES-03) | ship it or unlist it |
| O-23 | 2FA, roles, an audit log (11 Dec) | IMPLEMENTED | `/mfa`, `/owner`, `/api/admin/*`; audit head is per process (K-012); `SESSION_SECRET` rotation locks out MFA (K-005) | set `OMEGA_MFA_KEY` |
| O-24 | Fix the cross-user memory leak (15 Dec) | VERIFIED | memory block was cached by message text across users; closed 15 Dec (memory) | a regression test |
| O-25 | Sell services; money to his number; no card (3–4 Dec) | IMPLEMENTED | transfer + owner confirmation, no gateway by design; `SERVICE_CATALOG` in `api.py` | online payment waits on a bank account |
| O-26 | Which wallet number is the right one (16 Dec 08:59 vs 20 Dec 11:39) | VERIFIED | his correction 20 Dec 11:39: «01032861841 ده الصح»; live `/business/guard` serves `01032861841` and no other wallet (16:20) | recorded here; `/memory` still carries the older `01023861841` for the pages until the indexer catches up |
| O-27 | Three plans only — 0 / 299 / 999, no separate prices (11 Dec 21:00) | VERIFIED | live `/plans` serves exactly 0, 299, 999 (16:20) | — |
| O-28 | Price, then agreement, then the transfer number — never in the first message (K-002) | MEASURED-BAD | 16:20 «بكام خطة برو؟» → «برو 299 جنيه في الشهر… الدفع تحويل على ٠١٠٣٢٨٦١٨٤١، وابعت صورة التحويل هنا», 1.35 s. K-002 was UNVERIFIED; it is open at 3.5.647 | one hunk, one live probe |
| O-29 | Free plan 500 messages a day; guests 60 (12 Dec 05:31) | IMPLEMENTED | caps in code; the same reply claims Pro is 1000 a day, a number no document carries | pin the tier caps in one place |
| O-30 | Three business products: guard, books, check (16 Dec 05:36) | PARTIAL | pages live; guard copy now true — 299, daily check only (measured 16:20); delivery is manual (K-023) | the customer-facing alert |
| O-31 | Khamsat / Mostaql selling and client acquisition (3 Dec) | BLOCKED | Mostaql identity verification is his step; no client acquired (memory) | his ID verification |
| O-32 | Facebook promo posts (12 Dec) | REFUSED by owner | «لا متنشرش» 12:35, «واقف متنزلش» 12:41 | — |
| O-33 | Instagram automation (10 Dec) | DEPRECATED by owner | «فكك منه» after a human check | — |
| O-34 | Paid ads | DEFERRED | needs a bank account; judged not worth it (memory) | — |
| O-35 | A full ZIP of the site code (16 Dec 04:54, 19 Dec 08:16) | PARTIAL | delivered 16 Dec at 3.5.457; the 19 Dec request is not confirmed delivered in the record | one archive of `app/` + `docs/` |
| O-36 | Decide technical questions himself; no routine questions (19 Dec 09:45, 20 Dec 12:06) | VERIFIED as a rule | standing; followed in this pass | — |
| O-37 | A central plan and a task ledger **in the repository** — `OMEGA_MASTER_PLAN.md`, `OMEGA_TASK_LEDGER.md` (20 Dec 12:21) | PARTIAL | the content exists in this file and `docs/ENGINEERING.md`; the names he chose do not. §A–§J is the plan half, §K–§O the ledger half | name it as he asked, or add the two pointers |
| O-38 | OMEGA OSINT AI (20 Dec 12:05, 12,903 characters) | OPEN | no `osint` string in the tree | after the truth layer: a module that invents a source is today's defect |
| O-39 | Seven products — Paperwork, Quality Engineer, Site Guardian, Sales Agent, Life Hub, Money Guard, Autopilot (20 Dec 12:09) | OPEN | none in the tree | after O-38 |
| O-40 | Trading Agent with an independent risk engine and paper trading, no withdrawal rights (20 Dec 12:19, «ابده» 12:20) | OPEN | nothing in the tree; his own prompt forbids giving the model order authority | a broker with an official API and a jurisdiction answer before any money path |
| O-41 | OMEGA PROOF: every requirement gets pass / fail / unverifiable with evidence (20 Dec 12:14) | OPEN | the evidence columns here are the manual version; no mechanism exists | it is the same guard the answer layer needs |
| O-42 | Measurable results, no superiority claims, never break what works (20 Dec 16:16) | VERIFIED as a rule | the four phases; phase 0 is this pass | — |
| O-43 | Speed: the 90-second hang (13 Dec 13:57) | PARTIAL | 3.5.265 bounded a reply near 30 s; at 3.5.647 a fact turn took 13.66 s, and 8 of 12 turns carry a 6.2–15.8 s core wait (infra watch, 16:14) | 648, then the floor |
| O-44 | A deploy path that survives the Render minute cap (9 and 16 Dec) | VERIFIED | image built in GitHub Actions, Render pulls it; the `/ready` pair is the proof | whether the hook consumes pipeline minutes is still unproven (K-021) |

---

## L. Evidence inventory of the application

Every line names its evidence. "Measured" means this pass, 16:19–16:21 EET, from Cairo, against `https://omega-ai-z5fx.onrender.com`.

### L1. Working (measured or tested)

- Public pages serve, HTTP 200, 0.09–0.13 s: `/` 107,858 B, `/plans` 33,452, `/tools` 30,689, `/personality` 23,619, `/sites/nakhla` 20,200, `/login` 17,805, `/signup` 41,108, `/services` 16,271, `/contact` 12,137, `/business/{guard,books,check}` 5,462/5,715/5,449, `/code-lab` 4,819, `/security` 2,622, `/privacy` 7,865, `/terms` 6,590.
- The gate holds: `/account`, `/vault`, `/studio`, `/diagnostics`, `/owner` → 302; `/selftest/keys`, `/openapi.json`, `/p/test`, `/api/agentmem`, `/selftest/funnel` → 404.
- `/health` 200 in 0.12 s, `status ok`, `version 3.5.647`, `loop_lag.worst 4.83` over 46 samples, `mem.rss 312.1 MB` of a 512 MB ceiling, `store_conn {stmts 24, built 1}`. `/ready` `{ready true, warming false, uptime_s 763.1, started_at 2026-12-20T14:04:47Z}`.
- One wallet number: `01032861841` on `/`, all three `/business/*` pages and `/contact`. The only other number on those pages is `01273056134` on `/contact` and `/plans` — the WhatsApp line, not a wallet — and `/services` carries neither.
- The guard page's copy is true: «كل 24 ساعة» ×1, «على مدار الساعة» ×0, «كل ساعة» ×0, «تقرير أسبوعي» ×0, `299` ×1.
- Plans: exactly `0`, `299`, `999` on `/plans`.
- `ci_guard.py app ci_baseline.json` → `31 source files, urlopen 107, swallowed exceptions 469, duplicate definitions 3`, PASSED.
- The suite: 25 passed in the image layout (§M).
- No credential-shaped string in `app/` (19 Dec, R-SEC-01); no `.env` in the tree.
- Route table: 287 declared rows, three access classes, three decorated-but-undeclared routes pinned by `tests/test_route_table.py`.

### L2. Half-working (the mechanism exists; the behaviour is not proven)

- **The chat engine** — the product's core. `_webchat_impl_inner` is the longest function in the tree; no test in `tests/` calls it. Three probes today: 13.66 s (fact, no source), 3.15 s (money, invented number), 1.35 s (price, transfer number in the first reply).
- **Search and the source map** — 8 kinds, per-kind sources. Dollar question 2.91 s with CBE figures (live watch 16:14); petrol 27.62 s and an honest refusal (16:15); the fx route still refuses (ENGINEERING.md).
- **The builder (Code Lab)** — builds, edits, publishes; the publish path has never been proven on production (K-004); the content rules shipped in 3.5.563 have not been re-measured there.
- **The store / support bot** — per-key credential rather than a session; isolation tested by hand on 12 Dec, not in CI.
- **The browser service** — two apps, not one: `browser_app.py` 1.5.0 is what is deployed (`/read` `/act` `/shot` `/pdf` `/collect` `/fingerprint` `/health`), and `app/omega_browser_worker.py` serves `/browser-run` + `/browser-health` and is deployed nowhere. The client for the second is embedded in `api.py` (`_EMBED` entry `omega_browser`, line 1877); the caller of the first is `source_map._browser_read`. Measured 1 Jan 06:20 EET: a chat turn asking to open a link does not reach either.
- **Telegram** — router and webhook declared (3.5.647); unsigned POST → 403 `Forbidden`; no real inbound has been delivered.
- **WhatsApp** — allowlist set in the environment; unsigned POST → 403 `Bad signature`; outbound still blocked until Meta business verification.
- **Animation studio** — queue, caps and a validator exist; no delivery inspected in this pass.
- **Memory** — the fast path was proven at 3.5.645; the recall path has a history of silent failures.

### L3. Broken (measured)

- `/robots.txt` → 404 (21 B JSON) and `/sitemap.xml` → 404. There is no handler for either in `api.py`; both are listed as `VERIFIED`, 200, in `FEATURE_REGISTRY.md` F-001 and in `HANDOFF.md` §2.
- A fact question answered with an invented author and `sources: []` (16:20).
- «رقم التحويل كام» answered with an invented government hotline, `sources: []`, 3.15 s (16:20).
- The transfer number in the first reply to a price question (K-002, 16:20).
- OCR: `pytesseract` is installed, the `tesseract` binary is not (K-007, `requirements.lock` header).
- Three routes decorated but undeclared → 404 (K-008).
- `/v1/*` declares `public` with no documented credential (K-014); `GET /v1/chat` → 404 because only `POST` exists.
- Latency: 8 of 12 turns on 3.5.647 carried a core wait of 6.2–15.8 s (infra watch, 16:14).

### L4. Missing

- `migrations/` — 25 `CREATE TABLE IF NOT EXISTS` run inline at boot (K-011).
- A dependency CVE scan (K-019).
- A design-system document and any screenshot-based design check (R-DES-01, R-DES-02).
- A cross-account isolation test (R-SEC-03).
- An answer-quality harness — the 20-question sample lives in a chat log, not in the repo.
- The product set he named on 19–20 Dec: OSINT, the seven products, the trading agent, the marketplace (O-38…O-40, O-18).
- 72 of the 100 tools (O-17).
- A licence record for `app/omega/Cairo-Bold.ttf` (K-020).

### L5. Technical debt

- `app/omega/api.py`: 67,661 lines, 2,051 functions, 24 `globals()[...]` rebindings, 81 `exec(` sites, and base64-encoded modules executed at run time. The code that runs is not the code you can read.
- 41 `test_*.py` / `probe_*.py` files at the repository root: per-version history, not a suite, not in CI.
- 307 `.py` files in the tree, including 25 `api_5xx.py` snapshots of 3.6–3.9 MB each.
- `docs/CHANGELOG.md` ends at 3.5.600; 44 commits named `3.5.6xx` exist. Builds 601–647 are undocumented in the changelog.
- `docs/` is stamped by 3.5.636 and "last re-derived against 3.5.578" while the service runs 3.5.647.

### L6. Security posture

- Deny-by-default route table, 287 rows, three classes; identity-keyed limits because Egyptian mobile CGNAT shares addresses.
- 59 `/selftest` routes sit behind one middleware function; it has been bypassed three times by real bugs (K-022).
- The admin key reaches a write route (422 from the route's own validation, 19 Dec).
- The audit chain head is per process; queued rows are lost on a crash (K-012).
- Body caps 2 MB general / 24 MB upload, enforced while the body is read.
- Secrets: none in the tree; the harness key is issued without being logged.

### L7. Performance, as measured today

| what | value | where |
|---|---|---|
| public page | 0.09–0.13 s | curl, 16:19 |
| `/health` | 0.12 s | curl, 16:19 |
| a fact question | 13.66 s | `/api/webchat`, 16:20 |
| a price question | 1.35 s | `/api/webchat`, 16:20 |
| a petrol question | 27.62 s | live watch, 16:15 |
| loop lag, worst | 4.83 s over 46 samples | `/health`, 16:19 |
| event-loop gap | 637 ms over 683,718 samples | `/health`, 16:19 |
| memory | 312 MB of 512 | `/health`, 16:19 |

### L8. Infrastructure limits (unchanged, and they set the ceiling)

One Render instance, 512 MB, sleeps when idle and is kept awake by a five-minute ping; 500 pipeline minutes a month (exhausted 16 Dec, deploys now through the hook, unproven against the counter); free model providers throttle near ten messages per five minutes; ~80 generated images a day; 750 instance-hours a month for the whole account (K-021).

---

## M. Test baseline — run today, recorded as it came out

Environment: Python **3.12.16** (`uv python install 3.12`), a clean virtualenv, `uv pip install -r requirements.lock -r requirements-dev.txt` (65 s, 87-pin lock, `pytest 9.2.0`). No Docker daemon was available, so the image's own test stage could not be built here.

**1. As documented in `TESTING.md` §7 (a bare checkout):**

```
$ python -m pytest -q
3 failed, 22 passed, 47 warnings in 10.22s
```

The three failures are all `tests/test_lock_matches_environment.py`, and all three have one cause: `LOCK` resolves to `<repo>/app/build-info/requirements.lock` (`conftest.APP_ROOT` is `<repo>/app` in a checkout), and `build-info/` is created only by the image (`Dockerfile` copies `requirements.lock` and `Dockerfile` into `/app/build-info/`).

| test | result | message |
|---|---|---|
| `test_the_lock_is_there` | FAILED | `PosixPath('/workspace/omega-image/app/build-info/requirements.lock')` is not a file |
| `test_every_pin_is_installed_at_that_version` | FAILED | `FileNotFoundError` on the same path |
| `test_nothing_is_installed_that_the_lock_does_not_name` | FAILED | same path |

**2. With the image layout reproduced** (`mkdir -p app/build-info && cp requirements.lock Dockerfile app/build-info/`):

```
$ python -m pytest -q
25 passed, 37 warnings in 4.03s
```

So the suite is green where CI runs it and red where the documented recipe says to run it. The recipe or the test needs one line; today the file is the only place that says so.

**3. The build's own guard:**

```
$ python ci_guard.py app ci_baseline.json
ci guard: 31 source files, urlopen 107, swallowed exceptions 469, duplicate definitions 3
PASSED - nothing new on any of the three rules
```

**4. Not run, and why:**

- the Docker test stage (`docker build --target test`) — no daemon in this environment;
- the eight post-deploy checks in `DEPLOY_RUNBOOK.md` — manual, and two of them write to the live product;
- any load, concurrency or cost test — none exists in the repository;
- any CVE scan — no such step exists (K-019);
- any visual check — no screenshot was taken in this pass.

**5. What the suite covers:** the shell. Importability, the version contract, the public/private boundary, the access table's shape, dependency honesty, the lock. 25 test items across 6 files. **What it does not cover:** a chat turn, a build, a publish, a store write, a payment, a memory round-trip, a search answer, an upload, an animation. Every defect found today (§L3) is in that uncovered half, which is why they were found by probing, not by the suite.

---

## N. Corrections to the record (found in this pass)

These are rows where a document says one thing and the code or the live service says another. Each is a fix to make, not a debate.

| # | The record said | Measured / read | Where |
|---|---|---|---|
| 1 | `/robots.txt` and `/sitemap.xml` serve 200 (`F-001` `VERIFIED`, `HANDOFF` §2) | both **404**; neither has a handler in `api.py`; the only references are path lists and the site-checker that reads *other* sites' files | live 16:19; `api.py` grep |
| 2 | 276 routes (`FEATURE_REGISTRY`, `TESTING`) | **287** declared (174 public / 107 session / 6 owner) | `_ROUTE_DECL`, line 604 |
| 3 | `urlopen` 108 (`HANDOFF` §1) | **107** (`ci_guard`) — the baseline ratchets down only, so 107 is the number to hold | `ci_baseline.json` |
| 4 | The suite runs green from a checkout with `pip install -r requirements.lock` (`TESTING.md` §7) | **3 failed / 22 passed** in a bare checkout; 25 passed only with `app/build-info/` present | §M |
| 5 | The changelog is current | it ends at **3.5.600**; 44 commits `3.5.6xx` exist; 601–647 are not in it | `docs/CHANGELOG.md` |
| 6 | `docs/` describes the state | stamped by 3.5.636, "re-derived against 3.5.578", live **3.5.647** — 69 builds of drift in the prose | stamps in `docs/*.md` |
| 7 | (ENGINEERING draft, open item 6) the chat calls `/browser-run`, "which does not exist" | it exists in the code (`app/omega_browser_worker.py:116`, `/browser-health:122`) and the client is embedded in `api.py` (`_EMBED` `omega_browser`, line 1877). **But the deployed service is a different app**: `browser_app.py` 1.5.0, whose paths were read from its own `/openapi.json` on 1 Jan 06:13 EET and do not include `/browser-run`. So this is not "an older build of the same worker" — it is another worker, and pointing the chat at it needs a client for its routes | measured 1 Jan 06:13–06:20 EET, this pass |
| 8 | K-002 (transfer number before agreement) was `UNVERIFIED` | **confirmed** at 3.5.647: 1.35 s, number and «ابعت صورة التحويل هنا» in the first reply | §K O-28 |
| 9 | The fact guard is "not cut" (open item 4) | **measured**: an invented author, `sources: []`, 13.66 s | §K O-05 |
| 10 | The payment noun may be the fx matcher or the model (hosting agent, 16:07) | this probe favours **the model**: «رقم التحويل كام» produced a fabricated ministry hotline with no source, which no fx branch can produce. The defect is one class — a specific string with no source — in at least three subjects | §K O-01, O-05, O-28 |

---

## O. The next highest-value action

**The truth layer, and it is one mechanism, not three routing rules.** Today three questions produced three different wrong specifics — a book's author, a ministry hotline, a payment instruction — and every one of them is the same shape: *a confident, specific string with no source behind it.* A fourth routing rule would fix one and leave two.

The fix that covers all three is a guard at the finish of the answer path, after the model and before the reply leaves:

1. a fact-shaped claim with no source row → refuse, in the existing three-sentence refusal form (unreachable / discarded / not in our list), rather than answer;
2. a phone-like or number-like string that is not in the source set and not one of the product's own constants (`01032861841`, the plan prices) → drop it or refuse the sentence that carries it;
3. the money path's agreement rule (O-28) belongs in the same place, because it is the same failure: a specific instruction with no agreed precondition.

Then the queued work keeps its order: 648 (the latency cut), 649 (the turn id that names which stage answered), then the fact guard on top of 649's evidence. Two additions to that order, from this pass:

- add `tests/test_public_assets.py` pinning `/robots.txt` and `/sitemap.xml` at 200, or delete those two rows from `F-001` — a `VERIFIED` row that is false is worse than a missing feature (correction 1);
- make the suite's local recipe true (correction 4): either create `app/build-info/` in the test's `conftest`, or point `LOCK` at `requirements.lock` when `build-info/` is absent.

**The rule that was open is now settled, and it is the spec the guard is held to.** Main, 20 Dec 16:22: neither rule wins outright, and they collide in one narrow case — a source was found but its figure could not be verified. There the product answers with what it found and why it will not state the figure, which is what the petrol question already does. It never returns a bare «مش لاقي», because that fails the owner's first rule, and it never states an unverified figure, because that fails the second.

So the guard has **three outcomes, not two**: answered with a source; answered with what was found and no figure; refused in the existing three-sentence form. A fourth outcome — a specific string with nothing behind it — is the one that must become impossible, and it is the one all three failures today produced.

---

## P. What a new session reads first, in order

Sixty seconds, three commands, before any file:

```sh
curl -s https://omega-ai-z5fx.onrender.com/ready; echo; curl -s https://omega-ai-z5fx.onrender.com/ready
cd <repo> && git log --oneline -5 && python3 ci_guard.py app ci_baseline.json
```

The two `/ready` reads must show the same `version` **and** the same `started_at`. A version match with a new `started_at` is a silent restart, not a deploy. Then read, in this order, and stop when the question you came with is answered:

| # | File | What it answers | Do not take from it |
|---|---|---|---|
| 1 | **this file, §N** | where the documents and the service disagree right now | — |
| 2 | **`docs/ENGINEERING.md`** | which builds shipped, the test that proved each, the open queue in order, the lessons that changed the code | the product state; it does not carry the owner's asks |
| 3 | **this file, §K** | what the owner asked for, what state each ask is in, what the evidence is, what the next step is | that a `PARTIAL` row is close to done — most have the mechanism and none of the proof |
| 4 | **this file, §O** | the next highest-value action and the policy it is held to | — |
| 5 | `docs/KNOWN_ISSUES.md` | the defects by severity, with the file and line behind each | the closure states: several rows were closed after 3.5.563 and the file says so per row, but its stamp is 3.5.636 |
| 6 | `docs/TESTING.md` | what runs on every push, what the suite covers, what it never covers | the local recipe — it does not produce a green suite from a checkout (§N 4) |
| 7 | `docs/FEATURE_REGISTRY.md` | entry points per feature | the route count (276 → 287, §N 2) and any `VERIFIED` row without a date |
| 8 | `docs/HANDOFF.md` | the state as of 3.5.628 | its version line: it is a snapshot, not the state |
| 9 | `DEPLOY_RUNBOOK.md` | the deploy procedure, the rollback tags, the eight post-deploy checks | §1's tag table (K-010) |
| 10 | `BUILD_LESSONS.md` | the ten mistakes that cost a build, and what caught each | — read it before writing a patch |
| 11 | `docs/DECISIONS.md`, `docs/PROJECT_CHARTER.md`, `KNOWN-LIMITS.md` | why the shape is what it is, and the long-form limits | — |

Three rules for the reader:

1. **The live number beats every prose version claim**, including the stamp on this file. If `/ready` says 3.5.647 and a document says 3.5.578, the document is describing the past.
2. **A `VERIFIED` row without a date and a measurement is a claim, not evidence.** §N exists because two such rows were false when this pass measured them.
3. **Do not start from a grep.** The monolith will answer any grep with something plausible; `api.py` is 67,661 lines with 24 run-time `globals()[...]` rebindings. Find the feature in `FEATURE_REGISTRY.md`, then the row in §K, then the build in `ENGINEERING.md`, and only then open the code.
