# OMEGA project memory — the documents in this directory

<!-- stamp:begin -->
**Stamped by build 3.5.635, generated on top of commit `59e6cb3`, 2026-12-20 13:37.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

What this is: the durable project record the owner asked for on 19 December 2026, 11:24
(app chat, master prompt, section 2: «أنشئ داخل مستودع المشروع نظامًا موثقًا لإدارة المتطلبات
والقرارات والتقدم»). It lives in the repository so that a new session starts from files, not from
a conversation nobody can read.

Where it goes: this directory is `docs/` at the root of `mrb282020-dev/omega-image`. It was not
committed by the session that wrote it; it rides in with the next build, because a docs-only push
to `main` re-pushes the image tag and deploys nothing (see DECISIONS D-014).

## Measured against

| | |
|---|---|
| commit | `f3fa770` on `main` ("Merge pull request #9 … build/api-3.5.563"), 19 Dec 2026 11:27 EET |
| live service | https://omega-ai-z5fx.onrender.com — `/health` says `3.5.563`, measured 19 Dec 11:29 EET |
| note | 3.5.563 was merged and deployed **while this directory was being written** (11:27 merge, 11:29 `/health`). Every 3.5.562 claim was re-checked against 3.5.563 where it mattered; where a measurement is still from 562 the entry says so |
| tree at that commit | `api.py` 64,867 lines / 3.90 MB, 276 declared routes, `ci_guard.py` PASSED (31 files, `urlopen` 108, swallowed 469, duplicate definitions 3) |
| measured by | an agent session reading the repository from a clone and the live service over HTTP, 19 Dec 2026 11:25–11:45 EET |

## Read in this order

1. `HANDOFF.md` — the state right now, what is finished, what is not, the next step. **This is the state document.** If you are looking for a `PROJECT_STATE.md`,
   there is not one: this file is it, and it is kept current a line or two per build (19 Dec 2026).
2. `KNOWN_ISSUES.md` — what is wrong, by severity. Two entries are money.
3. `REQUIREMENTS.md` — what the owner asked for, with stable IDs.
4. `SECURITY.md` — the posture and the two real holes closed today.
5. `TESTING.md` — what is actually run, and what is not covered.
6. The rest as the task needs: `PROJECT_CHARTER.md`, `FEATURE_REGISTRY.md`,
   `IMPLEMENTATION_PLAN.md`, `DECISIONS.md`, `CHANGELOG.md`.

## The evidence ladder

Every entry in every file states how far it has been proven. These are five different things and
the owner forbids merging them into one claim (master prompt, section 11: «وجود الكود. نجاح
الاختبارات. التحقق من سلوك التطبيق. نجاح النشر. نجاح التشغيل في البيئة الفعلية.»).

| code | means | what counts as evidence |
|---|---|---|
| `L1` | code exists | a file and line in this repository |
| `L2` | tests pass | a named test that CI ran green, with the run id |
| `L3` | behaviour verified | someone exercised the behaviour and saw the result (endpoint, probe, browser), and the observation is written down |
| `L4` | deployed | the version carrying it is the image the service is running (`/health`) |
| `L5` | live-verified | observed on the live URL, with the time and the observed value |

An entry that has reached `L1` and `L4` is **not** verified. A page that answers 200 is deployed,
not working: it may answer 200 and do nothing, which is exactly the failure the owner named
(«لا تترك أزرارًا زخرفية توحي بوظائف غير موجودة»).

Where a claim could not be checked, the entry says `UNVERIFIED` and the reason. A blank is worse
than an unverified mark: the next session reads a blank as "fine".

## Status vocabulary

`NEW` · `ANALYZING` · `IN_PROGRESS` · `BLOCKED` · `IMPLEMENTED` (code written, not verified) ·
`TESTING` · `VERIFIED` (the named acceptance test passed) · `RELEASED` (in the deployed image) ·
`DEPRECATED`. `COMPLETE` is not used anywhere, by the owner's instruction.

## What was already in the repository

These files predate this set and are still the long form on their subjects. Do not duplicate them;
link to them.

| file | what it holds | state |
|---|---|---|
| `README.md` (root) | what the system is, the build, the config names, the layout | accurate in structure; version line stale (says 3.5.557, code is 3.5.562 — K-009) |
| `KNOWN-LIMITS.md` | deletion, audit chain, MFA, brief gate, publish path, the guard page | written at 3.5.528, still the long form; folded into `KNOWN_ISSUES.md` by reference |
| `DEPLOY_RUNBOOK.md` | services, ids, the deploy order, the eight post-deploy checks, rollback | section 1's live/target tag table is stale (K-010); the checks are still the procedure |
| `BUILD_LESSONS.md` | ten build mistakes and the evidence that caught each | current; read it before writing a patch |

## Mapping to what the owner asked for

The master prompt names ten documents. None was dropped; two were folded into files that already
held the responsibility.

| asked for | here |
|---|---|
| `PROJECT_CHARTER.md` | `PROJECT_CHARTER.md` |
| `REQUIREMENTS.md` | `REQUIREMENTS.md` |
| `FEATURE_REGISTRY.md` | `FEATURE_REGISTRY.md` |
| `IMPLEMENTATION_PLAN.md` | `IMPLEMENTATION_PLAN.md` |
| `DECISIONS.md` | `DECISIONS.md` |
| `CHANGELOG.md` | `CHANGELOG.md` |
| `TESTING.md` | `TESTING.md` |
| `KNOWN_ISSUES.md` | `KNOWN_ISSUES.md` (absorbs `KNOWN-LIMITS.md`) |
| `SECURITY.md` | `SECURITY.md` |
| `HANDOFF.md` | `HANDOFF.md` |
| — | `README.md` (this index) |

## The rule for the next session

Before changing anything: read `HANDOFF.md`, check `/health` against the version in the
`Dockerfile`, run `python3 ci_guard.py app ci_baseline.json`, and read `KNOWN_ISSUES.md` down to
the severity you are about to touch. Then update the files here in the same commit as the change.
A document that describes a system that no longer exists is worse than no document.
