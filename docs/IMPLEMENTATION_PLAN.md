# IMPLEMENTATION_PLAN — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.636, generated on top of commit `aa07480`, 2026-12-20 13:47.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

Ordered by what it costs to leave undone, not by what is interesting. Each phase has an exit
criterion that can be measured; a phase that cannot be exited is a phase that was not planned.

State this plan assumes: live `3.5.563` (deployed 11:29 EET while this was written) and the issues
in `KNOWN_ISSUES.md`.

---

## Phase 0 — Land 563 and prove it on the live service (hours)

**Why first.** It closes a real liability (a client's page making promises he never made), and it
is now the only thing standing between a built rule and a proven one.

- ~~Merge `build/api-3.5.563` and watch `/health` reach `3.5.563`~~ — **done at 11:29:09 EET**
  (PR #9, `f3fa770`, build run `50470679634`).
- Then re-measure the same two briefs on the live service: the thin one must produce no card and no
  FAQ entry; the one that states «عندنا خيارات نباتية» must render it in the client's words.
- Confirm the admin-key path end to end on production with `OMEGA_ADMIN_KEY` set: `gh-token` with
  the admin key must reach the route (422 from its own validation, not 404 from the gate), and with
  no credential must stay 404.

**Exit:** `/health` = 3.5.563; the two briefs behave as above on the live URL; the four gate probes
in `SECURITY.md` §11 return 404/404/302/404; a `CHANGELOG.md` entry names all of it.
**Blocks:** nothing.

## Phase 1 — Stop taking money for what does not exist (needs the owner, 1 day)

Two S1 issues. Neither is a coding problem first; both need his word, and one needs a copy change.

- **K-001 `/business/guard`.** Decide: sell the daily version that exists, or stop selling until the
  alert path and the purchase→watch path exist. If "sell daily": change the page, and wire the
  activation. If "stop": take the buy path off the page and say when it returns.
- **K-002 transfer number before agreement.** Decide the copy: price → «تحب أفعّلهولك؟» → the number.
  Then one hunk and one live probe: a price question must not return the wallet number.

**Exit:** no page on the live site promises a capability the code does not have, and a price
question's first reply carries no transfer number. Both measured, both recorded.
**Blocks:** the owner's decision on each. Everything else in this plan can proceed while waiting.

## Phase 2 — Make the core testable (3–5 days)

The product's most-used paths have no automated test (F-002, F-010, F-013). This is the phase that
turns "deployed" into "verified".

- Add to `tests/`: one chat turn against a fake model provider (the answer path, not the network);
  one build from a fixed brief with the content guard asserted both ways (the 563 probe promoted
  into the suite); one publish-and-fetch; one store write with a wrong key refused.
- Keep each test's runtime under ~10 s so the suite stays usable inside the image.
- Add the docs gate (R-QA-04): a script that fails when a `docs/` row is `VERIFIED` with no evidence
  cell, run in `verify.yml` next to `ci_guard.py`.

**Exit:** `docker run --rm omega:test` covers F-002, F-010 and F-013 at `L2`, and the docs gate
exists and fails on a seeded bad row.
**Blocks:** nothing.

## Phase 3 — Make the record true (1–2 days)

- Fix `README.md` so it stops carrying a version claim (K-009) and fix the runbook's §1 table
  (K-010). Both are today's failure mode in the files that were meant to prevent it.
- `docs/LICENSES.md`: the bundled font's licence, and one row per dependency family (K-020).
- Decide `/v1/*`'s credential and write it down (K-014). If it is open by design, give it a limit and
  a reason; if not, give it an access class and a key.
- Give the three undeclared routes an access class or delete them (K-008).

**Exit:** a reader can answer "what is live", "what licence does this asset have" and "who may call
`/v1`" from the repository alone.
**Blocks:** the `/v1` decision is a product decision; the rest is mechanical.

## Phase 4 — Prove the publish path on production (1 day)

- Publish one real client page on the live service, fetch it signed out with no cookie, check the
  canonical matches the address, and record the URL in `CHANGELOG.md` and `HANDOFF.md`.
- This closes K-004 and is the precondition for selling the builder.

**Exit:** a live client URL exists and was fetched by someone with no session.
**Blocks:** needs a real brief from a real business, or the owner's permission to use one of the
three sample sites as the subject.

## Phase 5 — Pay down the debt that makes every change risky (continuous)

- Extract the answer engine (`_core_answer`, 931 lines, defined twice) into a module behind the
  Phase-2 tests. One extraction, one test, one version — never a rewrite (D-011).
- Give `/selftest` its own access class so the middleware has no special case (K-022).
- Introduce versioned migrations for the 25 inline tables (K-011), starting with the one table the
  next change touches.
- Add a CVE scan to `verify.yml` (K-019).

**Exit:** each item lands as its own version with its own gate. There is no "debt phase" that
finishes; there is a rule that new work does not add to it.

## Phase 6 — Product direction (owner's call, not scheduled here)

Recorded because they are his asks and a new session must not think they are inventions:

- The 100-tool target (28 shipped at the last count he was given).
- The vulnerability-scan product still marked «قريبًا».
- Three background engineer agents (apps, games, websites) that wake on request.
- OMEGA's own model, independent of an API key.
- A real payment route (blocked on a commercial register or a bank account).
- WhatsApp as a channel (blocked on Meta business verification).

None of these is started. Each needs the same treatment as everything above: a requirement ID, an
acceptance test, and a version that proves it.

---

## What this plan deliberately does not do

- **No rewrite of the monolith.** D-011 stands: incremental extraction behind tests.
- **No new paid service.** D-016 stands: free tier only, no card.
- **No horizontal scale work.** The audit chain is per process; one instance is the current design.
- **No design-system build-out in this pass.** R-DES-01/R-DES-02 are `NEW` and real, but they follow
  the money and correctness work; a beautiful page that takes money for nothing is still the worse
  defect.

## Sequencing rule

Every phase ships as one or more versions, each with its own gate, each recorded in `CHANGELOG.md`
with what it did and did not do. A version that carries two unrelated changes is allowed only when
their gates are separate and specific enough to say which one broke — which is how 3.5.563 carries a
middleware line and a content rule together.
