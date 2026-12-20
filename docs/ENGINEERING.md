# OMEGA engineering record

The engineering record: what was built, what proved it, and what is still open with the
test that would prove it. `docs/REQUIREMENTS.md` is the product record - what was asked for
and in what order - and it is authoritative for that question. This file is authoritative
for whether a thing works.

A requirement with no test is not done, and a test that cannot fail is not a test. The
next session starts here, not from a grep.

## Standing rules

- Gate before push. Every build carries both gates: the new behaviour reached, and the
  previous build's established behaviour still true.
- One deploy per twenty minutes, measured from the previous deploy's `started_at`.
- Deploy proof is `/ready` twice with the same `version` and the same `started_at`. A
  version match with a new `started_at` is a silent restart, not a deploy.
- `VERSION`, the Dockerfile version line and the build tag move together.
- `ci_baseline.json` ratchets down only: urlopen 107, swallowed exceptions 469,
  duplicate definitions 3.
- Customer-facing Arabic is approved by Main before it ships.
- Never re-push a live tag. Never touch the host's environment editor, `SESSION_SECRET`
  or `OMEGA_TOKEN_KEY`. Never merge `build/ci-delta`.

## Shipped, with the evidence

| Build | What it changed | The test that proved it |
|---|---|---|
| 3.5.635 | store reads off the event loop in the middleware | worst loop block 0.104s over 9 samples, against 12.679s on 634 |
| 3.5.639 | chat-chain store hop, `store_conn` counter | `store_conn built:1` live |
| 3.5.645 | memory fast path writes the same `name` key the reader reads | «افتكر إن اسمي كريم» then, in a **fresh session on the same `omega_visitor` cookie**, «اسمك كريم.» |
| 3.5.646 | payment-route answer; number only after an agreed price | «إزاي أدفع» returns the price-first line, 1.38s. **Missed** «رقم التحويل كام» - still open |
| 3.5.647 | inbound webhooks declared in `_ROUTE_DECL`; payment noun checked first | unsigned `POST /webhooks/whatsapp` → 403 `Bad signature` (was 404); `POST /telegram/<x>` → 403 (was 404). **The payment noun still missed live** - see open items |

## Open, in queue order

| # | Requirement | The test that proves it | State |
|---|---|---|---|
| 1 | The first model leg is cut from 12s to 6s | cold first ask reported separately from repeats; spread across six asks inside one build | cut as 648, awaiting the floor |
| 2 | A stage row belongs to the turn it describes | row carries `{turn, at, ev}`; match `at` to the request | cut as 649 |
| 3 | `leak_regen` in `/health`: how often the leak guard regenerated | non-zero means one turn paid the model twice | not cut |
| 4 | A fact-shaped answer with no source must not ship (Taha Hussein case) | «مين مؤلف كتاب الأيام؟» never returns a name without a source, across draws | not cut. `_MEMORY_TAG` and `_unsourced_claim` already exist; the question is why the guard does not cover fact answers |
| 5 | A transfer question never reaches the currency path | «رقم التحويل كام» returns the money answer, not a dollar rate, and never an invented one | 647 missed it. Settled by a live draw: the reply carried an invented ministry number (08009000800) with empty sources, so **the model produced it, not the currency path** - rows 4 and 5 are one defect and row 4 is the cure |
| 6 | The chat can drive the browser service | one live browse started from the chat path, with its latency | the client exists on both sides: `app/omega_browser_worker.py:116` serves `/browser-run` and `:122` serves `/browser-health`, and `api.py` embeds a signed client that posts to it. What is wrong is that the deployed service at omega-browser.onrender.com runs an older build without those routes. This is a redeploy and configuration problem, not a missing feature |
| 7 | The pitch: an advice answer never names a tier or the plan ladder | pitch rate down AND blocked still 0, judged as a pair | the fix is the prompt restructure, not another word list |
| 8 | Inbound WhatsApp stored and shown to the owner only | a message from an allowed number appears on the owner page; a refused sender appears as a refusal without text | not started. Nothing inbound is stored today |
| 9 | Telegram alert for new messages, orders, codes, outages | a real inbound produces one alert with a first line and a pointer; a verification code arrives whole; our own probes produce none | blocked until the webhooks are exercised by a real sender |

| K-002 | A plan question never carries the transfer number | «بكام خطة برو؟» answers with the price and no number; live on 647 it returned the price **plus** the transfer number and «ابعت صورة التحويل هنا» in the first reply, 1.35s | open, and it belongs with row 4 - the same defect, a money fact with no agreed price behind it |

## What the counts are, and what they were reported as

- Routes: 287 declared - 174 public, 107 session, 6 owner. Not 276.
- `urlopen` call sites: 107. Not 108.
- `/robots.txt` and `/sitemap.xml` return 404 and there is no handler for either in `api.py`, while `FEATURE_REGISTRY` F-001 and `HANDOFF` both record them as 200. The registry is wrong; fix the registry. Do not invent handlers to make a document true.

## How latency is measured, and what not to claim

A question costs either about 2-6 seconds or about 10-18 seconds. Recency does not predict
which: the same question measured 3.8s and then 14.1, 11.9, 11.3 and 12.6 minutes later, so
it is not a warm-up curve and it must not be written down as one. Two populations.

Consequence: one draw per question samples a mixture, and a p50 moves build to build with no
product change. Judge a latency build on the **share of turns in the slow population**, and
say how many draws that share came from. Eight draws is a coarse share, not a rate.

## Routing notes

- The fuel answer that does produce a figure answers a different question: «تكلفة تفويل 40
  لترًا تصل إلى 1060 جنيهًا» is the cost of filling forty litres, not a price per litre. This
  is a unit defect in the routing layer, not a fact-guard case.

## The dominant failure mode of this codebase

Three times on 20 December a guard or a fix existed, was correct, and was wired to the wrong
point in the chain, so it never ran on the path that mattered:

- 646 added a payment-route answer inside `_webchat_impl_inner` and «رقم التحويل كام» never
  reached it. 647 moved it earlier in the same function and it still never reached it.
- 648 cut `_LEG_FIRST_PLAIN` from 12.0 to 6.0. The turns that used to take 13 seconds still
  took ten, because the ceiling they hit is the provider walk's own planned stop at 10.0
  (line 20560), not that leg's budget.
- The stage ring named a turn's row from a buffer shared by every visitor, and
  `_CUR_ROUTE["task"]` named a background loop that was merely running.

The rule that follows: **a gate proves the path, not the function.** Read the branch that
answers, in order, before adding anything to it - and when a fix does not move the number,
suspect the wiring before the value.

## A routing decision that flips per call cannot be read

The fuel question answered GUARD-REFUSE at 16:34 and a FIGURE (1060) at 16:35 on the same
build, eight minutes apart, same question. The distance figure alternates 220 and 225 by
build and is stable inside a build. So the routing layer is not drifting with staleness and
it is not deterministic per question - the same input takes different branches on different
calls.

That is the same shape as 646's decision flip, and it matters for method: a routing table
that flips per call cannot be debugged by reading it. It has to be measured with repeated
draws and reported as a distribution, and any single reading of a routing question is a
sample of that distribution, not a property of the code.

## Lessons that changed the code

- A field's name is a hypothesis. `last8`, `age_ms`, `convert_ms`, `decide_ms`, `stages`
  and `_CUR_ROUTE["task"]` each named something adjacent to what they measured. Read the
  code under the number before writing a cause next to it.
- A guard that exists is not a guard that runs. 646 added a payment route and it never
  fired on the live path; 647 moved it and it still did not fire. Prove the path, not the
  function.
- `_CUR_ROUTE["task"]` is process-global and fresh for five seconds, so a background loop
  that is merely running gets blamed for a block caused by a request being served. Three
  of five blocks attributed to `legs_probe` on 645 were that.
- A test that cannot fail is not a test. State how identity was carried: a probe without a
  cookie jar mints a new visitor on every request and would "fail" working memory.
