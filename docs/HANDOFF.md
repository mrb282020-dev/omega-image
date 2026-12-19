# HANDOFF — OMEGA AI

Written 19 December 2026, 11:30 EET, by the session that also wrote this directory. If you are
reading this in a new session: this file is the state, `KNOWN_ISSUES.md` is what is wrong, and
`README.md` says how to read the rest.

## 1. The state, exactly

| | |
|---|---|
| live version | **3.5.571** is the deploy from this commit — read `/health`; if it still says 3.5.563 the deploy has not landed and §5 step 1 is not available yet. 3.5.563 measured `{"status":"ok","version":"3.5.563"}` and `{"ready":true,"version":"3.5.563"}` at 11:29:09 EET |
| `main` | `f3fa770` was 563 ("Merge pull request #9", 11:27 EET); 564 merges over it as PR #10 from `build/api-3.5.564` |
| what 564 carries | `16aa13d` (the content rule across all five sites, and `/business/guard` at 299 for the daily check) plus the `docs/` commit — the builder's six-edit cut, cut against the served 563 bytes |
| CI | 563: `verify-build` **success** 09:24:15Z, `build-omega-image` on the merge **success** 09:26:37Z, run `50470679634`. 564: `verify-build` on `build/api-3.5.564` — read the run, do not assume it |
| previous live | 3.5.562 from 09:12:32Z; 3.5.561 and 3.5.560 earlier the same morning |
| keep-warm | `keep-warm` success 09:15:14Z (cron every five minutes) |
| total CI runs | 1,170 |
| docs | this directory, **committed** with 564 at the repository root (D-014) |

## 2. What was proven today, and how

Everything in this list was measured, not asserted.

- **The endpoint gate holds.** Live, signed out: `/account`, `/vault`, `/studio`, `/diagnostics`,
  `/owner` → 302 to `/login`; `/selftest/keys` → 404; `/openapi.json` → 404; `/p/test` → 404.
- **The public surface serves.** Live 200 with the expected titles: `/` (107,858 B), `/privacy`,
  `/terms`, `/privacy/en`, `/terms/en`, `/personality` (23,542 B), `/plans` (0 / 299 / 999),
  `/services`, `/tools`, `/business/guard`, `/business/books`, `/business/check`, `/code-lab`,
  `/security`, `/game`, `/contact`, `/login`, `/signup`, `/sites/nakhla` (title «مطعم النخلة»),
  `/robots.txt`, `/sitemap.xml`.
- **One transfer number.** `/`, `/business/guard`, `/business/books`, `/business/check`, `/contact`
  serve `01032861841` and no other wallet.
- **The build's own rules pass on `main`.** `python3 ci_guard.py app ci_baseline.json` → PASSED, 31
  source files, `urlopen` 108, swallowed exceptions 469, duplicate definitions 3.
- **No credentials in the tree.** A pattern scan of `app/` for key shapes returned 0 files.
- **The security headers are real** (CSP, HSTS, X-CTO, XFO, referrer, permissions, COOP) and the
  visitor cookie is `HttpOnly; Secure; SameSite=lax; Max-Age=15552000`.
- **The deploy path is automatic.** A merge to `main` builds, pushes `:latest`, calls the Render
  hook, and `/health` advances without a person. 3.5.560 established it; 3.5.561 and 3.5.562 used it.
- **The admin key reaches a write route on production.** With `OMEGA_ADMIN_KEY` set on the service,
  `gh-token` with the key returns **422 `{"ok":false,"error":"bad_token"}`** and `gh-put` with the key
  returns **422 `{"ok":false,"error":"bad_path"}`** — the route's own validation answering, which is
  what proves the middleware let the request through. With no credential, or a wrong bearer, both
  are **404**. `GET /selftest/keys` with the same key is **404**. Measured on 3.5.563, 19 Dec
  11:22 EET. This is the pair that 562 could not produce: a 404 there was the gate, not the route.
- **`/business/guard` states the product that exists.** The page rendered from
  `_product_page_html("guard")` says «صفحتك تتفحص كل 24 ساعة، وأول ما تتغير بيوصلك تنبيه» and «299
  جنيه … في الشهر», and contains none of «على مدار الساعة», «كل أسبوع», «تقرير أسبوعي», «كل ساعة».
  Measured on the 564 bytes before the merge; the live text is §5 step 1.

## 3. What shipped while this directory was being written

`build/api-3.5.563` was merged and deployed during this session (PR #9, `f3fa770`, `/health` 3.5.563
at 11:29:09 EET). It carries two unrelated changes with separate gates:

1. **The admin key can reach a write route.** Without it, `OMEGA_ADMIN_KEY` is inert on production
   (K-006). Proven locally at the middleware: `gh-token` + admin key → 422 (the route's own
   validation), no credential → 404, GET stays closed, malformed bearer neither raises nor passes.
2. **A built page asserts only what the client said.** The «ليه تختارنا» cards and the FAQ render
   from the brief's words or not at all. Probe: 8 checks fail on 3.5.562, all 81 pass on 3.5.563,
   and a brief that does state the claim still renders it (the control that proves grounding rather
   than deletion).

The code is now live. **Its behaviour has not been re-measured on production**: no build was
submitted to the live service from this session, because that would create a real job and a real
page on the owner's site for the sake of a test. The gate's evidence is the probe on the branch
(8 failures on 3.5.562, 81 passes on 3.5.563) plus the deploy. K-003 stays open until the same two
briefs are run against the live service.

## 4. What waits on the owner

| decision | why it is his | what happens either way |
|---|---|---|
| K-001 `/business/guard`: sell the daily version, or stop selling until the alert and activation paths exist | it is a commercial promise and a price | page copy changes, or the buy path comes down |
| K-002 the words for the price → agreement → transfer number sequence | it is customer-facing copy | one hunk, then one live probe |
| K-014 what authenticates `/v1/*` | it may be an intended open API or a leak | a limit and a reason, or an access class and a key |
| K-020 the font licence | legal | a licence row in `docs/LICENSES.md` |

None of these blocks Phase 0 (ship 563) or Phase 2 (tests).

## 5. The next three steps, in order

1. **Re-measure the two briefs on the live service** — a thin brief (name, place, hours, phone, one
   price) must produce no feature card and no FAQ entry; a brief that says «عندنا خيارات نباتية:
   سلطة وخضار» must render it in the client's words. Record both in `CHANGELOG.md`.
2. **Prove the admin-key path on production.** Set `OMEGA_ADMIN_KEY` on the Render service, then
   `gh-token` with it must reach the route (422 from the route's own validation, not the gate's
   404); with no credential it must stay 404. Until the key is set, that half of 563 is deployed
   but unused.
3. **Add the 563 probe to `tests/`** so the content rule is held by the suite and not by a script
   at the repository root (Phase 2).

Then Phase 1 of `IMPLEMENTATION_PLAN.md` once the owner answers, and Phase 2 regardless.

## 6. What this session could not verify

Stated so the next session does not inherit a false certainty:

- **The pytest suite was not executed here** — no `fastapi`, `starlette`, `pytest` or Docker in this
  environment. CI ran it on the 563 branch at 09:24Z; that is the evidence, not this session.
- **No chat turn was sent**, so K-002's current live behaviour is `UNVERIFIED` (the specimen in
  `KNOWN-LIMITS.md` is from an earlier build).
- **No screenshot of any page exists.** Visual verification (R-DES-02) is `NEW`, not done.
- **The publish path was not exercised** (K-004). `/sites/nakhla` is a fixed route, not a proof.
- **The browser service's liveness** was not checked; it is a second Render service with no URL
  recorded in this repository.
- **The eight post-deploy checks** in `DEPLOY_RUNBOOK.md` were not run.

## 7. Starting a new session

```sh
# 1. what is live, and does it match the repository
curl -s https://omega-ai-z5fx.onrender.com/health; echo
git log --oneline -3

# 2. the tree is within its own rules
python3 ci_guard.py app ci_baseline.json

# 3. the gate is shut, from outside
for p in /selftest/keys /openapi.json /vault; do
  curl -s -o /dev/null -w "$p %{http_code}\n" "https://omega-ai-z5fx.onrender.com$p"
done
```

Then read, in this order: this file, `KNOWN_ISSUES.md` down to the severity you will touch,
`REQUIREMENTS.md` for the IDs, `TESTING.md` for what is actually run.

## 8. The rule that governs every claim in this directory

The owner's words: «لا تستخدم كلمة COMPLETE أو VERIFIED بناءً على الانطباع أو وجود كود فقط» — do not
use COMPLETE or VERIFIED on an impression or on code existing. A page that answers 200 is deployed,
not working. A function that returns False is not a closed gate until the endpoint says 404. A build
that went green is not a change that landed.

If a row here is wrong, fix the row in the same commit as the code. A document that describes a
system that no longer exists is worse than no document, because the next session will believe it.
