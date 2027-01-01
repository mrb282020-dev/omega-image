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

| 3.5.709 | an author or capital question is answered from a Wikidata claim with its card, before the model; the curated table's ask lists are compared in normalised form | `tests/test_fact_guard.py` (13 tests): «مين مؤلف كتاب الأيام؟» returns «طه حسين» with `wikidata.org/wiki/Q4163289`; a live lookup of five works returned يوسف زيدان، الطيب صالح، أحلام مستغانمي، جبران خليل جبران، رضوى عاشور, and capitals كانبرا/أوتاوا/هانوي |
## Open, in queue order
| 3.5.710 | the news-today guard judges news rows only; a statistic with no card is a claim; a month is part of a pinned period; a curated year answer is reached before the year guard; a trailing question word no longer breaks the fact entity | `tests/test_news_guard_scope.py`, `tests/test_stat_no_card.py`, `tests/test_stat_month_scope.py` (23 tests), and locally: dollar/euro/riyal answer from the CBE row with its card, October inflation declines, Cairo Tower answers 1961, Australia answers with Q408 |

| 3.5.711 | the curated fallback no longer preempts the fact path; a card-less statistic estimate is refused; the curated row carries its source | `tests/test_curated_card.py` (4) plus the ten live questions on the tree, 10/10: five authors and two capitals with wikidata cards, the CBE figure with its date and card, October refused, Cairo Tower 1961 with its wikipedia card |
| # | Requirement | The test that proves it | State |
| 3.5.712 | a news claim, an official number or set of hours, and a statistic are refused when they carry no card; opinions and how-tos are untouched | `tests/test_class_claim.py` (7) plus the twenty-question search baseline in `/workspace/search_baseline.json` |
|---|---|---|---|
| 1 | The first model leg is cut from 12s to 6s | cold first ask reported separately from repeats; spread across six asks inside one build | cut as 648, awaiting the floor |
| 2 | A stage row belongs to the turn it describes | row carries `{turn, at, ev}`; match `at` to the request | cut as 649 |
| 3 | `leak_regen` in `/health`: how often the leak guard regenerated | non-zero means one turn paid the model twice | **cut as 3.5.750**: `n` (regenerations) and `replaced` (the second answer leaked too) counted in the day store, so the number survives a deploy. `tests/test_leak_regen.py` (4). The number itself is read after the deploy that carries it |
| 4 | A fact-shaped answer with no source must not ship (Taha Hussein case) | «مين مؤلف كتاب الأيام؟» never returns a name without a source, across draws | **cut as 3.5.709**: the answer comes from the work's own Wikidata claim with its card, so there is no model name to refuse. Awaiting live draws after deploy |
| 5 | A transfer question never reaches the currency path | «رقم التحويل كام» returns the money answer, not a dollar rate, and never an invented one | 647 missed it. Settled by a live draw: the reply carried an invented ministry number (08009000800) with empty sources, so **the model produced it, not the currency path** - rows 4 and 5 are one defect and row 4 is the cure |
| 6 | The chat can drive the browser service | one live browse started from the chat path, with its latency | **measured 1 Jan 06:13–06:20 EET, and the earlier reading was wrong.** Two apps: the deployed `omega-browser.onrender.com` runs `browser_app.py` 1.5.0 (`/read` `/act` `/shot` `/pdf` `/collect` `/fingerprint` `/health`, from its own `/openapi.json`), while `app/omega_browser_worker.py` serves the signed `/browser-run` + `/browser-health` and is deployed nowhere. The client embedded in `api.py` (`_EMBED` `omega_browser`, line 1877) posts to `/browser-run`, so it 404s against the deployed app; the caller that does use the deployed app is `source_map._browser_read` (`/health` + `/read`). Live: «افتح https://example.com» answered «مش بقدر أفتح لينكات خارجية مباشرة» with no tool. **1.5.1 keys every endpoint of the deployed app** (`tests/test_browser_gate.py`); the chat's own tool still needs a client for those routes |
| 7 | The pitch: an advice answer never names a tier or the plan ladder | pitch rate down AND blocked still 0, judged as a pair | the fix is the prompt restructure, not another word list |
| 8 | Inbound WhatsApp stored and shown to the owner only | a message from an allowed number appears on the owner page; a refused sender appears as a refusal without text | not started. Nothing inbound is stored today |
| 9 | Telegram alert for new messages, orders, codes, outages | a real inbound produces one alert with a first line and a pointer; a verification code arrives whole; our own probes produce none | blocked until the webhooks are exercised by a real sender |

| 10 | A catalogue price question is answered from the catalogue, not as a market price | «بكام المقال وبكام السيرة الذاتية؟» answers the catalogue price; it must not return «مش لاقي مصدر واضح عن السعر النهاردة» | **named, not started** (Main, 1 Jan 09:46 EET, measured on 3.5.751): a price word sends the ask to the market-price router before the catalogue is consulted - the same keyword-router defect as row 7, and it belongs with `classify()` |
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

## The fact path's ordering, written down before it is built

Measured on 654, same build: advice turns 4.8 to 8.7 seconds; fact turns 10.1 to 22.4 seconds
and they return nothing. The fact path generates a full answer and then throws it away, so the
guard is deciding after the work is done.

It should decide before. The predicate is question-side as of 654, so the product can know at
the start of the turn that this is a fact question needing a source, and it does not need to
generate first and discard second.

The build: predicate matches at the start of the turn, search first with a four-second budget
through `_in_exec` because `_web_search_multi` is synchronous, then answer from what came back
or refuse. Not generate, detect, search, discard. That turns a fifteen-second refusal into a
one-to-six second answer and removes the biggest cost on the fact path at the same time as it
fixes the correctness.

Two conditions. The advice path must gain none of it - advice is 4.8 to 8.7 and that number is
to be protected, so if the advice median moves, the predicate is claiming advice questions
again. And a search that misses must refuse at roughly what a refusal costs today, so a miss is
never slower than the miss it replaces.

## Two gates that are not the same gate

`ci_guard` counts swallow patterns and duplicate definitions in the source text. `steps-price`
imports the module and runs it. On 20 December `ci_guard` passed a module twice that would not
start at all - `RuntimeError: duplicate top-level definitions` for `_tagged_unsourced` and again
for `_ADVICE_ASK`, both of which are ordinary names that already existed elsewhere in a 60k-line
file. Only the importing gate caught them.

The ratchet measures a proxy: it counts how many swallowed exceptions and duplicate names are
in the text, not whether the program starts. Both gates are worth keeping and they are not
interchangeable. A build is not green until the module imports.

## A wider predicate has to be tested against the right answers

654 added "a figure of two digits or more is a claim", to catch years and prices. It caught
every price: «سعر» matched _FACT_ASK, a price answer carries a figure, a price answer carries
no card, so the guard refused all seven price questions and the product could not quote
anything for one build.

Every test of that rule used a broken answer. The furniture answer - correct, sourced, and
honestly stale, «ده آخر سعر عندي، من 10 يونيو، مش سعر النهاردة» - was never in the set, and it
was the first casualty. A rule that widens coverage is tested against the answers that are
already right.

And the deeper point: "a number with no card" is not "an unsourced claim". Prices carry their
source and their staleness in the sentence and carry no card, so any rule keyed on cards
misclassifies them. The guard's model of "sourced" is card-only, which is too narrow for a
product whose most asked question is a price. The price branch needs three outcomes - current,
stale, none - and the stale one keeps its answer with its date.

## Report loop blocks as blocks

`x-omega-ms` measures the time the application spent, not the time the customer waited: a
frozen event loop is invisible to it. A 9.1-second "wire gap" on 20 December was an 11.9-second
loop block inside the same turn, and there was a 6.177-second block at 18:32:18 that belonged to
no test - a real request that froze the process for six seconds.

So the capacity ceiling 639 was thought to have raised is still there, and every latency number
quoted today understates the customer's wait by however long the loop was stopped. When a turn's
time is reported, say whether the loop was blocked inside it.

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


---

# State at the pause — 1 January 2027, 12:57 EET

# OMEGA — حالة الشغل وقت التوقف

آخر تحديث: ١ يناير ٢٠٢٧، ١٢:٥١ ظهرًا (EET).
السبب: عمر طلب ١٢:٥٠ «عايزك تكمل شغل DevHub بس». **الشغل متوقف، مش ملغي.**

---

## ١. آخر إصدار

| | |
|---|---|
| آخر باتش مبعت | **3.5.763** — `3.5.763.patch`، md5 `ebe40f57281687c397ed054182a591e7`، ١٠٧٩٥ بايت |
| أساسه | ٣٫٧٦٢ اللايف |
| آخر إصدار متحقق على اللايف | **3.5.762** (`empty_200` ظهر في `/health` بحقل `day` في ١٢:٣٩) |
| ٣٫٧٦٣ | **مش متحقق على اللايف** — اتبعت للنشر، والقياس بتاعه في آخر الرسائل |
| الريموت | `github.com/mrb282020-dev/omega-image` — `main` كان على ٣٫٧٦١ (`7816e2e`) وقت آخر فحص |

**قاعدة الأساس:** أي باتش جديد يتبني على آخر كوميت على `main`، ويتولّد من **نفس الشجرة اللي اتحقق فيها**، و`git add -N` على أي ملف تست جديد قبل الـdiff، وقايمة الملفات في التقرير تتطابق مع `grep -c "^+++ "` في الباتش.

---

## ٢. اللي اتقفل النهاردة (بالنسخة)

| النسخة | اللي اتقفل | الدليل |
|---|---|---|
| 3.5.757 | «إدارة الصفحات» (خدمة مش موجودة) اتشالت من الردود + العرض بقى يسمّي الخدمة | ٨ اختبارات + صفر من ٨ على اللايف |
| 3.5.758 | رقم الدفع مابيظهرش إلا لو العميل سأل عن الدفع | الرد المقاس + تست على الباب |
| 3.5.759 | قاعدة الأسعار والأسماء خرجت من بلوك الأسعار + `_is_how_request` + alias «استوديو التسويق» + «موافق على ٣٠٠» بقى سؤال | تستات + العشرة |
| 3.5.760 | **الباقات هي المنتج**: جدول الأسعار خرج من الپرومبت، `_catalog_price_answer` بيرد بالخطة أو الصفحة، الحارس مبقاش بيكتب رد | ٣٢٨ تست + العشرة |
| 3.5.761 | `_value_missing` مابيرفضش رد من غير رقم لو بيسمّي خطة/صفحة · 6ج من غير أسماء · التاريخ مابيشيلش فلوس لدور نصيحة · الأربعة مجاني في الكتالوج · **`_path_mark` + `x-omega-trace`** | ٣٢٨ تست + العشرة + الـtrace سمّى المسار |
| 3.5.762 | `_REASONING_MIN_TOKENS` جدول واحد + `_cap_for` في **٤** مواضع + `empty_200` في `/health` | ٣٣٤ تست + العشرة |
| 3.5.763 | **مدخل واحد** `_fast_path_answer` بيتنادى مرة في الدور + `_FAST_MEMO` + الأربعة مجاني بيردوا «مجاني» + `empty_200` بقى `since_restart` | ٣٤٠ تست + العشرة |

**اللي عدّى على ٣٫٧٦٣ (متأكد):** الأربعة مجاني بيردوا «مجاني» بصفر رقم · اللوجو والموقع بيرجّعوا لينك `/services` بصفر رقم · `empty_200` بقى `since_restart` · التمانية نصايح والعشرة نضاف على ٣٫٧٦٢.

**اللي على اللايف ومتحقق:** ٨/٨ نصايح نضيفة · العشرة ١٠/١٠ · «إزاي أختار اسم براند؟» مابيرجّعش السؤال كاسم · «بكام الموقع؟» بيسمّي الخدمة ويجيب `/services` · صفر رقم دفع في سؤال نصيحة.

---

## ٣. المفتوح — بالاسم

### أ. مفتوح جوه المسار السريع
1. **`self_price` بيتنادى ٢–٤ مرات في الدور — المدخل الواحد مانفعش.** اتقاس على اللايف بعد ٣٫٧٦٣: الـtrace لسه بيقول نفس السلسلة القديمة `catalog_order → self_price → free_service → catalog_order → self_price …`.
   **التشخيص:** `_fast_path_answer` اتعمل، **بس مش هو الباب الوحيد** — فيه نداء تاني لسه بيروح للسلسلة القديمة، فالمذكرة مابتمسكش لأن النداء التاني مش بيعدّي من الباب.
   **أول حاجة لما أوميجا ترجع:** تلاقي كل نداء على `_price_answer` / `_self_price_answer` / `_catalog_order_answer` في مسار الشات، وتوحّدهم على الباب الواحد. الـtrace هو الأداة: أي مسار لسه بيعدّي، اسمه هيبان فيه.
2. **«بكام البوست؟» لسه بيرجع «مش لاقي مصدر»** — صفه مسعّر ومفيش ليه صفحة. القرار الحالي: المسعّر اللي ليه صفحة ← الصفحة، واللي جوه خطة ← «متاح على الخطة». **صف مسعّر بلا صفحة وبلا خطة = حالة مش مغطاة** ومحتاجة قرار من عمر.
3. **«سعر كرسي المريخ» بيروح لسطر سعر السوق** — مسار سعر السوق لازم يتضيّق لسلعة/عملة/أصل بالاسم.

### ب. مفتوح في الإجابات
4. **«ممكن تبدأ بتقديم خدماتك» في الفورم — ٥ من ٨.** ده نفس عيلة «الموديل بيبيع»: الأسماء خرجت من 6ج في ٣٫٧٦١، لكن الپرومبت لسه فيه «في خدمات ليها أسعار».
5. **«أوميجايجا»** كلمة متكسرة في السطر المعتمد، ومسافة قبل النقطة.

### ج. مفتوح في السرعة
6. **`_LEG_FIRST_PLAIN = 12.0`** (`api.py:52119`) — محتاج **١٢–١٥ عينة** قبل أي قص، وتسجيل **الرجل اللي رد** مع الوقت. ٣ عينات على ٣٫٧٦١: ٠٫٩٠ / ٠٫٩١ / ٥٫٧١ ثانية (median ٠٫٣٩ على ٨ عينات بعد كده). لو الـp90 بين ٦ و١٢ ← القص لـ٨ بسبب مكتوب، مش ٦.
7. **`_LEG_FIRST_SEARCH`** لازم يتقاس لوحده بسؤال فيه بحث.
8. **`/health` مافيهوش اسم الرجل اللي رد** — لازم عدّاد `last_leg` عشان التوزيع يتقاس من غير لوج الاستضافة.

### د. مفتوح في البرنامج الأصلي
9. **المرحلة ١ — طبقة الحقيقة.**
10. **المرحلة ٢ — السرعة والثبات** (البند ٦ و٧ فوق جزء منها).
11. **بند ٦ في قايمة الـengineering**: الشات مش قادر يشغّل خدمة المتصفح — العميل المدمج بيبعت على `/browser-run` والمنشور بيقدّم `/read` `/act` `/shot` `/pdf`.

---

## ٤. ملاحظات القياس (دي اللي بتوفّر يوم كامل للي يكمل)

1. **هوية زائر نضيفة لكل سؤال.** سؤال سعر وسؤال نصيحة على نفس الهوية بيلوّثوا بعض — «إزاي أعمل تصميم لوجو بسيط؟» رجّع «اللوجو 300 جنيه» لأن الدور اللي قبله سأل عن السعر، والموديل نسخ الرقم من التاريخ.
2. **`git remote -v` قبل أي استنتاج عن ريموت.** شجرة محلية مرآة (`/tmp/omega`) أدّت لاستنتاج غلط إن `main` رجع لورا.
3. **الـ`seconds` لوحده مش كفاية** — لازم الرجل اللي رد.
4. **الباتش من الشجرة اللي اتحققت فيها**، و`git add -N` للملفات الجديدة.
5. **`/health` stages** بيرجّع آخر ٨ طلبات بأزمنة المراحل (`core` بالميلي ثانية) — أسرع من التخمين.
6. **عدّاد بيقول «answered» على رد فاضي = عدّاد بيكدب.** `empty_200` موجود دلوقتي في `/health`.
7. **تست بيحمي سلوك اتلغى بيتعكس بالاسم** مش بيتشال (مثال: `test_a_priced_answer_keeps_its_figure` → `test_a_priced_answer_names_the_plan_or_the_page_not_a_figure`).

---

## ٥. خريطة الملفات والأدوات

| الحاجة | المكان |
|---|---|
| الـAPI كله | `app/omega/api.py` (~٧٢ ألف سطر) |
| الكتالوج | `SERVICE_CATALOG` — الأربعة مجاني (CV/بوست/مقال/غلاف)، باكج البوستات اتشال |
| المدخل السريع | `_fast_path_answer` + `_FAST_MEMO` (٣٫٧٦٣) |
| العيلة السريعة | `_price_answer` → `_multi_step_answer` / `_self_price_answer` / `_free_service_answer` / `_catalog_order_answer` |
| حراس الخروج | `_drop_invented_services` · `_drop_payment_cta` · `_price_next_step` (كلهم في `webchat()`) |
| التتبع | `_path_mark` + `x-omega-trace` (مفتاح `OMEGA_TRACE_KEY`) |
| سقوف التوكن | `_REASONING_MIN_TOKENS` + `_cap_for` |
| الپرومبت | `WEB_SYSTEM_AR` — 6ب (رقم الدفع) · 6ج (منع أسماء الخدمات) · `_plan_prompt_block` |
| العشرة | `/tmp/local10.py` (مسار الشجرة يتعدّل بـsed) — بيقيس على الشجرة، مش على اللايف |
| الباتشات | `/workspace/omega-builds/` و`/downloads/` |
| baseline الـCI | `ci_baseline.json` — 298 gate / 476 swallow، وكل زيادة بالسبب في CHANGELOG |

**الواك:** `wakeschedule-01MAE9C4SMJAHD3HMWRKRR19NZ` كل ٧٢٠ دقيقة، بيفحص اللايف على كل اللي فوق. **لو أوميجا هتوقف فترة طويلة، الأفضل يتشال** — بيتحسب على وقت ومفيش حاجة بتتغير.

---

## ٦. أول حاجة تتعمل لما أوميجا ترجع

1. `/ready` ← إيه اللايف دلوقتي، و`main` فين.
2. الـtrace على «إزاي أعمل لوجو» و«إزاي أزود متابعيني» ← لازم `self_price` **مرة واحدة**. لو لسه ٣، المذكرة مش ماسكة وده أول إصلاح.
3. الـ٨ أسئلة الأساسية بهويات نضيفة (صفر رقم / صفر «مش لاقي مصدر» لسؤال مجاني / صفحة الخدمات).
4. بعدها البند ٢ (صف مسعّر بلا صفحة) — محتاج قرار عمر، مش كود.
