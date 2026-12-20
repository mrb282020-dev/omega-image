# DECISIONS — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.631, generated on top of commit `f9a347c`, 2026-12-20 12:15.** The build stamp is generated. The content below was last re-derived against **3.5.630**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

Each decision: what forced it, what was decided, what it costs, and where it is enforced. A
decision without an enforcement point is a preference, and is labelled as one.

Format: `D-nnn`. Numbers are permanent. A reversed decision keeps its number and gains a
"Superseded by" line — the reversal is itself the record.

---

### D-001 — The version lives in two places, and CI fails when they disagree
**Context.** On 19 Dec a build reported one version on `/health` while its image tag said another;
an hour was lost finding out which was serving.
**Decision.** The first line of the `Dockerfile` (`# version 3.5.xxx`) is the image tag; `VERSION`
in `app/omega/api.py` is what the app reports. `.github/workflows/verify.yml` compares them, and
`build.yml` takes the tag from the `Dockerfile`, never from a branch name.
**Cost.** Two edits per version, and one CI step.
**Enforced by.** `verify.yml` step "the version in the Dockerfile is the version in the app". It
failed a real push today at 08:56:36Z on `build/api-3.5.561` and passed after the fix.
**Status.** In force.

### D-002 — Deny by default: a route that is not in the table is a 404
**Context.** Before 3.5.461 an endpoint could open because someone forgot a gate.
**Decision.** One table, `_ROUTE_DECL` (`api.py:597-884`), gives every route an access class
(`public` / `session` / `owner`) and a per-identity limit. The middleware refuses an undeclared
path with 404 and logs it once. `tests/test_route_table.py` pins the three routes that are
decorated but undeclared so the set cannot grow quietly.
**Cost.** Every new route is two edits (handler + table); forgetting the table means a route that
silently 404s. That is the intended failure direction.
**Enforced by.** `api.py:1381-1400`, `tests/test_route_table.py`.
**Status.** In force.

### D-003 — Limits are keyed on the visitor, not the IP address
**Context.** Egyptian mobile carriers put thousands of unrelated people behind one CGNAT address,
so a per-address limit is a per-carrier limit; and per-IP limits had been both too loose (one
visitor draining the pool) and too tight (a whole carrier refused).
**Decision.** The identity is the signed-in subject or the signed visitor id; the address is only a
coarse ceiling (300/min) and a cap on how many identities one host may mint (60/min).
**Cost.** A cleared cookie is a new identity, so a determined abuser gets a new allowance.
**Enforced by.** `_route_who` (`api.py:950`), `_ROUTE_ADDR_MAX` / `_ROUTE_ID_MAX` (`api.py:946-947`).
**Status.** In force.

### D-004 — Build from the repository, never from the previous image
**Context.** From 3.5.541 to 3.5.549 every build started `FROM` the image before it and inherited
dependencies that existed nowhere in the repo. Five deploys died for reasons nothing in the repo
could explain.
**Decision.** `FROM python:3.12-slim`, `pip install -r requirements.lock`, `COPY app/ /app/`. The
lock was read out of the live image one `dist-info` at a time, so it describes the runtime, not a
wish list.
**Cost.** A dependency added to the code but not to the lock fails the build (which is the point).
**Enforced by.** `Dockerfile`, `tests/test_lock_matches_environment.py` (both directions),
`tests/test_dependencies.py`.
**Status.** In force.

### D-005 — Prove a change at the endpoint, not inside a function
**Context.** The 3.5.551 gate bypass was a `TypeError` escaping `secrets.compare_digest` inside a
helper; a unit test of the helper would have passed. Today's two best findings — a shared key that
could write a GitHub token, and a page promising customers things the client never said — were
both found by measuring the product from outside.
**Decision.** Every version's report names the request it made and what came back. A green build
status is not evidence a change landed (`BUILD_LESSONS.md` §3).
**Cost.** Slower than a unit test, and needs a live or locally-served instance.
**Enforced by.** Practice, recorded in `CHANGELOG.md` per version. Not mechanised.
**Status.** In force.

### D-006 — Reading the self-test tree and writing through it are different rights
**Context.** 59 routes sit under `/selftest`, 11 of them non-GET; behind them are a plan onto an
account, a file into the repo, a GitHub token into the store. A single shared "probe key", handed
out to make a model call, opened all of it.
**Decision.** 3.5.561: the probe key opens nothing here. Reads need the owner session or the
per-boot harness key (`x-omega-harness`, 16 random bytes, never logged). Writes need
`OMEGA_ADMIN_KEY` as a bearer token, and `_admin_ok` fails closed when it is unset or empty — the
old probe-key fallback and the "short key" heuristic are gone. 3.5.563 (branch) lets the admin key
reach a write route at all, in the middleware, outside the try that computes the harness answer.
**Cost.** Until `OMEGA_ADMIN_KEY` is set on the service, `_admin_ok` denies every write under
`/selftest`. That is deliberate: a closed gate, not an outage of anything a customer uses. On the
deployed 3.5.562 the admin key is additionally inert, because the middleware never asks `_admin_ok`
for a write it has already refused — that is the first half of 3.5.563 (see `CHANGELOG.md`).
**Enforced by.** `_harness_ok` (`api.py:3526`), `_admin_ok` (`api.py:3558`), the middleware block at
`api.py:1573-1600`.
**Status.** In force; the OR that lets the admin key through shipped in 3.5.563 (`f3fa770`, live
11:29 EET). It still needs `OMEGA_ADMIN_KEY` set on the service and one endpoint proof (K-006).

### D-007 — The rule is the method, not a list of paths
**Context.** Every previous attempt to enumerate "the dangerous routes" missed one: `/selftest/web`
(3.4.352), the plain `/selftest` (3.4.351), `/selftest/funnel` (undeclared today).
**Decision.** Non-GET under `/selftest` is closed unless `_admin_ok`; a route added tomorrow is
closed until someone opens it on purpose.
**Cost.** A new harness POST needs the admin key in the environment to be testable.
**Enforced by.** `api.py:1590-1600` comment and code (3.5.561).
**Status.** In force.

### D-008 — A merge deploys itself: moving `:latest` plus a Render deploy hook
**Context.** A merge built an image nobody served; the last mile was a person clicking a tag.
**Decision.** `build.yml` pushes `:<version>`, `:sha-<sha>` and `:latest`; Render follows `:latest`;
after the push, and only on a push to `main`, the workflow calls the Render deploy hook. `/health`
is the arbiter, not the step's exit code.
**Cost.** A push to `main` is a deploy. There is no dry-run branch that deploys.
**Enforced by.** `.github/workflows/build.yml` (3.5.560 comment).
**Status.** In force.

### D-009 — No md5 of `api.py` pinned in the build
**Context.** A build that only passes when one file's bytes match a constant cannot build the next
version without editing the constant, and says nothing about whether the image is correct. The md5
was being used as proof of identity where what mattered was that the image boots.
**Decision.** The build compiles `api.py` and imports it, printing the version and the route count.
**Cost.** "Is this the file I meant" is answered by git, not by the image.
**Enforced by.** `Dockerfile` `RUN … py_compile … import omega.api`; `verify.yml` step "the build
file has no secrets and no single-file pins" refuses `md5sum` in the `Dockerfile`.
**Status.** In force.

### D-010 — The English legal documents are public
**Context.** `/privacy/en` and `/terms/en` answered 302 to `/login` for anyone not signed in. A
store reviewer is required to read both.
**Decision.** Both are `public` in the access table and in the first-visit set (3.5.555/3.5.557);
`tests/test_public_pages.py` and `verify.yml` both hold them open, and the login gate's control
case (`/vault` must not be 200) is tested in the same file so opening one did not open the other.
**Cost.** None.
**Enforced by.** `_ROUTE_DECL`, `_ROUTE_FIRST_VISIT`, two tests, one CI step.
**Status.** In force.

### D-011 — The monolith stays; changes are small patches, each with its own gate
**Context.** `api.py` is 64,838 lines with HTML, CSS and JS in string constants; `_core_answer` is
defined twice and re-bound at runtime; behaviour depends on load order.
**Decision.** Do not rewrite. Ship incremental changes, each with a probe that fails on the tree
before the change and passes after. `BUILD_LESSONS.md` §10: never mass-edit the gates at midnight;
batches of four with a test each.
**Cost.** The debt is carried, not paid. Onboarding a new session is expensive, which is what
`docs/` exists to fix.
**Enforced by.** Convention; `ci_guard.py` stops the debt from growing on three specific rules.
**Status.** In force. Revisit only with a written migration plan (R-ENG-01, R-ENG-02).

### D-012 — `ci_guard.py` is a ratchet, not a cleanup demand
**Context.** 469 swallowed exceptions and 108 raw `urlopen` calls exist. Demanding a rewrite of all
of them would block every change.
**Decision.** The baseline records today's count per file; the build fails on the next one and
prints a note when a count drops so the baseline can be tightened in the same commit.
**Cost.** The existing 469 stay.
**Enforced by.** `ci_guard.py` + `ci_baseline.json`. I ran it on `8bcc96e`: 31 files, urlopen 108,
swallowed 469, duplicate definitions 3, **PASSED**.
**Status.** In force.

### D-013 — A client's page may only assert what the client said
**Context.** A real generated page promised «عندنا خيارات نباتية» and «تقدر تحجز طاولة» on the
client's behalf. That is not a content defect; it is the client breaking a promise to his own
customers in his own name, with OMEGA's credit at the foot of the page.
**Decision.** The «ليه تختارنا» cards and the FAQ render only from the brief's own words, or not at
all. `ok_claim` = every word present in the brief, with bare affirmations (نعم، طبعاً، أكيد…) exempt
because they assert nothing alone. The gate must fail on the page that was measured and pass on a
brief that does state the claim — otherwise the fix is indistinguishable from deleting the section.
**Cost.** Some pages lose a section. That is the correct output.
**Enforced by.** `build/api-3.5.563` commit `814a112` (probe: 81 checks, 8 failures on 3.5.562).
**Status.** **Decided, built and deployed** in 3.5.563 (merge `f3fa770`, `/health` 3.5.563 at
11:29:09 EET). Not yet re-measured on production; see K-003.

### D-014 — Documentation rides in with a build, never as a docs-only push
**Context.** A push to `main` re-pushes the image tag and calls the deploy hook. A docs-only push
therefore produces a build of unchanged code and a deploy that changes nothing.
**Decision.** Documentation changes are handed to the next build and land with it.
**Cost.** Docs can lag a deploy by one version; `HANDOFF.md` states which version the docs describe.
**Enforced by.** The build/deploy path in D-008. This is an instruction from the owner's session,
not a rule the repository can check.
**Status.** In force.

### D-015 — One transfer number
**Context.** Two numbers have been in play: the chat quotes `01032861841`, and an older wrong value
`01023861841` was once served on the product pages.
**Decision.** `01032861841` is the only wallet a customer is shown. `DEPLOY_RUNBOOK.md` §8 makes
"the old host still serving `01023861841`" a failed deploy.
**Cost.** None.
**Enforced by.** Measured today: `/`, `/business/guard`, `/business/books`, `/business/check`,
`/contact` serve `01032861841` and nothing else as a wallet.
**Status.** In force.

### D-016 — Free tier only, no card
**Context.** The owner has no card and no bank account, and said so repeatedly.
**Decision.** Every service must be free and card-less. Render, GHCR, Neon, Brevo, Cloudflare,
GitHub Actions on a public repo.
**Cost.** The free Render instance sleeps and needs `keepwarm.yml`; the browser service is a second
instance that sleeps when idle; Render's included pipeline minutes are a hard ceiling when a build
runs on Render, which is why images are built in Actions and Render only pulls them.
**Enforced by.** The architecture. A card-gated service is a blocked requirement, not a purchase.
**Status.** In force (owner's limit, MP-§1).

### D-017 — Payment is a manual transfer the owner confirms
**Context.** No gateway is available without a commercial register or bank account.
**Decision.** The customer transfers to the wallet, sends the transaction number, the owner
confirms, the service is activated. No page may imply the site can cancel or refund a payment it
never took.
**Cost.** Activation is manual; nothing turns a confirmed payment into an active watch (K-001).
**Enforced by.** `KNOWN-LIMITS.md` "Account deletion" and the wording on the product pages.
**Status.** In force (owner's decision, 4 Dec 2026).

### D-018 — Two services: the site and the browser
**Context.** The site image must not import `playwright`; the browser worker needs it.
**Decision.** `Dockerfile` for the site, `Dockerfile.browser` for a separate Render service that
sleeps when idle. `tests/test_dependencies.py` allows exactly one absent import, `playwright`, and
asserts the allowance has not grown.
**Cost.** A ~30 s cold start on the browser service.
**Enforced by.** `tests/test_dependencies.py::test_every_third_party_import_is_installed`.
**Status.** In force.

### D-019 — An unbuilt service that takes money outranks a wrong number
**Context.** Two defects of different kinds: a page serving a wrong transfer number, and a page
selling hourly monitoring plus a weekly report that the code does not do.
**Decision.** Severity is set by what the customer loses. A wrong number costs a transfer; a paid
service that does not exist costs trust after the money has moved. The second is fixed first.
**Cost.** The guard page must either be built or stop being sold.
**Enforced by.** `KNOWN-LIMITS.md` severity note; `KNOWN_ISSUES.md` K-001.
**Status.** Decided; **not yet acted on**.

### D-020 — The audit log is append-only in the database, and chained per process
**Context.** A record that can be edited is not a record.
**Decision.** `omega_audit` has a trigger that raises on UPDATE/DELETE; rows carry `prev`/`hash`;
addresses are stored as a salted short hash. The chain head is in process memory.
**Cost.** Two instances against one audit table would report false breaks (K-006), and queued rows
are lost if the process dies (K-007). Both are documented rather than hidden.
**Enforced by.** `_ROLE_DDL` (`api.py:59150+`), `_audit_hash`, `_audit_addr_hash`.
**Status.** In force, with the two limits accepted in writing.

### D-021 — `/business/guard` sells the daily check at 299, and the hourly tier is deferred
**Context.** The page sold, at 499 EGP/month, hourly monitoring, a weekly Arabic report and instant
exposure alerts. The code creates one kind of job, `page_change`, every 24 hours, and nothing turns a
transfer into a watch (K-001). The owner was asked to choose between selling the daily version and
stopping the sale; he answered that this class of decision is not his, so it was taken here.
**Decision.** The page sells the check that exists — a page read every 24 hours and an alert when it
changes — at **299 EGP/month**, and the page copy states exactly that. The hourly tier and the weekly
report are deferred, not deleted: each comes back with the wording that matches it once it is
measured at the endpoint. A page that sells nothing to avoid a lie is the other failure, so the
product stays on sale with a real sentence.
**Cost.** 200 EGP/month of headline price, and a manual relay until K-023 is built. A customer
already on the product must not be downgraded silently — checked: there is no subscription record,
no payment on the page, and no activation path, so nobody is on it.
**Enforced by.** `_PRODUCTS["guard"]`, the `SERVICE_CATALOG` row and the `/services` card in
`app/omega/api.py`; the absence of «على مدار الساعة», «كل ساعة», «تقرير أسبوعي» and «كل أسبوع» on
the rendered page is a gate, not a promise.
**Status.** In force in 3.5.564.

### D-022 — Leaving never depends on our cleanup succeeding
**Context.** On 19 December one failing purge step meant the account was retained by design: the
customer asked to be deleted, the deletion did not complete, and nobody was told. Fail-closed reads
as the careful choice and is the wrong one here, because the person carrying the cost of our bug is
the person trying to leave.
**Decision.** A customer's ability to leave must never depend on our cleanup code succeeding. When
the purge fails repeatedly, the account row is removed anyway, the customer is told it is gone, and
whatever is left behind is our cleanup problem with an alert attached to it - not theirs.
**Cost.** Orphaned rows that a later sweep has to find, and an alert that has to be read. Both are
ours; neither is a reason to hold someone's account hostage to a failed job.
**Enforced by.** The deletion path and its retry ceiling in `app/omega/api.py`; the account row is
removed before the purge result is known, and the leftover is recorded for the sweep.
**Status.** In force from 3.5.631.

