# REQUIREMENTS — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.634, generated on top of commit `e82233d`, 2026-12-20 13:19.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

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
