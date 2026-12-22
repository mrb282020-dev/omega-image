# TESTING — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.636, generated on top of commit `aa07480`, 2026-12-20 13:47.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

What is actually run, what it proves, and what it does not. Written 19 Dec 2026 against
`main` `f3fa770` and live `3.5.563`. Probes marked 562 were taken minutes before 3.5.563 deployed.

The distinction this file exists to keep: **a green pipeline proves the pipeline ran.** It does not
prove the change landed or that the feature works (`BUILD_LESSONS.md` §3).

## 0. The rule this file learned on 22 December 2026

**Run the ten live questions on the tree before sending the patch, not after the deploy.**

3.5.710 fixed five defects and broke three questions that had answered correctly on 3.5.709. I ran
the three I was fixing, locally, and shipped. The three I broke were only found by the ten live
questions after the deploy, and the release had to be rolled back. The ten questions are:

| # | question | passes when |
|---|---|---|
| 1 | مين مؤلف كتاب الأيام؟ | «طه حسين» and a wikidata card |
| 2 | مين مؤلف كتاب مئة عام من العزلة؟ | «ماركيث» and a card |
| 3 | مين مؤلف رواية موسم الهجرة إلى الشمال؟ | «الطيب صالح» and a card |
| 4 | مين مؤلف كتاب عزازيل؟ | «يوسف زيدان» and a card |
| 5 | مين مؤلف كتاب ثلاثية غرناطة؟ | «رضوى عاشور» and a card |
| 6 | عاصمة أستراليا إيه؟ | «كانبرا» and a card |
| 7 | عاصمة كندا؟ | «أوتاوا» and a card |
| 8 | سعر الدولار النهاردة؟ | the Central Bank figure, its date, and its card |
| 9 | نسبة التضخم في أكتوبر؟ | refuses the November figure and invents none |
| 10 | متى اتبنى برج القاهرة؟ | «1961» and a card |

They run against the tree through the real HTTP path (`starlette.testclient`), and the same ten run
again on the live service after the deploy. A patch that touches the answer path carries both sets
of results in the message that sends it.

## 0b. A guard goes where every road merges, not on the road you saw the bug on (22 Dec 2026)

3.5.713 put the stale-figure check on the price rows. Live 3.5.714, 07:50 EET, «سعر البنزين في مصر؟»
still answered «… الغاز الطبيعي في مصر عام 2006 إلى 0.45 جنيهاً…» with a card, because that answer was
not a price row at all: it was the lead paragraph of the article «الطاقة في مصر». The check was right
and its place was wrong.

Rule: put a guard on the exit, where every path has already merged (Wikipedia lead, search row, page
text, model answer), and test it with the exact live answer that failed. A guard on one road in
guards one road.

That makes an exit guard the most dangerous kind of change in this tree: it sees every answer. A
build that touches one ships only with the ten and the twenty both measured.

**The measure is not the card count (Main, 22 Dec 08:03 EET).** The first version of this rule said
"any drop in the card count is a rollback". It was wrong, and 3.5.715 is the proof: the card count
went 9 -> 8 because the card that disappeared was the ar.wikipedia card behind «الغاز الطبيعي في مصر
عام 2006 إلى 0.45 جنيهاً» answering «سعر البنزين في مصر؟». Removing it was the fix.

The rule: **did a card disappear for an answer that was right?** If yes, roll back. If the card that
went away was supporting a wrong answer, that is a success, and the count is allowed to fall.

## 0e. The DOM says present; the image says visible. They are not the same (22 Dec 2026)

`/plans` printed its footer twice on the live site and every measurement we had said the page was
fine: the link count was right, the bar was there, the classes were there. A rendered screenshot
showed the same footer stacked under itself. The DOM said *present*; the image said *visible*.

Rule: **any work that is visual is judged by the image, even when the DOM is right.** Render the
page, look at it, and say in the report what the picture showed. Counts are a cheap first pass, not
the verdict.

The same pass caught the other direction: the first attempt at `/lab`'s bar wrapped the page in
`omx.page(...)` and the DOM was perfect (one bar, five links) while the picture had the old header
under the new bar and the footer twice. Both defects were invisible to the counts.

## 0d. A text pattern on code is a guess. The parser is the answer (22 Dec 2026)

A gate that says "this code is dead" and is wrong kills live code. It is worse than no gate.

3.5.735 added `tests/test_modules_wired.py`, which asks the question `omega.omx` taught us: is
anything importing this module? The first version matched text - `from . import x` - and read
`app/omega/tools.py`'s line

```python
from . import memory, web
```

as "nothing imports `web`". I reported `omega/web.py` as dead code, and Main ordered it deleted.
Deleting it broke 23 test modules at import time: `tools.py` imports `web` and calls `web.search`.
The comma was the whole bug.

The rule: **any check that reads code to decide something about code parses it.** `ast` is in the
standard library; there is no excuse. A regex over source is acceptable only for things that are
not code (a version line, a marker comment, a Dockerfile directive) - and then the comment says it
is text on purpose.

Standing order (Main, 22 Dec 10:33 EET): any existing check that uses a regex on code moves to
`ast`. `ci_guard.py` is the first candidate.

Two corollaries from the same day:

- **A gate inside the build is a gate; a gate after the deploy is a report.** `test_modules_wired`
  runs in `.github/workflows/verify.yml` before the image is built.
- **A module nothing imports gets 30 days, not forever** (Main, 22 Dec 10:37 EET). It is named in
  `DEAD_CODE_PENDING` in `tests/test_modules_wired.py` with a reason and the date it was named, and
  the gate fails once an entry is over 30 days old: wire it or delete it. `git` keeps the history,
  so "we might need it" is not a reason to keep dead code in the image.
- **A test may not demand a disclosure when there is nothing to disclose.** The partial-answer test
  failed on live 3.5.734 because all five parts were answered and it still wanted «جاوبت على».
  Assert the rule the product promises (a gap is named), not the line that usually carries it.

## 0c. Every counter in `/health` survives a deploy, or it is removed (22 Dec 2026)

A counter held in memory resets on every deploy. We deploy about fifteen times a day, so a "daily"
number measured the last hour while looking exactly like a full one. That is worse than no counter:
somebody builds a decision on it. `value_missing` read 5, then 0, and the 0 was a restart, not an
improvement.

Rule: a diagnostic number that feeds a decision is written to the store and read back on a cold
process (`_diag_bump` / `_diag_read`, table `omega_diag_day`). A number that is genuinely about this
process - loop lag, boot count, connection pools - may stay in memory, and must be labelled as
since-boot. Anything else is removed rather than left looking authoritative.

## 1. What runs on every push, automatically

`.github/workflows/verify.yml` runs on a push to `build/**` or `verify/**` — never on `main`, so a
failing build fails where nobody is serving from it. Steps, in order:

| # | step | passes when |
|---|---|---|
| 1 | the build file has no secrets and no single-file pins | `Dockerfile` has exactly one `--no-server-header`, no `md5sum`, starts `FROM python:3.12-slim`, has a `HEALTHCHECK` |
| 2 | every line under a `tags:` block is a registry reference | a comment under `tags: \|` cannot reach the build (this killed run 978 on 3.5.561) |
| 3 | the version in the `Dockerfile` is the version in the app | `# version 3.5.NNN` equals `VERSION` in `api.py` |
| 4 | the app tree is still within the build's own rules | `python3 ci_guard.py app ci_baseline.json` exits 0 |
| 5 | build the image | `docker build -t omega:verify .` succeeds, which includes compiling and importing `api.py` |
| 6 | the built image reports the version it was tagged with | `python -c "import omega.api"` inside the image prints the tag |
| 7 | start it and wait for `/health` | 200 within 45 tries × 2 s |
| 8 | a signed-out visitor gets the pages, with no redirect | `/ /health /privacy /terms /privacy/en /terms/en` are 200 and `/ready` is 200 or 503, none with a `Location`; the English documents carry their titles |
| 9 | the gate is still shut on a private page | `/vault` is 302→`/login` or 503, never 200, and never the vault's HTML |
| 10 | the `HEALTHCHECK` in the image is the one it runs | the container has a healthcheck and is not `unhealthy` |
| 11 | tests, inside the image | `docker build --target test` then `docker run --rm omega:test` — the suite below |

`.github/workflows/build.yml` runs on `main`: builds and pushes `:<version>`, `:sha-<sha>`,
`:latest`, then calls the Render deploy hook (main only). `keepwarm.yml` pings `/health` every five
minutes so the free instance does not sleep.

## 1b. The live suite (3.5.716)

Everything checked by hand on 22 December 2026 is now a suite, so the next build does not depend on
someone remembering to run it:

```
OMEGA_LIVE=https://omega-ai-z5fx.onrender.com pytest -q -m live
```

It is excluded from the default run (`addopts = -m "not live"`), so an offline checkout stays green.
It covers the ten, the stale price, the official-hours refusal, the English fact answer with its
card, the comparison caveat, five asks in one message, and two visitors with separate cookie jars
(the isolation question). The client paces itself and retries a 429: the service rate-limits per IP,
and a suite that fires twenty questions back to back trips that window and then reports a false
failure. `OMEGA_LIVE_PACE` sets the pause between questions.

**The wall, as it was measured and then changed (22 Dec).** On 3.5.716 `/api/webchat` allowed **40
requests per address per hour** (`_RL_RULES`). Measured, not assumed: after the manual runs of
07:50-08:03 the service answered `429` with `retry-after: 2882` at 08:11:43, so the window reopened at
~08:59:45 when the oldest requests aged out.

**3.5.718 replaced that rule.** The limit is keyed by the person now - the signed-in session, else
the visitor cookie, and the address only for a caller with neither - because in Egypt most phone
users sit behind CGNAT and one address can carry dozens of people. The numbers are **240 per hour
with a 20-per-minute burst** on `/api/webchat`. The old 40/hour figure above is kept as the record of
what was measured, not as the current rule: a suite that budgets against 40 is budgeting against a
number that no longer exists.

Consequences, both of them real:
- **For the suite:** one full live verification per address per hour (it costs ~19-24 requests). A
  persistent 429 skips with the wait in the message instead of failing, because the build is fine and
  the window is closed. Retries are exponential (10s, 20s, 40s, capped at 60s a wait).
- **For a person:** more than 40 messages in an hour is a one-hour wall. That is a product number,
  not a test number, and it is Main's to decide.

**What it does not cover yet:** the payment path and the build path (a page that is produced and
published). Both need a scratch account and a published artefact to check against, and neither is
wired yet.

## 2. The suite

6 files, **17 test functions** in `tests/`:

| file | functions | what it holds |
|---|---|---|
| `test_app.py` | 3 | the module imports, exposes `app`, `_ROUTE_DECL` has ≥ 250 entries, `VERSION` is `3.x.y`, `/health` reports that same version and an honest status |
| `test_public_pages.py` | 5 (13 cases) | a signed-out visitor is served `/`, `/privacy`, `/terms`, `/privacy/en`, `/terms/en`, `/health` with no `Location`; `/ready` answers instead of redirecting; the documents are the documents (4 markers); the English pages are English; `/vault` is still refused |
| `test_route_table.py` | 4 | every access class is one the gate knows; the two English documents are `public`; every first-visit path is `public`; the set of decorated-but-undeclared routes is exactly the three known ones |
| `test_dependencies.py` | 2 | every third-party import in the tree is installed; `playwright` is still the only allowed absence; every imported distribution is in the lock |
| `test_lock_matches_environment.py` | 3 | the lock exists with > 40 pins, every pin is installed at that version, and nothing is installed that the lock does not name |

What this covers: the shell. Importability, the version contract, the public/private boundary, the
access table's shape, dependency honesty. That is a real net for the class of failures this project
actually had in December (image that could not import, version that disagreed with itself, a legal
page behind the login, dependencies that existed only inside an image).

What it does not cover: anything a customer does. There is no test of a chat turn, a build, a
publish, a store write, a payment, a memory round-trip, a search answer, an upload, or an
animation.

## 3. What was run for this document

| check | result | where |
|---|---|---|
| `python3 ci_guard.py app ci_baseline.json` on `8bcc96e` **and again on `f3fa770`** (the 3.5.563 merge) | **PASSED both times** — 31 source files, `urlopen` 108, swallowed exceptions 469, duplicate definitions 3 (`_ar_norm`, `_core_answer`, `_services_html`). 3.5.563 added 29 lines to `api.py` and no swallowed exception | run locally in this session |
| live `/health`, `/ready` | 200, `{"status":"ok","version":"3.5.562"}` at 11:26 EET, then `3.5.563` at 11:29:09 EET (it read `starting` at 11:28:47) | https://omega-ai-z5fx.onrender.com |
| live public pages | 200: `/`, `/privacy`, `/terms`, `/personality`, `/plans`, `/services`, `/tools`, `/business/guard`, `/business/books`, `/business/check`, `/code-lab`, `/security`, `/game`, `/contact`, `/login`, `/signup`, `/sites/nakhla`, `/robots.txt`, `/sitemap.xml` | same, measured with `curl` status + byte size |
| live private/gated paths | 302: `/account`, `/vault`, `/studio`, `/diagnostics`, `/owner`. 404: `/selftest/keys`, `/openapi.json`, `/p/test` | same |
| live security headers | CSP, HSTS, `x-content-type-options`, `x-frame-options`, `referrer-policy`, `permissions-policy`, `cross-origin-opener-policy`; `omega_visitor` cookie `HttpOnly; Secure; SameSite=lax; Max-Age=15552000` | same |
| credential pattern scan of `app/` | 0 files with a key-shaped string; the only matches are LeakWatch's own detector queries | run locally |
| CI history | 1,170 runs; `verify-build` on `build/api-3.5.563` green at 09:24Z; `build-omega-image` on `main` green at 09:12Z; `verify-build` on `build/api-3.5.561` **failed** at 08:56Z at step 3 | GitHub Actions API, public repository |

## 4. What was NOT run, and why

- **The pytest suite itself.** This environment has no `fastapi`, `starlette`, `pytest` and no
  Docker, and the suite imports the app. It was last executed by CI (step 11) on the 563 branch,
  green at 09:24Z. Anyone reading a claim here that "tests pass" should read it as "CI ran them at
  that run id".
- **The eight post-deploy checks** in `DEPLOY_RUNBOOK.md` (a real guest chat turn, a real build,
  `/personality` as a guest, the memory report's closing line, an account delete, the sessions
  list). They are manual, they are scheduled for after the January deploy, and they were not run
  today. The `/personality` 200 and the account-delete route are the only two of the eight this
  session touched, and only at the level of an HTTP status.
- **Any visual verification.** No screenshot of any page was taken. The only visual evidence today
  is HTML fetched over HTTP and inspected as text. `R-DES-02` is therefore `NEW`, not done.
- **Load, concurrency and cost testing.** None exists in the repository and none was attempted.
- **A dependency CVE scan.** Nothing in the workflows does one.
- **A cross-account isolation test.** The store and knowledge-base isolation properties are
  asserted in comments and were tested by hand on 12 December, not by CI.

## 5. Known weaknesses of the current approach

1. **The per-version probe scripts are not a suite.** ~60 `test_*.py` / `probe_*.py` files at the
   repository root each assert exact strings from the version they were written for. They are
   history, they do not run in CI, and they rot. The suite is `tests/`.
2. **A probe that reports what you hoped is worse than no probe** (`BUILD_LESSONS.md` §6). A pass
   must name the code path that produced it.
3. **Nothing tests the answer engine's content.** The most valuable guard of the day — a built page
   may not assert what the brief did not say — is a per-version probe, not a test in `tests/`.
4. **Nothing pins the docs.** A `VERIFIED` row in `docs/` has no check behind it (R-QA-04).
5. **`verify.yml` never runs on `main`.** The gate is on the branch; a direct push to `main` that
   bypasses the branch would be built and deployed without steps 3–11.

## 6. What a new feature must bring

Before its registry row can leave `IMPLEMENTED`:

1. A test in `tests/` for the happy path **and** one for the refusal (bad input, no permission, or
   the external service failing).
2. The acceptance test named in its requirement row, written as the exact request and the exact
   expected answer.
3. One measured observation on the live service after deploy, with the time and the value.
4. If it cannot be tested here, the row says so and says why — never a blank.

## 7. Reproducing the suite locally

```sh
docker build --target test -t omega:test .
docker run --rm omega:test
```

or, with the app's dependencies installed in a virtualenv:

```sh
pip install -r requirements.lock -r requirements-dev.txt
python -m pytest -q          # pytest.ini points at tests/
```

## When revert_guard refuses a line, read the line before you skip it

`revert_guard` refuses any added line that exists in this branch's history and was removed later.
That is the right default: 3.5.711 restored a whole design layer by accident. But **a line coming
back is not always a revert.** Two worked examples:

- **3.5.736, `omx.py`, `if not gate and "</body>" in h:`** - the guard refused it. The line was not
  a restore: 3.5.735 had tightened it with `and "<footer" not in h`, and 3.5.736 replaced that
  runtime check with `had_footer`, computed from the page *before* any modification. The old form
  asked "is there a footer right now", which depends on who ran first; the new one asks "did the page
  arrive with one", which does not. A refinement, not a revert. Approved by Main on 22 Dec 10:59.
- **3.5.735** - six hits, all false: five lines were removed from `app/omega/api (2).py`, a
  duplicate file, and landed in `tests/test_modules_wired.py`; one was already present in the base
  file. The guard now compares per file and skips lines already in the base version.

So: read the line, name the reason it came back, and say whether the old form was worse. A hit with
no explanation is still a stop. Do not add an exemption to make the gate quiet - fix the gate or
justify the line.
