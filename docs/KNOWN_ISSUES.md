# KNOWN ISSUES — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.633, generated on top of commit `6c20558`, 2026-12-20 12:31.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

Open problems, by what they cost. Severity is set by the owner's own ordering: a paid promise the
code does not keep outranks a wrong number, and a wrong number outranks a slow page.

| severity | means |
|---|---|
| **S1** | money or trust: a customer can pay and receive nothing, or be told to pay at the wrong moment |
| **S2** | a promise a customer can see that the system does not keep |
| **S3** | a defect: something is broken or misleading for an operator or a reader |
| **S4** | debt or a known ceiling, carried on purpose |

`KNOWN-LIMITS.md` at the repository root remains the long form for deletion, the audit chain, MFA,
the brief gate and the publish path. This file is the index, with severity and current status.

Measured 19 Dec 2026 against live `3.5.563` unless an entry says otherwise (most entries were
measured on 3.5.562 minutes before 563 deployed; nothing here depends on the difference, and where
it might, the entry says which version it was measured on).

---

## S1 — money and trust

### K-001 · `/business/guard` sells a service that does not exist
**What.** The page sells, at 499 EGP/month: «موقعك تحت عين طول اليوم»، «بنتابع موقعك على مدار
الساعة»، «أول ما يقع بيوصلك تنبيه على واتساب»، «كل أسبوع تقرير بالعربي»، «لو ظهر مفتاح أو كلمة سر
مكشوفة … بنبلغك فورًا», paid by transfer to `01032861841`.
**What the code does.** The jobs manager supports one kind, `page_change`, and the only creator of
one is the chat tool, at `every_hours: 24` (`api.py:7639`). No hourly check exists. No weekly digest
is built or sent. Nothing turns a confirmed transfer into an active watch.
**Evidence.** Live page text measured 19 Dec 11:26 EET; `api.py:7639`; `KNOWN-LIMITS.md`
"`/business/guard` sells a service that does not exist".
**Impact.** A customer who transfers 499 today receives nothing automatic, and the site told him he
would.
**Fix, cheapest first.** (a) Change the page to what exists — a daily page check, with the alert
path verified before the page sells it — and stop taking money until it is wired; or (b) build the
digest and the purchase→watch path, which is days, not hours. (a) is the honest fix today.
**Decision.** Taken by the operating agent on 19 Dec 11:32, not by the owner: (a), at 299 EGP/month,
and the hourly tier and the weekly report are deferred until each is measured at the endpoint
(D-021). The owner's instruction is that this class of decision is not his to answer.
**What 3.5.564 changed.** The page, the chat's price row (`SERVICE_CATALOG`) and the `/services`
card now state the daily check only: «صفحتك تتفحص كل 24 ساعة، وأول ما تتغير بيوصلك تنبيه», «299
جنيه … في الشهر». The four false claims — «على مدار الساعة», «كل ساعة», «تقرير أسبوعي», «كل أسبوع
تقرير بالعربي» — are gone from the page, and a rendered check confirms their absence.
**Still open after the copy fix.** Nobody is on the guard product today: the page takes no payment
(`مفيش دفع على الصفحة`), an order is a support message, and no code path writes a guard subscription
or activates a watch from a transfer. So the copy is now true and the delivery is still manual —
recorded as K-023.
**Status.** Closed for the false claim in 3.5.564; the delivery path stays open as K-023.

### K-023 · The guard watch has no per-customer delivery path
**What.** The daily check is real (`background_job_create`, kind `page_change`, `every_hours: 24`),
but the only creator is the chat tool, and a job is created on the account of whoever asked. A
customer who orders the guard gets no watch of his own: the owner creates one from his own chat, the
alert arrives to the owner, and the owner relays it. Nothing turns a confirmed transfer into an
active watch, and there is no per-customer schedule or delivery address in the store.
**Evidence.** `api.py:7648` is the only `background_job_create` call; `background_job_list` scopes
jobs to `cid` (`api.py:7624`); `/business/guard` takes no payment and its order form posts to
`/api/support` as a message (`_PRODUCT_FORM`).
**Impact.** The page at 299 is now honest about the check, and the service is deliverable by hand
for a few customers. It does not scale, and a customer who is not relayed to receives nothing.
**Fix.** A subscription row per customer, a delivery address, and a worker that notifies the customer
rather than the owner — the same shape the deferred hourly tier needs (D-021).
**3.5.566.** The order now activates: `POST /api/guard/order` writes a `pending` row and
`POST /api/guard/confirm` (admin key) creates the 24h `page_change` job and records its id.
What remains is the delivery address: the alert still reaches the owner, who relays it.
**Status.** Open, S2, narrower: the activation exists, the customer-facing alert does not.

### K-002 · A price question hands out the transfer number before agreement
**What.** «بكام خطة برو؟» was answered, in 0.03 s, with the price **and** the wallet number and
«ابعت صورة التحويل هنا». The system template says the number is said only after the client agrees
to the price, never in the first message.
**Evidence.** Recorded in `KNOWN-LIMITS.md` ("A price question hands out the transfer number before
agreement"), specimen on the thirteen-hunk build. **Not re-measured today** — no chat turn was sent
from this session, so the current live behaviour is `UNVERIFIED`.
**Impact.** A stranger who asked a question gets a bank instruction in reply. It reads as asking for
money before there is an agreement.
**Fix.** Price, then «تحب أفعّلهولك؟», then the number on agreement. No hunk until the copy is
decided, per the existing note.
**Decision needed from the owner.** Yes — the wording.
**Status.** Open, S1.

---

## S2 — promises a customer can see

### K-003 · Live pages still assert things the client never said
**What.** The builder's feature cards and FAQ were generated from plausibility, not from the
brief. A real page promised «عندنا خيارات نباتية» and «تقدر تحجز طاولة» for a kashary restaurant
that said neither.
**Where the fix is.** Deployed in `3.5.563` (merged as `f3fa770`, `/health` `3.5.563` at 11:29:09
EET). The rule is in the code; **its behaviour has not been re-measured on production**, because no
build was submitted to the live service from the session that wrote this file.
**Evidence.** `DECISIONS.md` D-013; the probe fails 8 checks on 3.5.562 and passes 81 on 3.5.563.
**Impact.** The client breaks a promise to his own customers in his own name, with OMEGA's credit on
the page.
**Fix.** Merge 563, let the build deploy itself, then re-measure the same brief on the live service.
**Status.** Fixed in code and deployed; open until the same two briefs are run on the live service
and the pages are read.

### K-004 · The publish path has never been proven on production
**What.** The end-to-end walk (a real build, a person approving, the publish, a fetch signed out
with no cookie, a canonical matching the address) ran against a local instance on the 3.5.533 tree.
No client URL has been served by production.
**Evidence.** `KNOWN-LIMITS.md` "The publish path is proven locally, not on production".
**Impact.** The product's central promise — "you get a link you can hand to customers" — rests on a
local test.
**Fix.** Publish one real page on the live service, fetch it signed out, record the URL.
**Status.** Open, S2.

### K-005 · Rotating `SESSION_SECRET` locks out every MFA account
**What.** The TOTP secret is sealed with `OMEGA_MFA_KEY` when set, `SESSION_SECRET` otherwise.
Rotating `SESSION_SECRET` while accounts have a factor makes every sealed secret unreadable.
**Evidence.** `KNOWN-LIMITS.md` "MFA, from 3.5.529".
**Impact.** Lockout, recoverable only through the recovery email route.
**Fix.** Set `OMEGA_MFA_KEY` explicitly before the first enrolment and rotate the two separately.
**Status.** Open, S2 (operational; no code change required, a configuration rule).

---

## S3 — defects

### K-006 · The admin key cannot reach a write route on the live service
**What.** 3.5.562 made the admin key the only write credential under `/selftest` and made
`_harness_ok` refuse the probe key. But the middleware still asks only `_harness_ok` before the
write check, so a request carrying only the admin key is refused at the first gate and `_admin_ok`
never runs.
**Evidence.** `api.py:1573-1600` on `main`; the fix is the first half of `build/api-3.5.563`
(`ba5340b`), proven locally at the middleware: `gh-token` + admin key → 422 (the route's own
validation), no credential → 404.
**Impact.** The admin key is inert on production; an operator who sets it and expects it to work
will conclude the key is wrong.
**Fix.** Shipped in 3.5.563. Still needs `OMEGA_ADMIN_KEY` set on the Render service and one
endpoint proof on production (422 from the route's own validation, not 404 from the gate).
**Status.** Code deployed; operational verification pending the key.

### K-007 · OCR does not work: the binary is missing
**What.** `pytesseract` is in `requirements.lock`, the `tesseract` binary is not installed.
**Evidence.** `requirements.lock` header; `README.md`.
**Impact.** Any image-OCR path fails at run time.
**Fix.** Add `tesseract-ocr tesseract-ocr-ara` to the `Dockerfile` (the exact lines are written in
`requirements.lock`). Not done because 3.5.557 changed how the image is assembled, not what it can
do.
**Status.** Open, S3.

### K-008 · Three routes are decorated but undeclared, so they 404
**What.** `GET /api/agentmem`, `GET /selftest/funnel`, `GET /selftest/warm`.
**Evidence.** `tests/test_route_table.py::UNDECLARED_TODAY`, which pins the set so it cannot grow.
**Impact.** Three features that exist in code are unreachable. `/api/agentmem` is the agent memory
read path.
**Fix.** Give each an access class — a behaviour change, so it belongs in its own version, not in a
build commit.
**Status.** Open, S3.

### K-009 · The documentation disagrees with the code
**What.** `README.md` says "at 3.5.557", 64,135 lines and 471 swallowed exceptions. Measured today:
`VERSION = "3.5.563"`, 64,867 lines, 469 swallowed exceptions (`ci_guard.py`).
**Evidence.** `README.md` vs `app/omega/api.py:71`, `wc -l`, `ci_guard.py` run on `8bcc96e`.
**Impact.** A reader trusts a number that is two versions old. This is the exact failure this
`docs/` set exists to prevent, in the file that was supposed to prevent it.
**Fix.** Make `README.md` link here for state and stop carrying a version claim of its own, or
update it in the same commit as every version bump.
**Status.** Open, S3.

### K-010 · The deploy runbook's §1 table is stale
**What.** It says live tag `3.5.498`, target `3.5.537`. Live is `3.5.563` and deploys are automatic.
**Evidence.** `DEPLOY_RUNBOOK.md` §1 vs `/health`.
**Impact.** A tired person following it at 2am looks for a tag that is 64 versions old and may
believe the service is behind.
**Fix.** Replace the table with "check `/health`" plus the service ids, which do not change.
**Status.** Open, S3.

### K-011 · No migrations; 25 tables are created inline
**What.** `api.py` carries 25 `CREATE TABLE IF NOT EXISTS` statements and a trigger definition, run
at boot. There is no `migrations/` directory and no versioned schema.
**Evidence.** `grep -c "CREATE TABLE IF NOT EXISTS" app/omega/api.py` → 25.
**Impact.** A schema change is a code change with no reviewable history and no ordered rollback.
**Fix.** R-ENG-02 in `IMPLEMENTATION_PLAN.md` phase 3.
**Status.** Open, S3.

### K-012 · The audit chain head is per process, and queued rows are lost on a crash
**What.** Two instances against one audit table would each keep their own head and report false
breaks. Rows are batched before the write, so a process death loses them.
**Evidence.** `KNOWN-LIMITS.md` "Audit log (3.5.528)".
**Impact.** The audit view is not trustworthy while two instances run; completeness is not
guaranteed.
**Fix.** Write the row before the action it records if completeness ever has to be guaranteed; do
not run two instances for longer than it takes to prove the new one.
**Status.** Open, S3 (accepted, in writing).

### K-013 · A deleted account leaves its animation file behind
**What.** The row that names the mp4 goes with the account; the object itself is not deleted.
**Evidence.** `KNOWN-LIMITS.md` "Account deletion".
**Impact.** Unreachable but present storage; a privacy answer must say so (the privacy page does).
**Status.** Open, S3 (accepted).

### K-014 · `/v1/*` has no documented credential
**What.** Seven routes (`/v1/chat`, `/v1/tasks`, `/v1/tasks/run-next`, `/v1/tasks/{id}`,
`/v1/approvals`, `/v1/approvals/{id}/decision`, `/v1/proposals`) are declared `public` in the access
table. What authenticates a caller is not written anywhere.
**Evidence.** `_ROUTE_DECL`; no mention in `README.md`.
**Impact.** Either they are open (a cost hole) or they need a credential nobody documented (an
integration nobody can build). Both are bad, and the answer is not in the repository.
**Fix.** Decide and write it: if they are open, they need a limit and a reason; if not, they need a
class and a credential. `R-ENG-03`.
**Status.** Open, S3 — needs a decision.

### K-015 · The brief gate is exactly as complete as its 13-item list
**What.** The verdict measures thirteen requirements (menu, prices, hours, WhatsApp, phone, address,
map, contact form, social links, images, reviews, FAQ, delivery). A brief that names something
outside the list gets no question for it.
**Evidence.** `KNOWN-LIMITS.md` "The brief gate is as complete as its list".
**Impact.** A missing thing outside the list is silently absent from the page.
**Fix.** Adding a requirement is two edits (`_CL_BRIEF_REQS` and `_cl_question_for`).
**Status.** Open, S3 (accepted; grows by decision).

### K-016 · Undo reaches back five publishes, not further
**What.** A publish record keeps the five pages it replaced; a sixth publish pushes the oldest out.
**Evidence.** `KNOWN-LIMITS.md` "Five replaced pages per publish record".
**Impact.** Not a version history. Covers a bad edit or two.
**Status.** Open, S3 (accepted).

---

## S4 — debt and ceilings

### K-017 · The monolith and its load-order dependence
**What.** `api.py` is 64,838 lines; HTML, CSS and JS are string constants; `_core_answer`,
`_services_html` and `_ar_norm` are each defined twice and re-bound by assignment; behaviour
depends on load order.
**Evidence.** `ci_baseline.json` "duplicates"; `ci_guard.py` run today; `README.md` "What is known to
be wrong".
**Impact.** Every change is riskier than it should be, and onboarding costs a session.
**Fix.** No rewrite (D-011). Extract one module at a time behind a test, starting with the answer
engine.
**Status.** Open, S4 (accepted).

### K-018 · Test coverage is the shell only
**What.** 17 test functions; 5 of 39 features touched by them.
**Evidence.** `TESTING.md` §2–3.
**Fix.** `IMPLEMENTATION_PLAN.md` phase 2.
**Status.** Open, S4.

### K-019 · Nothing scans dependencies for known vulnerabilities
**What.** `requirements.lock` is pinned and CI proves it matches the image, but no step runs
`pip-audit` or a Dependabot check.
**Evidence.** `.github/workflows/*.yml` — no such step.
**Impact.** R-SEC-07 is `NEW`, not met.
**Status.** Open, S4.

### K-020 · A bundled font with no recorded licence
**What.** `app/omega/Cairo-Bold.ttf` (284 KB) ships in the image and renders Arabic text on
generated images. Its licence is not recorded in the repository.
**Evidence.** the file exists; no licence file or note in the tree.
**Impact.** R-IP-01 cannot be answered from the repository. Cairo is published under the SIL Open
Font License, which permits commercial use and embedding — but that must be written down with the
source, not assumed.
**Fix.** Add `docs/LICENSES.md` with the font's licence text and a row per dependency family.
**Status.** Open, S4.

### K-021 · Free-tier ceilings are the product's real capacity
**What.** One Render instance (512 MB, sleeps when idle, kept awake by a five-minute ping), free
model providers that throttle around ten messages per five minutes, ~80 generated images a day,
500 pipeline minutes a month, and a deploy path that stops when those minutes are gone.
**Evidence.** `README.md`, `keepwarm.yml`, `DEPLOY_RUNBOOK.md` §6, `KNOWN-LIMITS.md`. The pipeline
counter read 500/500 with no card on 16 December and disabled the Manual Deploy button; deploys
today run through the deploy hook, and whether that path consumes the counter is unproven — read
it before and after the next deploy rather than assuming either way.
**Impact.** Two concurrent customers can exhaust the model pool; a busy day closes the door on
everybody.
**Fix.** No free card-less capacity exists (a recorded finding). The honest fix is demand control
and a paid provider once there is income.
**Status.** Open, S4 (accepted).

### K-022 · 59 self-test routes hang off one gate function
**What.** Every route under `/selftest` is declared `public` in the access table and relies on a
single in-middleware check. That check has been bypassed three times by real bugs: the plain
`/selftest` route in 3.4.351, `/selftest/web` in 3.4.352, and the non-ASCII header in 3.5.551.
**Evidence.** `_ROUTE_DECL` (59 rows, class `public`); `api.py:1573-1600` comments; today's live
probe `/selftest/keys` → 404.
**Impact.** One function stands between the internet and 11 write routes. It is fail-closed today
and has failed closed correctly since 3.5.551, but the shape invites the next bypass.
**Fix.** Give the tree its own access class (`harness`) so the table says what the code means, and
the middleware has no special case to get wrong.
**Status.** Open, S4.

---

## Closed today (19 December), kept as the record of what the class looks like

| what | closed by | evidence |
|---|---|---|
| A non-ASCII `x-omega-harness` header raised `TypeError` inside `secrets.compare_digest` and the exception opened the gate it guarded — `/selftest/auth` answered with the account table to an unauthenticated caller | 3.5.551 | compare as bytes, gate moved outside the try, fails closed |
| The shared probe key — handed out to make a model call — opened all 59 `/selftest` routes, including eleven POSTs that write a file, a GitHub token and a plan | 3.5.561 | `_harness_ok` refuses the probe key; `_admin_ok` fails closed when unset; endpoint proof on 3.5.562 |
| A built client page carried OMEGA's own number instead of the client's | 3.5.561 | `_cl_phone_ok`; control: a real client number renders in both `tel:` and schema |
| A built client page asserted claims the client never made (vegetarian options, table booking, "fast service") | built on 3.5.563 | probe: 8 failures on 3.5.562, 81 passes on 3.5.563, control brief still renders its own claim |
