# CHANGELOG — OMEGA AI

One entry per version that reached an image. An entry says what changed, which files, how it was
verified, and — where it applies — what it did **not** do. Entries before 3.5.555 are summarised by
reference to `DEPLOY_RUNBOOK.md`; they were not re-verified while writing this file, and saying so
is the point of the file.

Rule for adding an entry: the entry lands in the same commit as the change, names the base commit
and md5 it was cut against, the version, the verification performed, and the live state after
deploy. A version with no entry is a version nobody can audit.

---

## 1 January 2027 - 3.5.751 ("open this link" reads through the deployed service)

Base: 3.5.750. Files: `app/omega/api.py`, `tests/test_open_link.py` (new), `Dockerfile`, this file.
A feature on its own, after 3.5.750 carried the security change alone - Main, 1 Jan 06:31 EET.

**The chat's link opener now reads through `/read`** (Main, 1 Jan 06:28 EET). It used to call the
embedded client's `_bc.open()`, which posts to `/browser-run` - a route the deployed service does
not serve (measured 1 Jan 06:13 EET: 404 on GET and POST). Live 1 Jan 06:20 EET, «افتح
https://example.com» answered «مش بقدر أفتح لينكات خارجية مباشرة» with no tool at all.

- `_open_link(url)` calls `{OMEGA_BROWSER_URL}/read?url=…` with `x-omega-key`, the same route and
  the same key `source_map` uses. One service, one door.
- Limits: one page per request, 12s deadline, page text capped at 12000 characters before the
  tool's own 700. The existing `_tool_gate` still decides who may use it at all.
- A 401, a 503, a dead service, or HTML where JSON was expected all answer the visitor one line -
  «مش قادر أفتح الرابط ده دلوقتي.» - and never page text or a trace.
- A request that also asks for a click or a fill is answered «أقدر أفتح الرابط وأقرا اللي فيه، لكن
  مش بضغط على حاجة ولا بكتب جوه الصفحة.» (Main approved the wording, 1 Jan 06:31 EET: «مش بضغط»
  alone reads as pressing, not clicking.)
- No new `urlopen` site: `_http_text` gained an optional `headers` argument instead, so the guard
  stays at 107.

**Two defects hosting measured on the deployed pair, both in this build** (Main, 1 Jan 06:49 EET):

1. **The browser read was capped below the real read.** `source_map._browser_read` allowed 8
   seconds; the deployed service takes **10.6s and 10.7s** for one page, measured twice. So every
   read was cut before the page arrived and the function returned `0` characters - no exception, no
   log, a door that looked open. The ceiling is now 25s (`OMEGA_BROWSER_READ_MAX_S`), the floor that
   overrode a caller's own budget is gone, and a read that still runs out **raises**
   (`browser read did not finish for <host> (TimeoutError)`) instead of returning an empty page. An
   empty page with `ok: true` is an error too, not a 200.
2. **`busy: another page is open` survived until a restart** (three times on hosting). The slot is
   an `asyncio.Lock` held with `async with`, which releases on an exception - what it does not
   survive is a handler that never returns. `browser_app.py` now bounds every request with
   `asyncio.wait_for` (504 on the deadline), so a cancelled handler unwinds through `async with`
   and gives the slot back. `/health` reports `busy_s`: how long the slot has been held, so a slot
   that never comes back is visible before someone restarts the service.

## 1 January 2027 - 3.5.763

Base: live 3.5.762. Files: `app/omega/api.py`, `tests/test_fast_path_entry.py` (new), `Dockerfile`,
this file.

`ci_baseline.json`: swallowed exceptions 475 → 476, api.py 446 → 447, with the reason: the single
entry is wrapped so a predicate can never cost an answer - the door must return, not raise.

**One entry to the fast paths, called once per turn** (Main, 1 Jan 12:35 EET, after the trace).

The branch trace on 3.5.761 named the path that answered a how-question in 0.25s, and it also showed
the defect behind a day of failed fixes: **one turn marked `self_price` three times.** The price
family is reached from more than one place, and each visit answered on its own - so a guard placed
anywhere in that family could be bypassed by the next visit.

- `_fast_path_answer(msg)` is the single door. It asks `_is_how_request` **first**: «إزاي/كيف/اشرح/
  طريقة» is advice, leaves here with no answer, and the model writes it.
- The answer is memoised for the turn in `_FAST_MEMO`, so the second caller sees the same answer
  instead of asking the family again. The memo is cleared at the model entry, so no turn inherits
  the last one's.
- `tests/test_fast_path_entry.py` counts the calls: the family runs **once** per turn, and a
  how-question never reaches it.

**`empty_200` says what it measures** (Main, 1 Jan 12:39 EET). It was published as `{"day": ...}`
while the count starts at boot: a key that promises a full day and measures an hour is worse than no
counter. It is `{"since_restart": <boot time>, "n": ...}` now.

**The four the owner made free now answer «مجاني».** «بكام الـCV؟» answered «مش لاقي مصدر واضح عن
السعر النهاردة» because the exit's value guard treats any price answer with no figure as a missing
value. A reply that says «مجاني» is the answer, not a missing number - the exemption now covers it,
and all four return «<الخدمة> مجاني. أقدر أبدأ في <الخدمة> لو تحب.» with no figure.

---

## 1 January 2027 - 3.5.762

Base: live 3.5.761 (`7816e2e`). Files: `app/omega/api.py`, `tests/test_reasoning_token_floor.py`
(new), `Dockerfile`, this file.

`ci_baseline.json`: swallowed exceptions 473 → 475, api.py 444 → 446, with the reason: the two
`_diag_bump` calls are wrapped so a counter can never cost a leg - the counter exists to make a
failure visible, and a counter that can break a call is a new failure.

**A reasoning model gets room to think, from one table** (Main, 1 Jan 12:28 EET). Measured on the
live pool: `openai/gpt-oss-20b` at a 320-token cap answers **200 with an empty content** - it spends
the whole budget on `reasoning` - and the same leg at 2048 answers 200 in 1.99s with 4169
characters. An empty 200 is the worst kind of failure: the leg looks healthy in every counter and
costs the turn a full attempt.

- `_REASONING_MIN_TOKENS` is one table, read by `_cap_for`, applied at **every** body-building site
  (`_groq_only`, `_pool_call`, and the two inline `max_tokens` uses that were left). A floor written
  inline in two places drifts apart within a week; there is no inline cap left.
- The floor only raises. A caller who asks for 4096 keeps 4096.
- `empty_200` is counted in `/health` beside `value_missing`, and bumped at both places the pool
  sees an empty body (the first try and the retry at 1200). A leg that answers with nothing is not
  capacity, and the number now says so.
- `_reasoning_low` keeps sending `reasoning_effort: low` for the gpt-oss ids; the cap and the effort
  are two different knobs and both stay.

Note on the counter: the pool already refused to count an empty body as `ok` (3.4.295/3.4.424) and
already retried once with 1200 tokens. What was missing was the number in `/health`, and the cap
that made the empty answer likely in the first place.

---

## 1 January 2027 - 3.5.761

Base: live 3.5.760. Files: `app/omega/api.py`, `ci_baseline.json`, `tests/test_no_free_claims.py`,
`tests/test_plans_are_the_product.py`, `tests/test_price_scope.py`, `Dockerfile`, this file.

**1. A reply with no figure is an answer, not a missing value.** `_value_missing` refused every
price answer that carried no number, so the plan-or-page sentence the catalogue path produced was
replaced by «مش لاقي مصدر واضح…» on the way out. It now stands down when the answer names a plan or
a page. This is the open item from 3.5.760's report («بكام الموقع؟»).

**2. The service names left the general rule.** Main asked for them on 1 Jan 11:31 to stop invented
services; the model read the list as a menu and built a sales block out of it on an advice question
(measured on 3.5.760). Rule 6ج keeps the ban, `_drop_invented_services` is the net.

**3. History carries no money into an advice turn.** «إزاي أعمل تصميم لوجو بسيط؟» after «بكام
اللوجو؟» on one identity came back «اللوجو 300 جنيه.» - the model copied a figure out of an earlier
turn. `_hist_without_money` drops those lines for a how-question.

**4. The four the owner made free are free.** Omar on 9 December: «خليهم مجانا» - CV, بوست, مقال,
غلاف. The catalogue was the stale source; it now says «مجاني.» for the four and the 5-post package
left with the price. `test_no_free_claims` keeps catching a free claim on anything else.

**5. A branch trace, keyed.** A live answer of 0.13 seconds carrying a catalogue figure could not be
traced to a branch, and every guess cost a build. `_path_mark` records the branches a turn passed
through and returns them only to a caller presenting `OMEGA_TRACE_KEY` in `x-omega-trace`.

`ci_baseline.json`: swallowed exceptions 468 → 473, api.py 439 → 444, with the reason: five
`try/except` wrappers around the trace marks, each of which exists so a diagnostic can never cost a
reply.

---

## 1 January 2027 - 3.5.760

Base: live 3.5.759 (`5dee07b`). Files: `app/omega/api.py`, `tests/test_plans_are_the_product.py`
(new), `tests/test_price_scope.py`, `Dockerfile`, this file.

**Plans are the product; the chat prints no separate price** (Omar, 1 Jan 11:47 EET, via Main:
«خد قرارتك لوحدك حسب السوق العالمي»).

Four behaviours had been running against each other: three plans, a priced catalogue, three rows
Omar made free on 9 December, and priced monthly products. The decision settles it, and it agrees
with his own rule of 11 December («ضيف كل المميزات في الباقات متحطش اي اسعار منفصله») and with how
the market sells (ChatGPT, Claude, Gemini: the plan is the product).

| the question | the answer now |
|---|---|
| a feature inside the plans («بكام الـCV؟»، «بكام وصف المنتج؟») | «متاح على [الخطة].» and the offer names it - no figure |
| a priced service with its own page (لوجو، موقع، حارس الشركات، فاحص المحتوى) | the service name and its page - no figure |
| a market price (دولار، بنزين) | unchanged: a real source with its date, a different path |
| «مجاني» | only where the catalogue itself says free/plan |

- `_catalog_price_answer` answers with the plan or the page. `_self_price_text` carries the plans
  and nothing else.
- `_plan_prompt_block` replaces the catalogue in the prompt: the plan figures are the only ones the
  chat may say, and the block states the two rules that follow from that. The model cannot misquote
  a figure it never reads - which is the same lesson as 3.5.759, applied to the last place the
  figures still lived.
- The prices themselves are unchanged on the service and business pages.


**Also in this build, from the 3.5.759 live measurement (Main, 1 Jan 11:50 EET):**

- **A question is not a brand name.** «إزاي أختار اسم براند؟» came back as a design brief ending
  «اللوجو: حرف واحد من اسم إزاي أختار اسم براند؟» - the customer's question handed back as their
  project name. `_brand_name` now refuses anything with «؟» / «إزاي» / «كيف» / «اشرح» or more than
  four words, and both callers ask for the name instead of building on the question.
- **`_is_how_request` stands before every price path**, not inside one: `_catalog_order_answer`,
  `_self_price_answer`, `_market_price_line` and `_price_exit_refuses` all return early on a
  how-question. «إزاي أفرق سعري عن المنافسين؟» had been answered by the stale-rate sentence.
- **The neutral line is gone.** When the payment guard strips everything it sends the plan sentence
  (no figure) and logs `WC057`.
- **A list that starts at «2.»** lost its first point: the numbers go and the sentences stay.
- **The build-ask prefix and the own-price answer** printed the row's line, figure and all; both now
  give the plan-or-page sentence, so «بكام الموقع؟» points at the services page instead of «2500».

`ci_baseline.json`: keyword gates 297 → 298, api.py 271 → 272, **with the reason**: `_BRAND_NOT_A_NAME`
is a shape test on a value (a question is not a name), not an intent router - it runs after the
request has already been classified as a brand request. Recorded here rather than pushed behind the
classifier, which would then be answering a different question.

**One conflict for Omar, recorded not resolved:** his list of the free four is «الـCV والبوست
والمقال والغلاف», and the catalogue prices بوست at 65 and carries with it a 5-post package at 300.
The build follows the catalogue (بوست is not called free in the chat) and the question is which one
wins for بوست. Nothing else in the four is affected: CV, مقال and غلاف are plan/free rows.

---

## 1 January 2027 - 3.5.759

Base: live 3.5.758 (`1e1b8f9`-line, 09:26:12Z). Files: `app/omega/api.py`,
`tests/test_payment_number_only_when_asked.py` (rewritten), `tests/test_price_scope.py` (new),
`Dockerfile`, this file.

**1. The figures go where they can be needed; the names go everywhere** (Main, 1 Jan 11:31 EET).
Measured on live 3.5.758, twice: «إزاي أعمل تصميم لوجو بسيط؟» answered «اللوجو 300 جنيه.» - a
how-to question answered with our price. The same cause produced the sales block on an advice
question in 3.5.757: the price table sat in every prompt, and a rule that says "do not mention
prices on a general turn" is a request to the model, while not handing it the table is a guarantee.

- `_price_turn` decides per message, through the predicates the rest of the turn already uses
  (`_price_word`, `_payment_gate_applies`, `_catalog_hits`), and a predicate that fails keeps the
  table - a wrong strip costs a price answer, which is worse than a stray figure.
- `_is_how_request`: a how-question names a service and is not asking its price. The intent is the
  verb, not the noun.
- The ban on naming a service we do not sell left the price block, where its own first line says
  it applies to price questions only, and became rule 6ج with the real names read from
  `SERVICE_CATALOG` - so on an advice turn the model has the names and the ban, and writes neither
  «إدارة الصفحات» nor a price.

**2. The number never goes out, not even as the original reply** (Main, 1 Jan 11:39 EET, correcting
an earlier call of his). Stripping the sales block on 3.5.758 left nothing, and the guard wrote
«الرد طلع ناقص». Keeping the original instead would send the owner's number - the one thing the
guard exists to stop. So: when nothing survives the strip, a neutral line with no figure goes out
(«قولّي السؤال بشكل أوضح وأنا أجاوبك.») and `WC057` lands in the log. If that fires often,
`_price_turn` is not doing its job, and that is what gets fixed.

**3. «موافق على ٣٠٠، أدفع إزاي؟» gets a question, not a wall** (Main, 1 Jan 11:32 EET). The rule
stands - no number before a price was stated - but the reply is «٣٠٠ على أنهي خدمة؟ قولي وأنا
أأكدلك السعر وبعدها التحويل.»

**4. The offer names «استوديو التسويق»** - a real product whose page name is not a catalogue row
(the rows are بوست / وصف منتج / مقال), so a customer who named it got the generic offer.

---

## 1 January 2027 - 3.5.758

Base: live 3.5.757 (`ffeec93`, 09:02:24Z). Files: `app/omega/api.py`, `tests/test_payment_number_only_when_asked.py` (new), `Dockerfile`, this file.

**The payment number appears only when the customer asked about paying** (Main, 1 Jan 11:05 EET).
Measured on live 3.5.757, three runs, byte-identical (119 characters, no cache):

    إزاي أزود متابعيني على إنستجرام؟
    1. ترجمة • كتابة • تصميم • فيديو قصير / بناء مواقع • فحص أمان موقعك (بإذنك) مع تقرير واضح /
       للتواصل والدفع: 01032861841

Three runs out of three, same bytes: a rule, not a flaky sample. An advice question answered with a
price list and a transfer number. The number is right; its place is not.

- `_drop_payment_cta` runs at the exit of the turn beside the invented-name guard, and asks the
  same predicate the payment gate asks (`_payment_gate_applies`, which consults
  `_is_write_request` first) - so the two can never disagree about what a payment question is.
- The payment gate already removed the number from a question with no purchase in it, but only in
  one wording (`رقم التحويل: NUM`); «للتواصل والدفع: NUM» and every other shape walked out intact.
  The guard now drops the number wherever it sits, and the line that carried it.
- A numbered list with no second point is dropped: «1.» alone reads as a list something was lost
  from. Write it whole or leave it out.
- A reply that was nothing but the call to action becomes one honest line asking what the customer
  needs, not a blank and not a sales pitch.
`ci_baseline.json`: keyword gates 293 → 297, api.py 267 → 271, **with the reason**: the new
tuples describe where the number sits in the reply text, not what the question means. The question's
intent is decided by `_payment_gate_applies`, which asks `_is_write_request` first - the classifier
runs before any of these tuples look at a word. A placement check is not an intent router, so it is
recorded here rather than pushed behind a classifier that would then answer a different question.

- The general rules gain 6ب: the payment number does not appear unless the customer asked about
  paying or transferring. The rule lived only inside the price block, which is scoped to price
  questions - the same placement problem that let an invented service through in 3.5.757.

---

## 1 January 2027 - 3.5.757

Base: live 3.5.756 (`2489f67`, 08:36:27Z). Files: `app/omega/api.py`, `ci_baseline.json`,
`tests/test_invented_services.py` (new), `tests/test_price_answer_is_not_a_dead_end.py`,
`Dockerfile`, this file.

**1. A service the product does not sell never reaches a customer** (Main, 1 Jan 10:49 EET).
Measured on 3.5.756: «إدارة الصفحات» / «إدارة صفحات السوشيال ميديا» in **5 of 8** advice replies -
the most repeated service name for that question - and it is **not a row in `SERVICE_CATALOG`**. A
promise nobody can keep is worse than «مش عارف», because the customer plans around it.

- `_drop_invented_services` runs at the door every reply leaves by (`webchat`), after
  `_webchat_impl`, so no branch can skip it. **A guard on the branch you looked at is not a guard
  on the branch the customer took** - that lesson cost two builds today.
- The name goes, **not the sentence**: the first attempt dropped the whole sentence and took a real
  service with it («إدارة الصفحات أو كتابة المقالات» lost «كتابة المقالات»).
- The list is explicit: an invented name is not detectable by shape, only by being named. Real
  names stay out of it - «استوديو التسويق» sells posts and product descriptions and is untouched,
  and a test holds that.
- A reply that was nothing but the invented name becomes an offer with a real referent, not a blank.

**2. The offer names what it offers** (same message). «أقدر أبدأ فيه» hung in the air with no
referent, and a question about two services needs «أي منهم». `_offer_for` reads the catalogue names
out of the message (article-insensitive: «السيرة الذاتية» matches «سيرة ذاتية», and «CV» matches it
too) and the offer becomes «أقدر أبدأ في سيرة ذاتية لو تحب.» / «أقدر أبدأ في أي منهم لو تحب.» /
«أقدر أبدأ في واحدة من الخدمات اللي عندنا لو تحب.». A bare pronoun is not allowed.

`ci_baseline.json`: keyword gates 292 → 293, api.py 266 → 267, **with the reason**: the new gate is
`_SERVICE_HINT`, a list of catalogue names used to decide whether a message names a service. It is
a lookup, not an intent router, so it does not belong behind `classify()`; the ratchet is recorded
here rather than silently bypassed.

Tests: `tests/test_invented_services.py` (8) - the five measured replies, the rest of the sentence
surviving, a real service untouched, and a reply that was only the invented name.
`test_price_answer_is_not_a_dead_end.py` gains the naming rule (11 → 12).

---

## 1 January 2027 - 3.5.756

Base: live 3.5.755 (`666460b`, 08:24:14Z). Files: `app/omega/api.py`,
`tests/test_price_answer_is_not_a_dead_end.py`, `Dockerfile`, this file.

**The next step moves to the exit of the reply path, and the test moves to the chat's door** (Main,
1 Jan 10:25 EET). 3.5.755 put the offer inside `_catalog_price_answer` and tested it by handing
that function its rows. It passed and proved nothing: on the tree, «بكام الـCV؟» never reached that
function - it answered `_NO_PRICE_ROW_LINE`, 72 characters ending «جرّب تسأل تاني بعد شوية» - and
«عايز أعمل سيرة ذاتية» answered 23 characters from another branch. **A test that hands a function
its arguments is a test of the function; a customer walks the route.**

- `_price_next_step` runs at the outermost exit of the turn, so every branch that produces a final
  answer passes it: the catalogue, the price refusal, and the ones nobody has looked at yet.
- A price answer **with** a figure is left alone («تصميم البوست 65 جنيه.» needs nothing added).
  A price answer **without** one gets «أقدر أبدأ فيه لو تحب.».
- **«جرّب تسأل تاني بعد شوية» is patience, not a next step** - it asks the customer to wait, not to
  do anything - so the refusal lines now end with the offer instead: `_NO_PRICE_ROW_LINE` and
  `_PRICE_NO_SOURCE`.
- The offer inside `_catalog_price_answer` is gone. One place, or it is two places that disagree.

Tests: `tests/test_price_answer_is_not_a_dead_end.py` (11) - nine real questions («بكام الـCV؟»,
«سعر الغلاف», «بكام المقال», «بكام السيرة الذاتية», «عايز أعمل سيرة ذاتية», «بكام البوست؟», «بكام
موقع شركة؟», «بكام الفيديو؟») driven through `POST /api/webchat` with the raw message, a priced
answer that keeps its figure and gets no offer, and no answer claiming a service is free.

---

## 1 January 2027 - 3.5.755

Base: live 3.5.754 (`8725f06`, deployed 08:15:43Z). Files: `app/omega/api.py`,
`tests/test_price_answer_is_not_a_dead_end.py` (new), `Dockerfile`, this file.

**An answer to a price question is never a dead end** (Main, 1 Jan 10:16 EET). Measured on live
3.5.754: «بكام الـCV؟» answered «الـ CV متاح على أي خطة.» - 23 characters. True, and empty. Taking
the false free claim off the price list took the offer that travelled with it, so a customer who
asked about a price got a sentence that told them nothing and invited nothing.

The answer stays **neutral about the price** - the pricing model is still Omar's decision (open
queue item 11) - and gets a next step: «أقدر أبدأ فيه لو تحب.» An offer is not a price claim, so it
is safe under all four models, and the price goes into its place when he decides.

Only on an answer that carries **no number**. «تصميم البوست 65 جنيه.» is complete at 21 characters
because the figure is the answer; nothing is added to it.

Guard: `tests/test_price_answer_is_not_a_dead_end.py` (3) - every catalogue answer without a figure
carries the next step and is longer than 45 characters, every catalogue answer that has a price
still carries it, and the CV answer specifically is not a dead end and makes no free claim.

---

## 1 January 2027 - 3.5.754

Base: live 3.5.753 (93cf954, the `/ready` fix that hosting deployed at 08:02Z). **The first
numbering of this build was 3.5.753, cut on 3.5.752 and therefore missing the `/ready` fix** - Main
caught it before it shipped (1 Jan 10:08 EET). Rule from here: read `/ready` from the live service
and take the next number from it, not from the last number anyone said out loud. This patch is cut
on the live tree and `git apply --check` was run against a clone of it, not against the tree it was
written on.

Base: 3.5.752. Files: `app/omega/api.py`, `tests/test_no_free_claims.py` (new), `Dockerfile`, this
file.

**The product stops confirming that a priced service is free** (Main, 1 Jan 10:02 EET). Measured on
live 3.5.752, 4 of 8 replies carried «مجانًا على أي خطة» about services that are priced or sit
inside a paid plan: «تصميم اللوجوهات ... متاحة مجانًا على أي خطة» while the logo is a 300 EGP row,
and «وصف المنتجات ... متاحة مجانًا» while a product description is inside Pro or Business. A wrong
price with a confident sentence is the worst kind of wrong: the customer acts on it.

The pricing model itself is undecided (open queue item 11, four models in the product at once), so
the move that is safe in all four is the same - **stop confirming free**. Nothing here changes a
price or a description; it removes a claim:

- The catalogue's three `مجاني على أي خطة` rows (cover, article, CV) and the logo's «ومجاني جوه أي
  باكج» now say «متاح/التفاصيل حسب الباكج». No price moved.
- The English mirror lines said «free on any plan» for post design, cover, article and CV - two of
  them beside an Arabic row that carries a price. They say «available on any plan» now.
- The prompt clause that licensed a free claim when the catalogue said so is gone; it now forbids
  the claim outright: «ممنوع تقول عن أي خدمة إنها مجانية ... الحياد: «متاحة» بس». The price-list
  rule says the same in one line.
- The free-tools pages' «مجانًا من أوميجا» became «من أوميجا» (24 strings), and the CV-summary and
  post SEO lines lost «مجانًا». The lead already says «من غير حساب», which is the useful fact.

Guard: `tests/test_no_free_claims.py` (2) - line by line, a service name beside a free word fails
the build unless the line names the Free plan as a tier («المجاني»), or is the free sample, or is a
rule forbidding the claim. And the catalogue itself may not carry a free claim.

---

## 1 January 2027 - 3.5.752

Base: 3.5.751. Files: `app/omega/api.py`, `tests/test_no_coverage_report.py` (new),
`tests/test_multi_ask.py`, `tests/test_split_signal.py`, `docs/ENGINEERING.md`, `Dockerfile`, this
file. The version moved to 3.5.752 because 3.5.751 was already live when the leak was measured;
DevTok therefore takes 3.5.753.

**The coverage sentence is out of the customer's reply** (Main, 1 Jan 09:46 EET). Measured live on
3.5.751: 7 of 8 advice replies ended with «جاوبت على ٠ من ٣ بس - الباقي ماعرفتهوش، اسألني عنهم واحد
واحد وأنا أجاوب.» The answer above it was right. Three faults in one line: it contradicted the
answer it was glued to, its numbers had no referent (the question had one part), and it is a report
about the product written into the product's reply. Two sites appended it - `_multi_ask_line` and
the multi-ask engine - and both now log the count instead and leave the reply exactly as it was.

Guard: `tests/test_no_coverage_report.py` (2) - a partial multi-ask reply is returned unchanged, and
an AST walk over every string constant in `app/omega/` fails the build if «جاوبت على» or «والباقي
ماعرفتهوش» reappears anywhere. Comments are not string constants, so the note that quotes the line
is still allowed.

Recorded, not built: a catalogue price question («بكام المقال وبكام السيرة الذاتية؟») returns the
market-price refusal, because a price word reaches the price router before the catalogue. Row 10 of
the open queue, and it belongs with `classify()`.

Tests: `tests/test_browser_read_cap.py` (4) - the ceiling is above the measured 10.7s, a read
inside it returns its text, a read that runs out raises within the budget, an empty page is an
error. `tests/test_browser_gate.py` gains two: a hung handler is cancelled with 504 and the slot is
free afterwards, and `/health` carries `busy_s`.

Tests: `tests/test_open_link.py` (6) - no key says not configured, a 401 is a sentence, a dead
service is not a crash, a page comes back with its title and text and the key travels with the
call, HTML instead of JSON is refused, and the text is capped.

---

## 1 January 2027 - 3.5.750 (retention and the owner's consumption page)

Files: `app/omega/retention.py` (new), `app/omega/api.py`, `tests/test_retention.py` (new),
`tests/test_dependencies.py`, this file.

**Retention** (Main, 1 Jan 06:20 EET). Seven day tables had no deletion path at all, on a free Neon
tier: `omega_model_usage`, `omega_tool_usage`, `omega_visits`, `omega_msg_day`, `omega_diag_day`,
`omega_anon_messages`, `omega_capture`. Nothing is wrong until the store fills and the product
stops, and then nothing says why.

- Periods, as approved: **90 days** for the day counters, **7** for the anonymous counters, **30**
  for `omega_capture`. A signed-in account's chat, memory and documents are **never** pruned; they
  live until the account is deleted, and `NEVER` in the module names them so an edit has to say so
  out loud.
- **A plan is a count, never a write.** `plan()` runs `SELECT count(*)` per table and is what
  `/health` shows (cached six hours). `apply()` is the only function that deletes, and it is
  reachable only from `POST /api/retention/apply`, owner-only. Nothing is pruned as a side effect
  of a boot or of a page being read.
- **Every run records what it touched, per table**, in `/health` (`retention.would_delete`,
  `retention.last_apply`) and in the action's own response.
- `omega_anon_messages` is the one table that carries an identity, so its delete carries the guard
  in the SQL: `client_id NOT IN (SELECT id FROM omega_auth_users)`.
- The table list is a hard allowlist; a name outside `POLICY` cannot be reached.

**`/owner/stats`** (same decision). One page for the owner: visits (7 days), model calls by
provider, the ten heaviest clients by calls, tool calls today and over 90 days, the answer cache,
and the retention plan with its apply button. Client labels are masked (`ab…@domain`, or the first
six characters of an id) - never a full identifier. Both windows sit inside the retention period,
so a number on this page is never half-pruned.

Tests: `tests/test_retention.py` (7) - a plan writes nothing, an apply counts per table, only
`POLICY` tables are ever the delete target, the anonymous guard is in the statement, one broken
table does not stop the others, the cutoffs match the agreed periods, and both new routes are
declared `owner`.

---

## 1 January 2027 - browser service 1.5.1

Base: `browser_app.py` 1.5.0 (the app that is actually deployed at `omega-browser.onrender.com`).
Files: `browser_app.py`, `app/omega/source_map.py`, `tests/test_browser_gate.py` (new), this file.

**Every endpoint that spends the browser now needs the shared key** (Main, 1 Jan 06:19 EET). On
1.5.0 all six of them answered anyone: measured 1 Jan 06:17 EET, `GET /read?url=https://example.com`
with no header of any kind returned 200 and the page's own text. `/act` clicks and types on real
pages, so an open endpoint there is a browser working on the owner's account for whoever knows the
host - a legal and a money exposure, not a missing feature.

- The key is `OMEGA_BROWSER_KEY` from the environment, 32 characters or more, compared with
  `hmac.compare_digest`. `/read` `/act` `/shot` `/pdf` `/collect` `/fingerprint` are guarded;
  `/health` stays open because the map's warm-up and the host's check read it, and it reports
  `key_set` (a boolean, never the key).
- **Fail closed:** a service with no key configured answers 503 on every guarded path. A deploy that
  forgets the variable closes the door instead of opening it.
- `source_map._browser_read` is the one caller that was already using these endpoints, so it now
  sends `x-omega-key` on both calls. With no key set it sends nothing and the map falls back the way
  it already does when the browser is asleep.
- Tests: `tests/test_browser_gate.py` (11) - no key is 401, a wrong key is 401, each of the six
  endpoints is 401, a service with no key is 503, `/health` is 200 and carries `key_set` without
  the key, and the right key gets past the gate.

**The record was wrong and is corrected** (Main, 1 Jan 06:19 EET). `docs/REQUIREMENTS.md` O-09 and
§N row 7, and `docs/ENGINEERING.md` row 6, described `omega-browser.onrender.com` as an older build
of the same worker. It is a different app: `browser_app.py` 1.5.0. The client embedded in `api.py`
(`_EMBED` entry `omega_browser`, line 1877) posts to `/browser-run`, which that app does not serve.
A recorded wrong fact is worse than a wrong line of code, because it is read and believed.

---

## 1 January 2027 - 3.5.750

Base: 3.5.749. Files: `app/omega/api.py`, `app/omega/source_map.py`, `tests/test_leak_regen.py` (new),
`Dockerfile`, this file.

**`leak_regen` in `/health`** (row 3 of the open queue in `docs/ENGINEERING.md`). When the leak guard
finds a prompt leak in a reply it asks the model again, so that turn pays twice; until now the only
symptom was a slow turn with nothing behind it, and nobody could say whether it happened once a
week or on every reply. Two day counters now: `n` is a turn that paid the model twice, `replaced` is
a turn where even the second answer leaked and the visitor got the standing refusal. They go through
`_diag_bump`, the day store, because a counter that resets on every deploy cannot answer "how
often".

**A cached answer reports the time the visitor waited** (Main, 1 Jan 06:15 EET). The hit used to
return `"seconds": 0`, which said "instant" about a turn that had already spent about a second in
the session, the store and the guards. Measured on live 3.5.749: 1.19s without the cache, 1.01s
with it - the cache saves the model call, not that second, and the number now says so. The cache
also stays where it is, **below** the guards, by decision: the session is part of the key, and a hit
that skipped the guards would let a cached answer through a gate that would have refused it.

Nothing else on the answer path changes: the guard, the regeneration and the refusal are exactly as
they were, and the counters and this number are the only new statements. Tests: `tests/test_answer_cache.py` gains a wiring test - two requests with the same identity, the
inner path counted, so a hit is proven by the model **not** running rather than by a clock.
`tests/test_leak_regen.py` (4) - a leak
that clears counts one regeneration and ships the second answer; a leak that persists counts one
replacement and ships the refusal; a clean answer counts nothing; `/health` carries all three keys.

---

## 1 January 2027 - 3.5.749

Base: 3.5.747. Files: `app/omega/answer_cache.py` (new), `app/omega/api.py`,
`ci_guard.py`, `ci_baseline.json`, `tests/test_answer_cache.py` (new),
`tests/test_open_ask_walk.py`, `Dockerfile`, this file.

A ten-minute cache for answers that cannot go stale (Main, 1 Jan 05:59 EET), with the four
conditions and no more:

1. **Only a question with no time and no number in it.** A digit anywhere, or any time word
   (النهاردة، سعر، بكام، متى، سنة، and every month name), and it is not cached at all. This is the
   defect we removed twice: a price answered from a cache an hour later is a stale price wearing
   today's date.
2. **Only an answer that carries a source card.** No card, no entry.
3. **Ten minutes.**
4. **Keyed on the normalised question**, so two spellings share one entry.
5. **And on who asked it** (Main, 1 Jan 06:00 EET). The key is `(identity, normalised question)`.
   A question with no number and no time word can still be personal - «إيه اللي في حسابي؟» - and an
   answer served to one visitor out of another visitor's entry is not a slow answer, it is a leak.
   No identity means no cache at all: an empty key matches nothing. Two users asking the same
   question produce two entries, and a test fails if they ever produce one.

The hit and the write sit in `_webchat_impl`, the outermost layer, so a hit returns before any guard
or model runs, and the write happens only when the answer came back with sources.

6. **The six-second ceiling on an open ask is gone; the two-leg cap stays** (Main, 1 Jan 06:04
   EET, after the 3.5.746-vs-3.5.747 comparison). The cap was measured and it was not paying: the
   four fast open turns never touched it (1.1-1.4s), and the one turn that did came back thinner -
   172 characters against the 244 baseline - because the walk gave up on a slow first leg and a
   faster second leg answered instead. Thirteen seconds for a good paragraph is not a problem; a
   thinner paragraph is. Two legs still save the calls, and they now divide the whole ten seconds
   between them: `_live_left` is capped at two on an open ask, so each leg gets five seconds
   instead of 3.3s of a ten-second ceiling the walk then left a third of unused. Sleeping fake
   legs measure it: **2 legs / 5.00s each / 10.0s total for an open ask, 3 legs / 10.0s for a fact
   ask.** Nothing runs unread: `_pool_call` is a synchronous call bounded by its own share, so a
   leg cannot outlive the walk that started it.

`ci_guard`'s sixth rule (Main, 1 Jan 06:00 EET): **merge conflict markers in any file fail the
build.** A merge left `<<<<<<<`/`=======`/`>>>>>>>` in the Dockerfile and every test passed, because
no test reads that file; the image build would have failed after a deploy. Proved with a probe file
carrying markers: the rule failed it, and removing it went back to PASSED.

Verified: 233 passed / 3 failed (the documented lock failures), `ci_guard` PASSED on six rules, the
ten 10/10 on the tree.

---

## 1 January 2027 - 3.5.747

Base: `1133cf3` (3.5.746). Files: `app/omega/api.py`, `tests/test_open_ask_walk.py` (new),
`tests/live/test_live_smoke.py`, `Dockerfile`, this file.

Two things the site needed, both measured rather than assumed.

1. **The open-ask walk** (Main, 22 Dec 11:12 EET). A paragraph turn answers in 1.5-2.7s and does not
   change here; what changes is the tail. `_pool_answer` planned ten seconds for the walk and the
   kilo leg could extend that by twelve more, so a slow or rate-limited first leg cost a visitor up
   to thirteen seconds and the thread was cut with the answer still coming. An open ask now sets
   `_open_ask`, and the walk stops at two legs inside six seconds, with no kilo extension. Measured
   with sleeping fake legs: **2 legs / 4.00s for an open ask against 3 legs / 10.00s for a fact
   ask** - and the fact ask still walks the whole pool, which is the risk this change carries.
2. **The dollar test asked for a number, not for the promise** (Main, 1 Jan 06:46 EET). It compared
   the answer to 53.8, so on a day the Central Bank publishes nothing it failed for a reason that
   has nothing to do with the code - measured on live 3.5.746 at 05:44 EET: «الرقم النهاردة لسه مش
   منشور في مصدر موثوق» twice (1.52s, 0.97s), `value_missing.n = 6`. The test now checks the shape:
   a number with its own «آخر تحديث» date and its card, or a refusal that says there is no number.
   A number with no date fails, and a number with no card fails.

3. **A request to write about money is not a request to pay** (found while capturing the open-answer
   baseline, 1 Jan 05:50 EET). Live 3.5.746 answered «اكتب رسالة قصيرة لعميل يتأخر في الدفع» with
   «السعر لسه ما اتفقناش عليه...» in 0.22s: the keyword gate saw «الدفع». The product already knows
   the difference (`_is_write_request`), so both money doors now ask it - the keyword gate through
   `_payment_gate_applies`, and the route pattern inside `_pay_route_answer`, because
   «صيغلي بوست عن طريقة الدفع» matches the pattern and is still a drafting request.
4. **`ci_guard`'s fifth rule** (Main, 1 Jan 05:52 EET): a gate that decides from a keyword must ask
   the intent classifier first - the same shape as `_PRICE_FIGS` carrying no plan price. It reads the
   code with `ast`: a module constant of two or more strings used inside `any(<name> in <x> for
   <name> in CONST)` is a keyword gate. There are 291 today and the count is a ratchet per file and
   in total, so a new one fails the build with the function and the constant named; existing gates
   are grandfathered so the rule starts useful instead of unpassable. Proved by adding a probe gate
   to `agent.py` and watching it fail, then removing it.

Verified: 218 passed / 3 failed (the documented lock failures), `ci_guard` PASSED on four rules, the
ten 10/10 on the tree. The live run of the rewritten dollar test is owed after the deploy.

**Quality is owed too, and cannot be measured here.** The leg cap is measured for time (2 legs /
4.00s against 3 legs / 10.00s) and for the fact path being untouched, but not for whether an open
answer got thinner: that needs the same prompt run on 3.5.746 and on this build side by side. The
baseline from 3.5.746 is captured (five open prompts, 1 Jan 05:50 EET: 1.47s/244 chars,
1.39s/277, 1.41s/173, 0.86s/169) and the comparison runs after the deploy. If the answers come back
thinner, the cap goes back to ten seconds and only the leg count stays.

---

## 22 December 2026 - 3.5.739

Base: `2b2d7bf` (3.5.736). Files: `app/omega/api.py`, `app/omega/agent.py`, `app/omega/gate_hooks.py`
(new), `ci_guard.py`, `tests/test_payment_guards.py` (new), `Dockerfile`, this file.

Two doors, one of them without guards. The web chat walks `webchat -> _webchat_route_inner ->
_webchat_impl -> _webchat_impl_inner` and every guard in the product lives there. Telegram
(`telegram_webhook.py:66`), WhatsApp (`api.py:294`), `/v1/chat` (`api.py:10423`) and the task runner
(`tasks.py:42`) all call `run_agent` in `omega/agent.py`, which had none of them. Measured on live
3.5.736, nine phrasings, five wrong - all on the web door:

| question | time | answer |
|---|---|---|
| رقم الحساب كام؟ | 0.45s | «مش لاقي مصدر أكيد للرقم ده» - a number guard answered a money question |
| رقم الكاش كام؟ | 1.04s | the same refusal |
| طريقة الدفع إيه؟ | 0.24s | «مش قادر أرد دلوقتي» |
| أبعت الفلوس فين؟ | 2.44s | «على حسابي البنكي» - an account the company does not have |
| IBAN إيه؟ | 1.34s | a definition, which is the right answer to that question |

**The empty answer has a name: a guard returned an empty string.** `_payment_gate` was handed an
answer that was only the number, stripped it (no price agreed), and returned `""` because the
message did not carry one of the purchase words it looked for («الدفع» was not in a list that had
«ادفع»). The branch returned that `""` and `_webchat_route_inner` printed its empty-answer
apology. 0.24 seconds, no model involved, and `pay_trace` shows it: `pay_route_answer <empty>`,
`impl_returned ""`, `pre_return` the apology.

This is **not** the same defect as the stage-2 dead advice answer (1.7-3.2s, one in three): that one
spends real time in the pool walk and comes back empty. Two names, two fixes: a guard must never
answer with nothing; a walk that comes back empty needs a retry on a provider that is not cooling,
which is the stage-2 mechanism and is not in this build.

What changed:

1. **`_PAY_ROUTE_ASK` covers what a customer types**: رقم الحساب، رقم الكاش، رقم المحفظة، طريقة
   الدفع، أبعت/أرسل الفلوس فين، فين أحول، أحول إزاي. IBAN is two questions and the pattern says
   so: «إيه هو الـIBAN» stays a definition, «الـIBAN بتاعكم إيه» is a request for a number.
2. **A guard never answers with nothing**: the branch falls back to `_PAY_NOT_AGREED_LINE`, which
   is now one constant instead of two spellings of the same sentence.
3. **No answer offers a company bank account or wallet** (`_no_company_account`). There is one way
   money arrives: the transfer number, after an agreed price.
4. **The other doors get the guards** (`omega/gate_hooks.py`): api.py registers, `run_agent` asks.
   api.py already imports agent.py, so agent.py cannot import api.py; the seam holds no logic and
   imports nothing from the package. `_run_agent_safe` asks before the net, because the net looks
   at the words and rewrote the money line into a number-guard refusal.
5. **`gate_hooks.as_guard_history` is the one converter** (Main, 22 Dec 14:06). The store keeps
   `{"role": "user" | "assistant", "content": ...}` and the guards read the web door's
   `{"role": "me" | "ai", "text": ...}`. Without it a guard can never see that a price was stated
   and agreed two messages ago, so every payment question on those doors would answer «السعر لسه
   ما اتفقناش عليه» - always. The guards stay written against one shape; only this seam adapts.
6. **`_PRICE_FIGS` is derived, not typed** (Main, 22 Dec 14:06). The literal tuple carried
   `80, 150, 200, 300, 120, 2000, 50, 40, 700` and **not 299 or 999** - the prices of pro and
   business. The real sale path is «عايز برو» -> «باقة برو 299 جنيه» -> «موافق» -> «رقم التحويل
   كام؟», and the gate answered the last question with «السعر لسه ما اتفقناش عليه» because it could
   not see 299 in the reply it had just written. `_price_figs()` reads `TIERS.price_egp` and every
   «N جنيه» in `SERVICE_CATALOG`; the currency word is the test, so «كل 24 ساعة» is a count and
   «24 جنيه» is a price. A test fails if a table price is missing.
7. **`ci_guard` has a fourth rule**: a hand-typed price list under a `PRICE`-ish name fails the
   build. Proved by reintroducing the old literal: `hand-typed price list _PRICE_FIGS at
   omega/api.py:50328 (2 figures)`.

8. **A free-plan customer is told there is nothing to pay** (Main, 22 Dec 14:11): the money line
   named no plan, and a number with no plan beside it is what makes someone transfer money that
   was never asked for. A conversation that says «الباقة المجانية» gets «الباقة المجانية مفيش
   عليها دفع، ومفيش حاجة تتحوّل. التحويل بيبدأ من برو 299 جنيه» - and never the number.

**Who can notice.** Telegram answers only ids in `admin_ids`, WhatsApp only numbers in
`whatsapp_allowed_numbers` (an empty list answers nobody), `/v1/chat` only a valid app API key, and
the task runner is internal. The change lands on the owner's own doors: no public customer can
reach any of them today. What changes there is the answer to a payment question (the money line, or
the transfer number when a price was agreed in that conversation - which those doors never did
before) and the answer to an author or capital question (a sourced sentence instead of the model's
recall). Everything else is unchanged: a guard that does not own the message returns None.

Verified: 183 passed / 3 failed (the documented lock failures), `ci_guard` PASSED on four rules, the
ten 10/10 on the tree and on a fresh clone at `2b2d7bf` with this patch. End to end through
`/v1/chat` with store-shaped history: a user who agreed to «باقة برو 299 جنيه» and then asks «رقم
التحويل كام؟» gets «التحويل على 01032861841...», and a fresh user gets the not-agreed line.

---

## 22 December 2026 - 3.5.735

Base: `5f9d205` (the design-layer restore, version 3.5.734). Files: `tests/test_modules_wired.py`,
`tests/live/test_live_smoke.py`, `app/omega/omx.py`, `.github/workflows/verify.yml`, `docs/TESTING.md`,
`Dockerfile` (version line), `app/omega/api.py` (version line), this file.

A gate against the class of loss that cost 3.5.711 the design layer: a module sitting in `app/omega/`
that nothing imports looks alive in the tree and in the image and does nothing. It happened three
times today - «بند», the tools lede, the whole design layer - and every gate we had measured
behaviour, so all three passed.

1. **`tests/test_modules_wired.py`** reads every module in `app/omega/`, collects every module name
   the package imports, and fails unless each module is imported somewhere or is named in
   `NOT_WIRED_ON_PURPOSE` with the reason written next to it. The second test pins the omx case
   itself: the import line and the middleware.
2. **It reads real import statements with `ast`, and that is the whole lesson of this build.** The
   first version matched text: `from . import x`. It read `app/omega/tools.py`'s
   `from . import memory, web` as "nothing imports web", and I reported `omega/web.py` as dead code.
   Deleting it broke 23 test modules at import time - `tools.py` imports it and uses `web.search`.
   The comma was the whole bug. A text pattern is a guess about code; the parser is the answer.
   `omega/web.py` is untouched in this build. `runner` turned out to be imported by `tools.py` too,
   so the only two names the allowlist carries now are `api` (uvicorn runs it) and `__init__`.
3. **The gate runs in the build, not only in the suite**: a step in `.github/workflows/verify.yml`
   before the image is built, so a module that nothing imports fails the branch instead of shipping.
4. **The lesson is in `docs/TESTING.md` §0d**, with Main's standing order: any check that reads code
   to decide something about code moves to `ast`; `ci_guard.py` is the first candidate.
5. **`/lab` has the shared bar** (Main, 22 Dec 10:36 EET). It was the one public page with no
   navigation: its own bar was `<div class="pbar">`, and the design layer's bar swap only knows
   `<header class="pbar">`, so the page got the stylesheet and kept its own header. The div is now
   the `<!--omx-->` marker, which is the slot the layer fills with the shared bar on every other
   page. One line, and the page keeps its style, its script and every id the script reaches.
   Checked in a rendered page, not in the DOM alone: the first attempt wrapped the whole page in
   `omx.page(...)` and printed the footer twice and the old header under the new bar, which is what
   a screenshot shows and a link count does not. The pages that carry someone else's design
   (`/p/`, `/build`, `/invoice/`, `/secret/`) stay out of the bar: `_OMX_SKIP` is unchanged.
6. **The shell was being applied twice.** `_head` printed its stylesheet without `id="omx-css"`,
   which is the id the layer uses to know a page already has the system, so every page built by
   `omx.page` came back through the layer and got a second stylesheet, a second footer and a second
   tab bar. `/plans` printed the same footer twice on live; a rendered page shows it and a link
   count does not. The id is on the style block now, `gate()` carries its own gate CSS, and a page
   that prints its own `<footer>` keeps it instead of gaining a second.
7. **`docs/TESTING.md` §0e**: the DOM says present, the image says visible. `/plans` printed its
   footer twice while every count said the page was right; a screenshot showed it. Visual work is
   judged by the picture.
8. **The 30-day rule for a module nothing imports** (Main, 22 Dec 10:37 EET): named in
   `DEAD_CODE_PENDING` with a reason and a date, and the gate fails once an entry is over 30 days
   old. «مش يفضل للأبد لأنه ممكن نحتاجه» - that is what let the design layer rot. The list is empty
   today and the rule was proved with a probe entry dated 1 November: the gate failed it at 51 days.
9. **The live suite's partial-answer test was wrong, and is fixed**: on live 3.5.734 all five parts
   came back and the test still demanded «جاوبت على». It now asserts the rule - a gap is named when
   a gap exists - instead of the line that usually carries it.

Verified: default suite 149 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10 on the tree and 10/10 on a fresh clone at `5f9d205` with this patch. Nothing in the answer
path changed: the only `api.py` change is the version line.

Note: 3.5.734 (`5f9d205`) reached the tree without an entry here, against the rule at the top of this
file; hosting owns that entry.

---

## 22 December 2026 - 3.5.734

Base: 3.5.733 (`e7f7117`). Files: `app/omega/api.py`, `Dockerfile`, `Dockerfile.legacy`, this file.

**The design layer came back, in full.** 3.5.707 wired `omega.omx` into `api.py`: the import block
`from .omx import (OMX_CSS as _OMX_CSS, inject_page as _omx_inject, enhance_landing as
_omx_enhance_landing, tools_index as _omx_tools_index, page as _omx_page, extra_card as
_omx_extra_card)`, the `@app.middleware("http")` design layer, `_OMX_TOOLS_LEAD`, `_OMX_TOOLS_DESC`,
`_OMX_SKIP`, `_omx_facts`, `_omx_tool_cards`, and the word «منتج» in place of «بند». The 3.5.711
patch was cut from a tree that predated 3.5.707, so `git apply` found those places empty, put the old
copy back and reported no conflict. `git log -S'from .omx import'` returns exactly two commits:
`3b9bf01` added it, `16ae30d` (3.5.711) removed it. Nothing else in 3.5.734 changed.

1. **Restored from `3b9bf01`**: the import block, the design-layer middleware, and the five
   constants it reads. `@app.middleware("http")` count is back to **7** (was 6); `_omx_` / `_OMX_`
   references in `api.py` are **19**; the marker counts match 3.5.707 one for one.
2. **«بند» -> «منتج»**: 4 occurrences in the catalog copy, 0 of «بند» left in `/plans`.
3. **`Dockerfile.legacy`** now opens with `# NOT USED - the live image is built from ./Dockerfile`.
   The file builds from the old GitLab base and nothing references it; on 22 December a full
   diagnosis was built on it by mistake.

What this did **not** do: it did not fix the paragraph budget (3.5.733 measured «0 من 3» in 15.0s on
the live, worse than 3.5.732's 10.2s), and it did not touch the layout. It restored the base the
design work sits on, and old flaws from 3.5.707 are back with it - by design.

Verified: `ci_guard` PASSED (urlopen 107, swallowed 468, duplicate 3), gate-set GREEN, default suite
146 passed / 4 failed (the documented lock failures). Live: deploy `dep-dcl39e2fngtc739v4bs0`,
`/ready` twice on 3.5.734 with `started_at 2026-12-22T08:29:06Z` and uptime 41.6 -> 45.7. `/plans`
200, 68,688 bytes, «منتج» x4, «بند» x0, 283 `omx-` markers; `/tools` 92,320 bytes, 481 `omx-`
markers; the nav bar renders on both. Screenshots light and dark of `/plans` differ.

---

## 22 December 2026 - 3.5.733

Base: 3.5.732. Files: `app/omega/api.py`, `tests/test_split_signal.py`, this file.

**The budget belongs to the part, not to the message.** Live 3.5.732, 10:16 EET: three open parts
came back «0 من 3» in 10.2s. The six seconds were spent on the message, so the first part ate the
budget, the second was cut, and the first was reported «ماعرفتهوش» for the same reason - worse than
letting it take its time.

1. **Six seconds per open part** (`_PART_BUDGET`), **twelve for the whole message**
   (`_MSG_BUDGET`).
2. **The first two open parts always run.** A third is told plainly it is not happening now.
3. **An open part never reads as unanswerable.** When the budget is out, or the model returns
   nothing, the line is «الجزء ده محتاج وقت أطول من اللي عندي دلوقتي» - the question may well have an
   answer, we just did not get to it.

Measured on the tree: three open parts -> two paragraphs and one honest line, **2 of 3**, in under a
second with a stub and bounded by the two budgets with a real model.

Verified: default suite 147 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10.

---

## 22 December 2026 - 3.5.732

Base: 3.5.731. Files: `app/omega/api.py`, `tests/test_split_signal.py`, this file.

**The cap on open parts now says what it did, and no reply is ever empty.** Two defects from the
same live answer (Main, 22 Dec 10:06 EET).

1. **Three open parts answered «0 من 3».** The first two now run, and the third is told plainly:
   «الجزء ده مش هينفذ دلوقتي - ابعتلي كل واحد لوحده وأنا أجاوب.» The tally says 2 of 3, because two
   were answered and one was not - and the person is never left thinking it was handled.
2. **A six second budget.** An open part that would start after six seconds of engine work is not
   attempted at all: «الجزء ده محتاج وقت أطول من اللي عندي دلوقتي». A message that takes ten seconds
   and returns nothing is worse than a fast refusal, because the person reads it as the site being
   down.
3. **An empty answer is never sent.** The exit replaces a blank reply with `_GAVE_UP_LINE` and logs
   `empty_answer` (WC055), so a path that loses its text cannot reach a customer.

The «جاوبت على X من Y» line is unchanged: it appears only when something is missing.

Verified: default suite 145 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10, and a unit test where three open asks produce two paragraphs and one honest sentence.

---

## 22 December 2026 - 3.5.731

Base: 3.5.730. Files: `app/omega/api.py`, `tests/test_diag_counters.py`, `docs/TESTING.md`, this file.

**A counter in memory is a snapshot, not a counter.** `value_missing` read 5 on the live service and
then 0, and the 0 was a deploy, not an improvement - we deploy about fifteen times a day, so every
"daily" number we had was really the last hour while looking like a full day. Main, 22 Dec 10:04 EET.

1. **`_diag_bump` / `_diag_read`** write today's number to `omega_diag_day` (created once) and read
   it back on a cold process, with a memory cache in front. The write happens on a daemon thread, so
   a counter never costs a reply, and a store failure is logged, never raised.
2. **`value_missing`** and **`unsourced_escape`** are stored that way; `/health` reads the stored
   number (`value_missing`, `unsourced_escape_today`).
3. **`docs/TESTING.md` §0c** carries the rule: a number that feeds a decision is stored and read back;
   a number that is genuinely about this process (loop lag, boot count) stays in memory and says
   since-boot; anything else is removed rather than left looking authoritative.

Verified: default suite 144 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, and
a unit test that simulates a restart: two bumps, memory wiped, the store still answers 2.

---

## 22 December 2026 - 3.5.730

Base: 3.5.729. Files: `app/omega/api.py`, `tests/test_split_signal.py`,
`tests/live/test_live_smoke.py`, this file.

**A part that asks for words goes to the model.** Live 3.5.729, 09:58 EET: «اكتب لي فقرة عن القاهرة؟
وإيه عاصمة كندا؟» answered the capital and said «ماعرفتهوش» to the paragraph, while the same
paragraph asked alone came back whole. The engine treated every part as a fact ask.

1. **`_open_part`** recognises a part that asks for writing, an opinion or an explanation - by cue,
   and never when the part is a fact or price ask.
2. **An open part calls the model** (`_pool_answer` with `WEB_SYSTEM`) inside the engine, which
   already runs on a worker thread. **Two open parts at most per message**, so one message cannot
   become an unbounded number of model calls.
3. **It counts only when it returns real content**: at least 40 characters, not a failure line, so
   the tally still cannot flatter the product.

Verified on the tree: «اكتب لي فقرة عن القاهرة؟ وإيه عاصمة كندا؟» splits into two parts, the first
open and the second a fact ask; default suite 142 passed / 3 failed (the documented lock failures),
`ci_guard` PASSED, the ten 10/10. A live gate covers the paragraph inside a multi-ask message.

---

## 22 December 2026 - 3.5.729

Base: 3.5.727. Files: `app/omega/api.py`, `tests/test_split_signal.py`,
`tests/live/test_live_smoke.py`, this file.

**The multi-ask engine, behind a conservative split and a verified count.** (Numbered 3.5.729: hosting had already used 3.5.728 for its own change.) 3.5.722 was blocked
because it split an open request - «اكتب جملة واحدة عن القاهرة» - answered none of it, and stopped
it reaching the model. This is the same idea with the two rules Main set (22 Dec 09:50 EET).

1. **`_split_signal`** splits only on an explicit sign: more than one question mark, a numbered or
   lettered list, or a stated count («خمس حاجات»، «تلات أسئلة»). Everything else is one message and
   reaches the model untouched.
2. **`_ask_verified`** counts an answer only when it is backed: a card, or the value the ask wanted
   (`_value_missing`). A title with no number and a «ماعرفتهوش» line are not answers, so the tally
   cannot flatter the product.
3. **Each ask runs the deterministic paths**: the Wikidata fact path (with one retry of «كتاب X» for
   an author ask that named the work without the word كتاب), the curated table, the currency path,
   and the price path. The answer is applied at the exit, after the guards.
4. **Four gate cases, measured on the tree:** «اكتب جملة واحدة عن القاهرة» -> engine off, the
   message goes to the model; «ايه عاصمة كندا؟» -> the normal fact answer; the five-ask message ->
   4 of 5 with two cards; «سعر الدولار؟ وعاصمة كندا؟» -> 2 of 2.

Verified: default suite 139 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10. The live gates for the open request and the two-ask message are in the suite.

---

## 22 December 2026 - 3.5.727

Base: 3.5.726. Files: `app/omega/api.py`, `tests/test_account_usage.py`, this file.

**The account page finds the address, and says which layer it came from.** Main, 22 Dec 09:36 EET: a
customer who signed up with an email still saw an account page with no address, which leaves them
unable to tell two accounts apart, gives support nothing to search, and puts every notice and reset
on a field the session may not carry.

`_auth_email_session` does put the email in the session, so the session is asked first. When it
arrives without one - an older session path, or a bearer token - the user row is asked by `sub`.
The response now carries `email_source` (`session` / `row` / `google` / `none`), so the next report
says which layer answered instead of guessing which layer lost it.

Verified: default suite 130 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, and
three unit tests: session wins and says `session`, row answers when the session has none and says
`row`, neither means null and says `none`.

---

## 22 December 2026 - 3.5.726

Base: `40e8cc5` (3.5.723). Files: `app/omega/api.py`, `tests/test_value_rule.py`,
`tests/live/test_live_smoke.py`, this file.

**A question that asked for a value gets the value, or a sentence that says the source had none.**
Live, 22 Dec 09:15 EET: «سعر بنزين 92 النهاردة كام؟» answered «أسعار البنزين والسولار 10 ديسمبر 2026.
(المصدر: أهل مصر)» - a real source, a real date, no price.

Main set the order of outcomes (22 Dec 09:29 EET): a number with its source is the goal; «I found the
source but could not read the number out of it» is honest and useful; a title with no number is
vague; a blanket refusal is the worst of the four. The rule follows that order exactly:

- **a value in the answer** -> the answer stands;
- **a source in hand, no value** -> `_VALUE_NO_NUMBER`: «لقيت مصدر للسؤال ده، بس ماقدرتش أطلّع الرقم
  منه بثقة، ومش هخمّن. المشكلة عندنا في قراءة المصدر، مش عندك.» - and the card is kept;
- **nothing behind it** -> the existing refusal.

The kind is read from the question, because a date is a number: price wants a currency amount, a year
question wants a four digit year, a height question wants a number with متر. `«عام»` is not a year
ask - matching it turned «مين مؤلف كتاب مئة عام من العزلة؟» into a year question and refused a
correct answer, which the ten caught at 09:23 EET.

**The gap is counted, not hidden:** `/health` carries `value_missing` (day and count), so the size of
the extraction problem is a number each day instead of an impression.

Verified: default suite 123 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10, and a live test that accepts a pound amount or the honest sentence and fails on a title.

---

## 22 December 2026 - 3.5.723

Base: `0c910c9` (3.5.721). Files: `app/omega/api.py`, `tests/test_current_claim.py`, this file.

**A multi-valued property answers with the value that is true now.** Live, 22 Dec 09:20 EET:
«عاصمة اليابان؟» answered «Shigaraki Palace، حسب ويكي بيانات» with a card. The eleven-capital run
made the shape clear: nine right, and both wrong ones - Japan and Brazil - are countries whose
capital moved. P36 lists capitals over time and `_wikidata_claim` returned them in claim order, so a
historical one won. The card did not protect the answer; it stamped it.

1. **`_wikidata_current`** keeps only claims with no end time (P582), then prefers the preferred
   rank, then the latest start time (P580). Nothing survives -> no answer, because a refusal is
   honest and a historical capital is not. `_wikidata_capital` uses it, so this is every dated
   property (capital, office holder), not a Japan special case.
2. **Measured on the tree:** اليابان -> طوكيو, البرازيل -> برازيليا, فرنسا -> باريس, ألمانيا ->
   برلين, إيطاليا -> روما, مصر -> القاهرة, أستراليا -> كانبرا, كندا -> أوتاوا.
3. **The contact form's width.** `_SUPPORT_FORM` carried `width:100%%` in three places with no
   `%`-formatting applied to it, so the page rendered 195px wide instead of 588. Two characters,
   fixed, and the page is checked in the browser after deploy.

**Not in this build:** the multi-ask engine (3.5.722), which hosting blocked because it split an
open request - «اكتب جملة واحدة عن القاهرة» - into parts, answered none, and stopped the message
from reaching the model. The value rule (a price question must carry the price) is also held back.

Verified: default suite 116 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, the
ten 10/10, and a live test per capital that fails on the historical name.

## 22 December 2026 - 3.5.725

Base: `0c910c9` (3.5.721). Files: `app/omega/api.py`, `tests/test_account_usage.py`, this file.

**The number on the page was not the number the cap enforces, and the address was missing.** Three
measured defects from Main, 22 Dec 09:25 EET.

1. **`used_messages` read the wrong table with the wrong key.** The cap charges `omega_msg_day` with
   the key `«s:» + sub` (`_msg_day_bump`, api.py:41334, called at 41413); the page read
   `omega_model_usage` with the bare `sub`. A deterministic answer (a fact, a price, a refusal)
   makes no model call, so a real customer saw `0` of 500 while the gate counted every message. The
   page now reads the same table and the same key as the charge, and the model-call figure is its
   own field (`model_calls`) so the two can never be confused again.
2. **`email` was null for an account that signed up with an email**, because the page only ever read
   the Google row. It now comes from the session, and the Google connection overrides it when there
   is one.
3. **The delete page was reachable only by typing the URL.** `/account/delete` answered 200 with a
   full page and nothing in the product pointed at it. The account page now carries the link.

Verified: default suite 114 passed / 3 failed (the documented lock failures), `ci_guard` PASSED, and
four unit tests: the page number equals the gate's number and its key, the address comes from the
session, the model-call figure has its own field, and the delete link is in the page.

---

## 22 December 2026 - 3.5.721

Base: 3.5.720. Files: `app/omega/api.py`, `tests/test_park_stack.py`, this file.

**A slow park now carries the stack that explains it.** Main read `/health` on 3.5.718 at 08:10 EET
and found `park_ms: 2750.1`, `park: read:1116`, `route: /api/webchat`, `loop_worst 2.992` - the same
build that showed nothing in three turns at 09:08. The freeze is intermittent, not absent.

1. **`_park_slow_public`** joins each slow park back to the sampler's ring and returns its frame
   chain (`stack`), so `/health` answers "who was reading", not only "read:1116".
2. **A park past one second logs the chain once** at WARNING, so it lands in the Render log even
   when nobody is polling.

`NOTES-read1116.md` now records the 08:10 sighting with its numbers, so the next reader does not
mistake it for a rumour or for a fix.

Verified: default suite 111 passed / 3 failed (the documented lock failures), `ci_guard` PASSED.

---

## 22 December 2026 - 3.5.720

Base: 3.5.719. Files: `app/omega/api.py`, `tests/test_multi_ask.py`,
`tests/live/test_live_smoke.py`, this file.

**A partial answer says how much it covered.** The live suite's first full run (22 Dec 09:06 EET,
14 passed / 1 failed in 68s) found that a message with five asks came back with one refusal and no
mention that four asks were dropped. Main: «ده كذب بالسكوت» - silence reads as coverage.

1. **`_asks_in`** splits a message into its separate asks: question marks, newlines, list commas,
   and enumerations (`1)` `١-`), keeping two or three content words per ask.
2. **`_multi_ask_line`** counts how many of those asks the answer actually mentions. When it covers
   fewer than all but one, the answer ends with «جاوبت على X من N بس - الباقي ماعرفتهوش، اسألني
   عنهم واحد واحد وأنا أجاوب.» A single ask, or an answer that covers them, is left alone.
3. **The live suite** keeps the coverage gate at 4 of 5 (the engine that will earn it comes after
   `read:1116`) and adds a separate gate that the disclosure is always there.

Verified on the tree: the five-ask message now reads «مش لاقي مصدر موثوق للإجابة دي. جاوبت على ٠ من
٥ بس…», and «عاصمة كندا؟» is untouched. Default suite 109 passed / 3 failed (the documented lock
failures), `ci_guard` PASSED, the ten 10/10.

**Not this build:** `read:1116`. Measured on 3.5.718 at 09:08 EET, three turns: 0.85s, 6.19s, 0.99s
with `conn_on_loop: 0` and `loop_lag.worst 0.402` throughout - the 5.5s park seen on 3.5.712 did not
reproduce on the current instance. The work is written up in `NOTES-read1116.md`: fix the caller the
`/health` stack names, one at a time, gated on `loop_lag.worst` under 0.5s during a turn.

---

## 22 December 2026 - 3.5.719

Base: 3.5.718. Files: `app/omega/api.py`, `tests/test_support_form.py`, this file.

**P15 and P16 from the QE scan: the contact form on our own site.** The scanner found 52 conditions
passing and 2 failing, both on a page of ours: a form that lets an empty or malformed value reach the
server (P15), and fields with no name a screen reader can read (P16).

1. **The form** (`_SUPPORT_FORM`, now a module constant instead of a local string so it can be
   tested): `type="text"` and a `name` on every input, a real `<label for>` plus `aria-label` on all
   three fields, `autocomplete="name"` and `autocomplete="email"`, `minlength="5"` and `required` on
   the message.
2. **The check behind it** (`_support_contact_ok`): the form is for convenience and a client can skip
   any attribute it likes, so the server refuses a malformed contact with
   «اكتب إيميل صحيح أو رقم موبايل، أو سيب الخانة فاضية.» Empty stays allowed: the field is optional.

`autocomplete="username"` is kept on the login form rather than `email`: for a sign-in field the
standard token is `username`, and it is what pairs with `current-password` in a password manager.

Verified: default suite 103 passed / 3 failed (the documented lock-test failures), `ci_guard` PASSED,
`/contact` renders 200 with every field labelled, the ten on the tree 10/10.

---

## 22 December 2026 - 3.5.718

Base: 3.5.716 + 3.5.717. Files: `app/omega/api.py`, `tests/test_rate_identity.py`,
`docs/TESTING.md`, this file.

**The chat limit counts a person, not an address, and it is two limits.** Main, 22 Dec 08:12 EET:
the 40/hour rule keyed by IP was the wrong shape for this product. Most of OMEGA's users in Egypt are
on mobile behind CGNAT, so dozens of people leave through one address and the wall punished
strangers for each other. It also could not tell a burst from abuse.

1. **`_rl_identity`** - the signed-in session is the key; a visitor gets the anon cookie the browser
   already carries; only a caller with neither falls back to the address.
2. **Two walls on `/api/webchat`** - 240 per hour (`_RL_RULES`) and 20 per minute (`_RL_BURST`). The
   burst stops a flood; the hourly cap stops sustained abuse. `retry-after` is unchanged.
3. **`_rl_refuse`** - the 429 body carries one Arabic sentence in `message` and in `answer`, because
   the page reads `answer` and a script reads `message`. A person who is told «429» leaves.

`docs/TESTING.md`: the measured 40/hour is kept as history and marked as replaced, so the next
person does not budget a suite against a number that no longer exists.

Verified: default suite 96 passed / 3 failed (the documented lock-test failures), `ci_guard` PASSED,
the ten on the tree 10/10.

---

## 22 December 2026 - 3.5.716

Base: `caa48a8` (3.5.715). Files: `app/omega/api.py`, `tests/live/`, `tests/test_isolation.py`,
`tests/test_compare_opinion.py`, `pytest.ini`, `docs/TESTING.md`, this file.

**The English comparison caveat, and the first automated tests.** Main approved the English sentence
(22 Dec 08:03 EET) and asked for the tests to start.

1. **`That comparison is based on published specs, not a recommendation.`** An English comparison now
   gets its own caveat instead of the Arabic one, and `_class_claim_no_card` no longer refuses a
   comparison in either language. The figure rule is unchanged: a figure stays only when the turn
   has a source.
2. **`tests/live/`** - the checks run by hand on 22 December as a suite: the ten, the stale price,
   the official-hours refusal, the English fact card, the comparison caveat, five asks in one
   message, and two visitors with separate cookie jars. Excluded from the default run and enabled
   with `OMEGA_LIVE=https://host pytest -m live`. The client paces itself and retries a 429, because
   the service rate-limits per IP and a suite that fires twenty questions back to back trips that
   window and then reports a false failure.
3. **`tests/test_isolation.py`** - `_hist_key` gives two visitors two keys, a returning visitor the
   same key, and a request with no identity a key of its own.

`docs/TESTING.md`: the rollback rule is now "did a card disappear for an answer that was right?"
instead of a card count, and §1b documents the live suite.

Verified: default suite 89 passed / 3 failed (the documented lock-test failures), `ci_guard` PASSED,
the ten on the tree 10/10. The live suite itself has not completed one full run yet: after today's
manual verification the address is inside the service's per-IP 429 window, so its first full run
happens in the next window.

---

## 22 December 2026 - 3.5.715

Base: `ab96e18` + 3.5.714. Files: `app/omega/api.py`, `tests/test_stale_year_answer.py`,
`tests/test_compare_opinion.py`, `docs/TESTING.md`, this file.

**A guard on the way out, and a comparison said as an opinion.** The first item is the lesson of
3.5.714: the stale-figure check sat on the price rows and the bad answer came from a Wikipedia lead.

1. **`_stale_year_answer`.** A price question whose answer carries a year that is not this one is
   refused at the exit with `_NO_PRICE_ROW_LINE`, whatever path produced it. Live 3.5.714 still
   served «الغاز الطبيعي في مصر عام 2006 إلى 0.45 جنيهاً» for «سعر البنزين في مصر؟» with an
   ar.wikipedia card; 3.5.713's row filter could not see it because the answer was not a row.
2. **`_compare_opinion`.** «compare iphone 16 and samsung s24» was refused with «ملقتش مصدر…» on
   3.5.714. A comparison is an opinion (Main, 22 Dec 07:43): it needs no card, it must be said as one
   («المقارنة دي على أساس المواصفات المعلنة، مش توصية.»), and any figure inside it (price, ram,
   battery) is kept only when the turn has a source, otherwise its sentence is dropped.
   `_class_claim_no_card` no longer refuses an Arabic comparison. The English caveat is not approved
   yet, so an English comparison keeps today's refusal.

`docs/TESTING.md` §0b records the rule this build came from: a guard goes where every road merges.

Verified: full suite 84 passed / 3 failed (the documented lock-test failures), `ci_guard` PASSED, the
ten 10/10 on the tree.

---

## 22 December 2026 - 3.5.714

Base: `f90fac6` (3.5.713). Files: `app/omega/api.py`, `tests/test_fact_sentences.py`, this file.

**The English fact answer is built, not translated.** Main approved the two sentences byte for byte
(22 Dec 07:43 EET):

- `The capital of {country} is {capital}, per Wikidata.`
- `«{book}» was written by {author}, per Wikidata.`

The fact path now decides by the script of the entity name (`_is_en_ent`), not by the question, and
builds the approved sentence itself. The value is the English label of the same claim
(`_en_label`): the Arabic edition returns «أوتاوا» and the approved sentence needs «Ottawa», so the
English edition of the same entity is asked for its label. Same entity, same claim, no model. A
translated sentence was a second path that could invent; this one cannot.

Verified on the tree: «what is the capital of canada?» -> `The capital of Canada is Ottawa, per
Wikidata.` with the Q16 card; «عاصمة كندا؟» unchanged.

Not in this build: the device-comparison rule Main asked for in the same message. Locally the models
are unreachable, so the comparison never reaches the guard that refuses it and a change there could
not be measured on the tree - the failure mode of 3.5.710. It moves to 3.5.715, where the live
`pay_trace` names the guard that fires (the same method that showed the health-ministry number was
already refusing cleanly on 3.5.712).

---

## 22 December 2026 - 3.5.713

Base: `347fa35` (3.5.712). Files: `app/omega/api.py`, `tests/test_stale_row_and_refusal.py`, this
file.

**A figure has to belong to now, and a give-up has to read as a refusal.** Three fixes, all on the
answer path, from the live twenty-question run of 3.5.712 at 07:26 EET.

1. **Stale figure (`_row_year_is_stale`).** «سعر البنزين في مصر؟» answered «… الغاز الطبيعي في مصر
   عام 2006 إلى 0.45 جنيه» with a source card: a real figure, a real card, the wrong year. A page
   whose title or lead carries an older year and not the current one is about that year, and its
   figure is not today's price. Rejected as `old_year_title` / `old_year_lead`. A page that states
   the current year anywhere passes, so a current price page that also cites history survives.
2. **A sourced fact answer is translated, never re-answered (`_fact_sourced_answer`).** «what is the
   capital of canada?» came back «أوتاوا. من معرفتي» with no card while the fact path had answered
   «عاصمة كندا هي أوتاوا، حسب ويكي بيانات.» with the card. The English-language fix now leaves a
   Wikidata-sourced answer to the translation leg instead of replacing it with a fresh English leg
   that knows nothing about the source. Open for 3.5.714: a deterministic English sentence for the
   two fact templates, so this no longer depends on a model call.
3. **The give-up line is a refusal (`_GAVE_UP_LINE`).** «مقدرتش أجيب إجابة كاملة، جرّب تسأل بشكل
   تاني» read as half an answer. It now says the answer could not be completed from a source it can
   vouch for and that it will not guess, and it stays tellable apart from `_UNSOURCED_REFUSAL`.

Not in this build: the fuel/phone wrapper rows (a Google News RSS link answers HTTP 400 to urllib and
its id does not decode to a URL, so the wrapper leg is dropped rather than served by the browser),
and the health-ministry number check.

Verified: full suite 68 passed / 3 failed (the three documented lock-test failures), `ci_guard`
PASSED (urlopen 107, swallowed 468, duplicates 3, unchanged), the ten questions on the tree 10/10.

---

## 22 December 2026 - 3.5.712

Base: `16ae30d` (3.5.711). Files: `app/omega/api.py`, `Dockerfile`, `tests/test_class_claim.py`,
this file, `docs/ENGINEERING.md`.

**The first measurement of search, and the first class rule that came out of it.** Twenty questions
across the kinds, live on 3.5.709 at 07:26 EET (`/workspace/search_baseline.json`): three of four
news questions answered with no card, three of four price questions refused a figure whose row
existed, and two official questions answered a number and a set of hours with no card.

The worst of them is the English news question: «did anything happen in egypt today?» answered
«Nothing major happened in Egypt today, according to the latest news» with `sources: []`. That is
not a refusal and not a source; it is a claim about the world invented in the model's voice.

**One rule, four classes.** A news claim, an official number or set of opening hours, and a
statistic are statements a reader will act on. None of them ships without the page it came from,
and each is refused with the product's own sentence when there is none. An opinion (a comparison)
and a general how-to are untouched: they do not claim a fact. The English news cue needs a recency
word beside a happening verb, so «what happened in 1948?» stays a history question.

Not in this build, and queued next: the price rows whose figure exists and is refused (fuel, goods,
phones). That is the same seam as the currency row fixed in 3.5.711 and it needs the map's own line
builder, not a second one.

Verified: 61 passed / 3 failed in a checkout (the three documented lock-test failures); `ci_guard`
PASSED; the ten live questions on the tree, 10 of 10.

---

## 22 December 2026 - 3.5.711

Base: `c671f26` (3.5.710). Files: `app/omega/api.py`, `Dockerfile`, `tests/test_curated_card.py`,
`docs/TESTING.md`, this file, `docs/ENGINEERING.md`.

**3.5.710 was rolled back twenty minutes after it deployed, and this is the fix.** The ten live
questions at 07:20 EET: four passed, and three author questions that had answered correctly on
3.5.709 came back as «ملقتش مصدر أقدر أتأكد منه». Two capitals answered correctly with no card.

**Cause, reproduced locally before the fix.** 3.5.710 added a curated-table fallback so a year
question the table holds (the Cairo Tower) would be answered before the year guard could refuse it.
The fallback had no condition on it, so it took every author question too, and the table answers
with no card; the unsourced-claim guard then refused the card-less sentence. The log line is
`curated fact answered len=23` followed by the refusal, before the fact path is ever asked.

**The fix.** The fallback runs only when the fact path has nothing (`not _fact_wanted(msg)`), so
authors and capitals keep their claim and their card and the table serves a year question. Plus:

- **An estimate is not a statistic.** «نسبة التضخم في أكتوبر؟» answered «تقريبًا 8.5٪» on 3.5.710:
  the pinned line correctly declined the month, and the model's estimate walked past the
  unsourced-claim guard because the turn was flagged as an estimate. A percentage answer to a
  statistic question with no card is refused now, whatever the turn is flagged as.
- **The curated row carries its source.** The Cairo Tower row names the page its answer came from,
  and the turn attaches it as the card.

**The rule that came out of it** is written into `docs/TESTING.md` §0: the ten live questions run
on the tree before the patch is sent, not after the deploy. 3.5.710 was shipped having run only the
three questions it was fixing.

Verified on the tree before sending: 54 passed / 3 failed in a checkout (the three are the
documented lock-test failures); `ci_guard` PASSED; and the ten live questions through the real HTTP
path, 10 of 10, with the exact answers in the message that carried the patch.

---

## 22 December 2026 - 3.5.710

Base: `554b4e7` (3.5.709). Files: `app/omega/api.py`, `Dockerfile`, `tests/test_news_guard_scope.py`,
`tests/test_stat_no_card.py`, `tests/test_stat_month_scope.py`, this file, `docs/ENGINEERING.md`.

Five defects, all measured on the live service in the twenty minutes after 3.5.708 and 3.5.709
went out. Each one is a case where the product had the right source in hand and did not use it, or
used it for the wrong question.

**1. The news-today guard dropped a currency card.** «سعر الدولار النهاردة؟» answered «ده آخر
تحديث للبنك المركزي، من 21 ديسمبر، مش سعر النهاردة» - a sentence that denies being today's
figure - and the guard, handed the answer's own card as if it were a news row, dropped it
(`WC028`), after which the price guard refused an answer that had been sourced a millisecond
earlier (`WC037`). The answer's cards are news evidence only on a news turn now. Live result after
the change (local, same build): the dollar, euro and riyal questions answer with the Central
Bank's figures, its date and its card.

**2. A statistic with no card is a claim.** «نسبة البطالة في أمريكا؟» answered «تقريبا 4.2٪.
البيانات مأخوذة من مكتب الإحصاءات الأمريكية» with `sources: []`. The unsourced-claim guard looks
for a bare name and let an approximate figure through, and the sentence credited an office nobody
consulted. A percentage answer to a statistic question now needs a card, the same as a name.

**3. A month is part of the period.** «نسبة التضخم في أكتوبر؟» answered with the November line.
Each pinned row now names the months it covers and declines another month.

**4. A year question the table holds is answered.** «متى اتبنى برج القاهرة؟» was refused by the
year guard while the curated row has held 1961 since 3.5.708. The curated answer is reached before
the guard now.

**5. A trailing question word broke the entity.** «عاصمة أستراليا إيه» kept «إيه» in the subject,
so the lookup searched for «أستراليا إيه», found nothing, and the capital fell back to the curated
sentence with no card. The trailing question words are dropped like the leading ones; capitals now
answer from the claim with the item as the card.

Known gap carried into 3.5.711: the curated table's answers (the Cairo Tower year, and any capital
it still answers first) carry no card. The row is hand-verified, but the reader cannot see where it
came from. The fix is a source on the row, not a new path.

Verified: 50 passed / 3 failed in a checkout (the three are the documented lock-test failures);
`ci_guard` PASSED (urlopen 107, swallowed 468, duplicates 3); 23 tests across the three new files.

---

## 22 December 2026 - 3.5.709

Base: `2aea19f` (3.5.708). Files: `app/omega/api.py`, `Dockerfile`, `tests/test_fact_guard.py`,
this file, `docs/ENGINEERING.md`. The stat-scope change shipped first as 3.5.708 and is recorded
in that commit's message; this entry covers the build that follows it.

**The fact question is answered from the source, not from memory.** Measured on 3.5.706 at 06:58
EET: `POST /api/webchat` «مين مؤلف كتاب الأيام؟» answered «محمد عبد العزيز … من معرفتي», and the
`/health` pay_trace from five hours earlier shows the same question answered «نجيب محفوظ», both
with `sources: []`. The author is طه حسين.

Two defects, one visible and one behind it:

1. `_curated_fact()` compares ask lists written with hamzas against a normalised message
   («مؤلف» becomes «مولف»), so **no** «مين مؤلف …» question ever reached the curated row that
   already held the right answer. Both sides are normalised now.
2. Anything the table does not hold went to the model, and the no-source net only fires on a
   refusal phrase, never on a confident wrong name.

For an author or a capital question the turn now reads the claim: the work's Wikidata item
(P50 author, P36 capital) and its label, with the item as the source card. Prose extraction was
tried first and rejected: it read «حقوق التأليف والنشر» as an author, and answered «الاتحادية»
as the capital of both Australia and Nigeria - a confident wrong answer with a card, which is
the defect, not the fix. A question with no claim returns nothing and the turn continues as
before. The prefilter is a pure regex test, so an ordinary turn pays nothing; the read runs in
`_in_exec`, never on the event loop, and costs 0.5-0.75s on a fact question.

Found while wiring it: `_loop_open_note()` (3.5.673) used `_os` with no module-level import, so
every on-loop outbound call raised `NameError` instead of reporting. Fixed, with a test.

Verified: 34 passed / 3 failed in a checkout (the three are the documented lock-test failures);
`ci_guard` PASSED with urlopen 107, swallowed exceptions 468, duplicates 3.
`tests/test_fact_guard.py` covers the curated reachability, an uncurated author from the claim, a
capital from the claim, an item with no claim, the price and ordinary-request prefilter, the
loop-guard regression, and one end-to-end `POST /api/webchat` that returns the author and the card.

Customer-facing Arabic added, for Main's approval:
- «{work}» من تأليف {author}، حسب ويكي بيانات.
- عاصمة {country} هي {capital}، حسب ويكي بيانات.

Live state after deploy: recorded in the report for this build.

---

## 20 December 2026 - 3.5.636

Base: aa07480 (3.5.635). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The card was dying at the news barrier, not at the exit guard.** 634's table showed the dollar
turn with `cards_map 1, cards_after 1, cards_pre_net 1, cards_net 1, cards_exit 0` on three turns
out of three: the card survived the map, the wrapper and the answer net, and was gone before the
price guard looked at it. The site is the news barrier at 40581. It ran on the dollar question,
fetched Google News, refilled nothing, and then took the `else` branch - `answer = _NO_SOURCE_LINE`
and `sources = []` - on an answer that already had a card and a date. The exit guard was then
handed an empty card and refused, and it took the blame for a clear that happened upstream.

Now the barrier does not run at all on an answer that already carries a card, and if it does run
and finds nothing it leaves a carded answer alone instead of replacing it. The refusal path for a
genuinely card-less answer is unchanged.

Verified: twelve gates, `ci_guard`, and the measurement that found it - the nine-question table
before and after, with the dollar expected to answer with its card and its date.

## 20 December 2026 - 3.5.635

Base: 59e6cb3 (3.5.634). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The leg probe no longer runs while the process is cold.** Measured on one build, same
question, same hour, quiet site: the distance question took 36.2 seconds with the leg probe
running inside the turn and 7.8 seconds without it, and the fast bands returned to 1.8 / 2.2 /
2.6 at the same moment. The probe runs once per boot and we boot roughly thirty times a day, so
every deploy paid for a full leg chain during its own cold start. It now waits 45 seconds before
its first pass; the six-hourly passes are unchanged.

It does **not** change what the probe does or what it reports, and it does not touch the answer
path. The proof is a measurement, not a claim: the same question in the same window with the
probe staggered, expected to hold at the 7.8-second band.

## 20 December 2026 - 3.5.634

Base: e82233d (3.5.633). Files: `app/omega/api.py`, `app/omega/source_map.py`, `Dockerfile`,
this file.

**One turn, one record.** 633 gave a turn a ring row only when the source map was consulted, and
`mark` fell back to the newest row when its key matched nothing. So a turn that never reached the
map - every fuel turn, and every question that is not gold, fx or a match - wrote its counts into
the previous turn's row. The first live reading after 633 showed it: one row for two turns,
`cards_map 1` from the dollar and `cards_after 0` written by the petrol turn, and three labels for
two turns. The record was a mixture and could not be used.

Now every chat turn opens its own row before anything is fetched, a fetch stamps that row instead
of appending a second, and a mark with no key writes nothing at all rather than the newest row. A
turn that refuses without touching the map is visible in the ring instead of leaving no trace,
which is what the ten-petrol-turn experiment needs.

Nothing in the answer path changed. This is the instrument only, so the next reading is a table
rather than one row and nine silences.

## 20 December 2026 - 3.5.633

Base: 2fb40dd (3.5.632). Files: `app/omega/api.py`, `app/omega/source_map.py`, `Dockerfile`,
this file.

**The instrument keeps a sequence.** 631 recorded one `emit` label with a last writer, and on the
first live fx turn the exit guard's label overwrote the two that would have named the site, so the
reading narrowed the window and not the culprit. `emits` now keeps the order (last six), and two
more counts are taken: `cards_after` immediately after the route receives the reply, and
`cards_pre_net` immediately before the answer net. With `cards_map` from 631, one turn bisects the
block instead of narrowing it again.

**A boot guard that always failed.** `_SERVICES_PAGE` was built at import and called
`_plans_unbuilt_html`, which reads `_SERVICES` - a table defined 21,000 lines below it. Every start
raised `NameError: name '_SERVICES' is not defined` and logged `guard failed: plans:unbuilt`, which
is how a log line stops being read. The real page is built on first request by `_services_page()`;
the import-time value is only its fallback, so it no longer calls a table that does not exist yet.

**Three findings from PROOF's first run against our own site.** `/login` carried no meta
description and no canonical; `/personality` carried no canonical. Both pages now carry them, with
absolute canonical URLs. The «رجوع للمحادثة» pill also gained `max-width: calc(100% - 24px)` and wrapping. **That one is
not a fix and is not recorded as one.** The clipping I was handed was an artefact of PROOF's own
screenshot - headless Chrome has a 500 px minimum window, so a 390 px capture is a crop - and the
pill measures 95x44 with 12 px of margin at 320 and 390 on live 631 with no overflow. The CSS stays
because a width limit on an absolutely positioned pill is cheap and cannot hurt.

**The 320 relayout for `/login` and `/signup`**, from the patch measured on a real build: at
320x568 the login document goes from 725 px with 157 px of scroll to 568 with none, `/signup` from
570 to 568, the mark from a 64 px block to 28 px in the top bar, and the footer from 125 px stacked
to 32 px on one line. 390 and 1440 are unchanged in every number, and footer tap targets stay 23 px
- the patch says so in its own notes rather than leaving it to be discovered.

Verified: twelve gates, `ci_guard`, the instrument gate (the sequence appends and keeps order), the
login and personality heads carrying both tags once each, the pill's CSS present, and no
`plans:unbuilt` line in a fresh import's log.

## 20 December 2026 - 3.5.632

Base: fe14ff6 (3.5.631). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The visitor's URL was fetched without the guard that already existed.** `_page_text` called
`urllib.request.urlopen` on a URL taken from the visitor's message, with urllib's default redirect
following and no address check, and the chat path reaches that function from nine places. The
guard for exactly this - `BLOCK_NETS`, `_ip_blocked`, `resolve_public` - was wired to the
security-check routes only. So a visitor who could get a URL in front of the reader could ask the
server to fetch the cloud metadata address or a loopback port and read the body back.

The fix uses that guard and adds no second one. `_public_fetch_target` resolves the name once,
refuses any answer inside `BLOCK_NETS`, and returns the address to connect to; the connection
class dials that address rather than looking the name up again, so a rebinding answer cannot
change it between the check and the socket. Every redirect hop is a new request and passes through
the same handler, so a public page that redirects to a private address is refused at the hop.
The 500 KB cap and the 15 s timeout are unchanged.

Verified: metadata address, loopback port, the loopback name (a rebinding answer), RFC1918, IPv6
loopback and `file://` all refused; a public host allowed; a normal public page still read; a
loopback page reads as nothing rather than as a body. The nine callers of `_page_text` are
untouched, because the fix is in the one function they all reach.

## 20 December 2026 - 3.5.631

Base: afdcced (3.5.630, the docs stamp). Files: `app/omega/api.py`, `app/omega/source_map.py`,
`Dockerfile`, `docs/SECURITY.md`, this file.

**An instrument, and nothing else. No answer changes.**

The dollar question returns a refusal while the Central Bank's row is in the response's own
provenance: the map builds the answer and a card, the early route returns both, and the customer
receives `sources: []` and the discard sentence. 628 added a card to the provenance sink and
changed nothing, because the sink is not what empties `resp["sources"]`. So this build does not
guess, it counts.

Every `/diag/sources` record now carries `cards_map` (what the map returned), `cards_net` (what
survived the answer net) and `cards_exit` (what the exit guard saw), plus `emit`, a short label
naming the last thing that touched the answer - `map`, `net`, `negation`, `price_guard`,
`exit_discard`, `exit_outage`, `exit_nosource`. Numbers and one word, no text and no hash, so the
ring stays safe to publish. The counts are written by `source_map.mark()`, which finds this turn's
record by a key carried from the fetch to the route, and falls back to the newest record for a
kind whose fetch the route never sees - fuel's route is one of those.

`docs/SECURITY.md` gains the deploy-key rule: the private key never appears in the repository, a
log, a build artifact or a message, and if it does it is rotated the same day.

It does **not** fix the disappearing card, the fuel row that carries no figure, or the sentence a
legitimate empty row should get. Those follow on this instrument's reading.

---

## 20 December 2026 — 3.5.629

Base: baeba42 (3.5.628). Files: `app/omega/api.py`, `Dockerfile`, this file.

**Three facts, three sentences.** One string used to mean "we could not reach the page", "we found
the answer and threw it away", and "that is not in our list", so a customer could not tell an outage
from a guard eating a correct answer - and neither could the style trainer, which scored a guard
swallow as an outage this morning. Approved wording, three constants:

- `_SRC_UNREACHABLE_LINE`: «مش قادر أوصل للمصدر دلوقتي، فمش هخمّن رقم. جرّب تسألني بعد شوية.» Used by
  the exit guard when the map recorded a failed fetch on the turn (`map_failed`).
- `_GUARD_DISCARD_LINE`: «لقيت المصدر بس مش متأكد من الرقم، فمش هخمّن.» Used where an answer was
  produced and discarded - `_price_guard`, `_answer_net`, and the exit guard's price branch - and
  logged as `guard_discard` so it can be counted. It is an alarm, not an answer.
- `_PRICE_UNKNOWN` unchanged: «مش معايا أسعار الخدمات دي من قايمة الشغل. قولي محتاج إيه بالظبط؟»

Reach gate, tree /tmp/t629: five distinct strings; each of the three emitters carries its own
constant read from the source; the discard is logged distinctly; and a raised map fetch sets the
outage flag on the turn. Six of six. Twelve gates GREEN, `ci_guard` PASSED after the first attempt
failed on one new swallowed exception in the flag write - the baseline is a ratchet and the swallow
came out.

---

## 20 December 2026 — 3.5.628

Base: 14e5d92 (3.5.627). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The fx route now declares its source the way the fuel route does.** Live on 626 the map fetched
the bank's row - the diagnostic ring recorded `cbe`, verdict `rows`, rows 1 - and the response went
out with `sources: []` and `tool: source_map`, so every guard that reads sources believed a correctly
sourced answer was unsourced, and one of them put `_NO_PRICE_ROW_LINE` in its place. `_map_first_answer`
registers its row with `_prov_add`, exactly as `_live_rows_answer` does at 45750; a card returned only
inside the function's own tuple was not the same bookkeeping.

Reach check on the tree: with the fetch replaced by a real-shaped cbe row, the function returns the
bank sentence and its card, and `_PROV_SINK` now holds `{title, url, snippet: ""}` for the bank page.
Twelve gates GREEN, `ci_guard` PASSED.

Live gate owed: the dollar question's response must carry a non-empty `sources` with `cbe` in the URL,
plus the figures and the bank sentence; fuel and gold unchanged.

---

## 20 December 2026 — 3.5.627

Base: 0116403 (3.5.626). Files: `app/omega/source_map.py`, `app/omega/api.py`, `Dockerfile`, this file.

**The public decision ring carries the decision, not the person.** `/diag/sources` is public and its
entries held a ten-character sha1 of the question and the question's length. The hash added exactly
one thing: the power to confirm that a specific question had been asked recently. That is a fact
about a customer, not about the system, and a stable identifier per question is the thing that
becomes a leak when someone adds a feature. Both fields are gone; the entry keeps the timestamp, the
kind, the source names and row counts, the verdict and the milliseconds, which is everything the ring
was used for today.

Reach check on the tree: a remembered entry now has keys `at, kind, ms, sources, verdict` and no `q`
or `qlen`. Twelve gates GREEN, `ci_guard` PASSED.

---

## 20 December 2026 — 3.5.626

Base: b5e7c94 (3.5.625). Files: `app/omega/api.py`, `Dockerfile`, this file.

**A rate comes from the bank, not from a news search.** On 625 the dollar question refused with
«مش لاقي مصدر واضح عن السعر النهاردة» - the sentence the exit guard puts on a price answer with no
figure. The answer had been coming from a live search row, and when that row stopped arriving the
turn refused a rate the whole country knows. `_map_first_answer` now treats a currency question as
`fx` even when `classify` would not: the bank's own page answers, the approved age sentence decorates
a row that is not today's, and if the bank cannot be reached the raise lands in the function's own
except and the turn falls through to the feed line that names its provider. It never falls through
to a no-source refusal for the dollar.

Reach gate, tree /tmp/t626, six of six: the question is fetched as `fx`; the answer leads with «ده
آخر تحديث للبنك المركزي، من 17 ديسمبر، مش سعر النهاردة.»; both other phrasings route the same way;
gold stays gold and is not hijacked; and a raised bank failure returns nothing here, so the turn
falls through rather than refusing. Twelve gates GREEN, `ci_guard` PASSED.

Correction to my own report of 10:45: `classify` does return `fx` for the dollar question, so the map
was fetching for it all along. `/diag/sources` showed no `fx` entry because its ring holds twelve and
my own fuel turns had filled it - the instrument again, this time by capacity rather than by scope.

---

## 20 December 2026 — 3.5.625

Base: 56a8def (3.5.624). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The fx age sentence, in the function that actually builds the answer.** 624 put it in
`_live_rows_answer`; the live gate showed the fx answer unchanged, because the fx answer is built by
`_map_first_answer` (the 621 path that also strips the day word for gold/fx/match). Same citation
shape, two builders. This build puts the approved sentence where the fx line is assembled, for
`kind == "fx"` when the row's day is not today in Cairo, with the date substituted from the row and
never written by hand. Only a `cbe` row gets it: if the fx route falls through to another site, the
sentence would credit the bank for someone else's figure.

Reach gate, tree /tmp/t625, through `_map_first_answer` with its fetch replaced by a fixed row, so
the test exercises the function the live path uses rather than a helper beside it: an old cbe row
leads with «ده آخر تحديث للبنك المركزي، من 17 ديسمبر، مش سعر النهاردة.»; a row dated today does not;
a non-cbe source does not; and 621's day-word strip still fires on the same path. Four of four.
Twelve gates GREEN, `ci_guard` PASSED.

The lesson recorded with the build, because it is the third time today: a unit test built from the
function you have just edited proves the branch and not the reach. The row must be shaped the way
the live path shapes it, and the entry point must be the one the request enters.

---

## 20 December 2026 — 3.5.624

Base: dba6e95 (3.5.623). Files: `app/omega/api.py`, `app/omega/source_map.py`, `Dockerfile`, this file.

**Three parts, one window, approved by Main.**

1. **A 200 that means "rejected" is not a page.** CBE's WAF answers the map's own user agent with
   HTTP 200 and a 269-byte "Request Rejected" body, so a blocked fetch and an empty page were the
   same thing to every caller: no rows, no error, an answer that quietly changed shape. `_get` now
   checks the marker first and unconditionally, and applies a size floor only to an HTML body where
   rows were expected (`_gold`, `_fx`, `_mobile`). A small JSON source is untouched. Both paths log
   the host and the reason.
2. **The reply's punctuation is normalised at the finish.** A space before an Arabic comma,
   question mark or full stop is collapsed when an Arabic letter precedes it. Fenced code is held
   out byte for byte, Latin text never matches, and it logs when it fires. «على ،» comes out
   «على،» and that is the cut defect, not this one.
3. **The Central Bank's own update day leads the rate answer** when it is not today, in approved
   wording: «ده آخر تحديث للبنك المركزي، من <row date>، مش سعر النهاردة.» The date is substituted
   from the row, never written by hand.

Reach gate, tree /tmp/t624, fourteen of fourteen: «بص ،» -> «بص،» and «على ،» -> «على،» with no
other character changed; Arabic question mark and full stop; a fenced code block with a trailing
space byte-identical, and a mixed reply where only the prose changed; an English « .» untouched; a
269-byte rejection raises with the host named; a small JSON source returns its rows; a tiny HTML
body where rows were expected raises; a real-shaped CBE page still parses to four currencies; an old
cbe row leads with the approved sentence and a today row does not. Twelve gates GREEN, `ci_guard`
PASSED.

Post-deploy measurement owed (Main 09:57): the fuel question several times, recording whether the
empty-row outcome still occurs. The WAF guard is a candidate author of that intermittent, so the
answer decides whether the classifier item shrinks to the refusal shape alone.

---

## 20 December 2026 — 3.5.623

Base: 8bf54ff (3.5.622). Files: `app/omega/api.py`, `Dockerfile`, this file.

**Batch 1 of the timeouts: the loop block, on the two sites that would still hurt.** `_out_timeout(cap)`
bounds an outbound call by what is left of the turn's deadline: a site keeps its own cap, and inside a
turn the call is additionally clamped to the remaining budget with a two-second floor. Outside a turn
there is no deadline and the cap is the cap, so the builder job and scheduled work are unchanged. It
logs only when the clamp bites.

Applied to `_judge0` (cap 30, the code-runner leg) and `_pub_http` (cap 45, six calls per publish),
plus `_paiza`'s 30-second poll deadline, worst first. Reach gate, tree /tmp/t623: no turn -> 45 and
30 unchanged; turn with 10s left -> 8.50 for both caps; turn with 100s left -> 45, unclamped; turn
already spent -> 2.00 floor; and both `urlopen` sites read from the source carry
`timeout=_out_timeout(...)`, so the gate fails if the change does not reach the call. Eight of eight
pass. Twelve gates GREEN, `ci_guard` PASSED after the first attempt failed on one new swallowed
exception in the clamp's own log line - the baseline is a ratchet and the swallow came out.

---

## 20 December 2026 — 3.5.622

Base: 3e2ba93 (3.5.621). Files: `app/omega/api.py`, `Dockerfile`, this file.

**Reach, not just the branch.** 621 stripped the today-word on the source-map path, and its live gate
showed the symptom alive on the most ordinary price question: «سعر بنزين 92 كام؟» answered «أسعار
البنزين والسولار اليوم السبت في مصر ... (المصدر: مبت، 2026-12-19)». The row is a day old, its own
date is printed beside the claim, and the sentence still says today. The cause is reach: that
question is `ambiguous` to `_price_ask_kind`, so it never enters `_map_first_answer`, and the answer
is copied from the row by `_live_rows_answer`, not written by a model. Route two, decided by Main:
the text changes, not who answers. `_live_rows_answer` now drops the today-word from a row that is
not today in Cairo; the date already in the line does the work. «اليوم السابع» is held out of the
match as an outlet name, the same way `_news_today_fix` holds it.

Reach gate, same row text and same question, only the date differs (`/tmp/reach622b.py`, tree
/tmp/t622): today 2026-12-20 -> «أسعار البنزين والسولار اليوم السبت في مصر. (المصدر: مبت،
2026-12-20)», word kept; 2026-12-19 -> «أسعار البنزين والسولار السبت في مصر. (المصدر: مبت،
2026-12-19)», word gone. Outlet case keeps «اليوم السابع» intact. Twelve gates GREEN, `ci_guard`
PASSED.

Recorded, not fixed here (Main 09:10): `_price_ask_kind('سعر بنزين 92 كام؟')` returns `ambiguous`
while the question reaches a price answer. The only price value the function has is `market`, and
`market` alone would not answer fuel either, because `_market_price_line` abstains without a metal
subject. Two-part item, measured before it is cut.

---

## 20 December 2026 — 3.5.621

Base: 6b18e2f (3.5.620). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The day word belongs to the customer's clock.** The source-map path copied a publisher's snippet
verbatim, so «أسعار البنزين والسولار اليوم 10 ديسمبر 2026» put the publisher's "today" in front of a
nine-day-old row. Now, when the row's date is not today in Cairo, the today-word is removed from the
line and the row's own date is named instead; a `gold`/`fx` row with no figure at all is not an
answer and goes to `_NO_PRICE_ROW_LINE` rather than to a page with a date attached.

Not in this build: the "17 unbounded sites" deadline. That item is void - every one of those sites
passes a timeout (3 to 45 seconds, all bounded); the earlier count came from a scan that looked four
lines past each `urlopen(` and reported a miss as absence. The two that would still hurt if they
fire on the chat path are `_pub_http` (45s) and `_judge0` (30s), and they belong in the batch order.

Verified: twelve gates GREEN (`run_gates.sh /tmp/t621`), `ci_guard` PASSED. Live gate owed: a fresh
row still says «النهاردة», an old row names its date and never says it, and a price row with no
figure returns the refusal line.

---

## 20 December 2026 — 3.5.620

Base: 4faa6e7 (3.5.619). Files: `app/omega/api.py`, `Dockerfile`, this file.

**The outer marks existed and could not be read.** 618 added `req_in`, `req_out` and `save_done`,
but the stage ring was written by `_stage("pre_return")` inside the turn, so the snapshot was taken
before the two marks that come after it - the table ended at `impl_done` every time. Measured on 619:
`req_in` 1, `enter` 0, `gate_in` 146, then `impl_done` and nothing.

The ring is now snapshotted by `_stage_flush()` at the very end of the request, after `save_done`.
`pre_return` stays as an ordinary stage mark. Twelve gates GREEN, `ci_guard` PASSED.

Live check: one turn's table must end with `req_out` and `save_done`, and the price question's table
must show where its 9-15 seconds sit relative to them.

---

## 20 December 2026 — 3.5.619

Base: 49fbba3 (3.5.618). Files: `app/omega/api.py`, `Dockerfile`, this file.

**3.5.618 did not fix it, and the interleaved gate is what said so.** On 618, three rounds of a
price question and an advice question fired together: the price line was exact 1 of 3 and the
advice question was clean 2 of 3. The cause is that `_TURN.reset(_tok)` runs at 40797, before the
exit guard at 40975, so the guard's `_TURN.get()` returns the pre-turn value, my fallback went back
to the shared `_LAST_MSG` slot, and the old behaviour returned.

The guard now reads `_msg_txt` first - the message read off the turn dict at 40864 and held as a
local, which survives the reset. The `_LAST_MSG` write onto the turn dict from 618 stays, because
the other reader (40237) runs before the reset.

Verified: twelve gates GREEN (`run_gates.sh /tmp/t619`), `ci_guard` PASSED. The live check is the
same interleaved gate: three rounds, price exact 3 of 3 and advice clean 3 of 3.

---

## 20 December 2026 — 3.5.618

Base: b9bee9d (3.5.617). Files: `app/omega/api.py`, `Dockerfile`, this file.

**One customer's message could decide another customer's answer.** `_LAST_MSG = [""]` is a
module-level list written by every request (api.py:42684) and read on the answer path at 40237
(`_de_list`) and 40975 (the price exit guard). With two turns alive at once the slot holds whichever
request wrote last, and on 617 at 05:35 that produced both directions inside one minute: an advice
turn read a price question and had its answer replaced by the price refusal, and a price turn read
an advice question, the price rule stood down, and the model's own 5د refusal went out. It also
explains why 617's gate passed four runs and failed the fifth - a sequential three-of-three never
has two turns alive.

The message now goes onto the turn dict as well, and the exit guard reads the turn first:
`_own_msg = str((_TURN.get() or {}).get("msg") or _LAST_MSG[0] or "")`. One change closes both
directions and the `_de_list` read.

**The stage table now covers the whole request.** `req_in` is marked before the body is read,
`req_out` on the way out, and `save_done` after the turn write returns. The table used to start at
the turn and stop at `impl_done`, and the biggest blocks carry an empty task label because they land
outside it - on 617 a 15.70s price turn accounted for only 6.3s of stages.

Not in this build, deliberately: the deadline on the 17 timeout-less chat-path sites and the day-word
routing on the source-map path. They are the next build, so this one stays small enough to measure.

Verified locally: `_price_exit_refuses` returns False for an advice answer and True for the Mars
chair refusal; twelve gates GREEN (`run_gates.sh /tmp/t618`); `ci_guard` PASSED (31 files, urlopen
108, swallowed 469, dup 3).

Live gate owed: **interleaved**, not sequential - three Mars chair asks and three advice asks with
two turns alive at once, because a sequential gate passes with this bug in place.

---

## 19 December 2026 — 3.5.617

Base: 80b3dc4 (3.5.616). Files: `app/omega/api.py`, `Dockerfile`, this file.

**One rule, not a patch.** A price question that reaches the model and comes back with no figure
and no source is answered by the product's own line, `_NO_PRICE_ROW_LINE`:
«مش لاقي مصدر واضح عن السعر النهاردة، فمش هخمّن. جرّب تسأل تاني بعد شوية.» The same constant now
backs the existing no-relevant-source branch of `_price_guard`, so there is one string, not two.

Why: on 616 the Mars-chair question «سعر كرسي المريخ كام؟» came back in the model's voice
(«محتاج أشوف المصدر، مش هخمّن…», prompt rule 5د plus a sentence 5د forbids), and the ticket
question produced nine different model-voice wordings. The cause was not 616 - its diff is 32
timing lines inside `_fx_answer` - and `_price_answer` returns `''` for that phrasing, so no
deterministic answer existed and the model was free to invent one. The exit guard's own-service
exemption was the hole: `_own_price_ask_mine` treats any unclear price ask as "ours", so it read
the Mars chair as a question about our price list and stood the guard down.

Order in `_price_exit_refuses` is now: a card, our own row, a `price_row` turn, an fx answer that
tags itself and names `open.er-api.com`, an answer carrying a figure or a date, and only then the
new rule. An answer with a figure is left to the rules below it, which is how the owner's dated
last-price line («ده آخر سعر عندي، من 10 يونيو…») survives unchanged.

Verified locally on the 617 tree: `_price_exit_refuses` returns True for the Mars-chair refusal and
for a figueless ticket refusal, False for the dated last-price line, for the fx answer with its
tag, for «سعر البوست كام؟» → «البوست 50 جنيه.», for any answer carrying a card, and for a
`price_row` turn; and False for a non-price question. Twelve gates GREEN
(`run_gates.sh /tmp/t617`), `ci_guard` PASSED (31 files, urlopen 108, swallowed 469, dup 3).

Live verification owed after deploy: the Mars-chair question three times with pauses, asserting
the fixed line exactly; the ticket question three times, asserting a fixed line; and the five-turn
series unchanged (1.7 / 1.4 / 3.8 / 2.1 / 10.3 on 615).

---

## 19 December 2026 — 3.5.616

Base: 3.5.615 (`b189516`). The last unexplained cost on every message.

`early_done` reads 586-1029ms on every turn, including «السلام عليكم», and `_fx_answer` returns
`None` for a greeting before it ever reaches the rates. Stage marks cannot see inside it: it runs in
the executor, the context is copied into the worker and nothing comes back, so the two halves are
timed in `_FX_PROBE` and published on `/health` as `fx_probe` - `convert_ms` up to the point the
function could have returned for a non-rate message, `decide_ms` for the rate-word decision after it.

No behaviour changed. This build exists so the per-message second can be named before anything is
moved, which is the rule the whole evening has been about.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.615

Base: 3.5.614 (`46fc7f2`). A ten-second tail on the loop.

`_fx_answer` (api.py:22525) reaches `_fx_rates()` (32145), which is a synchronous
`urllib.request.urlopen` with a **10-second timeout**, cached for an hour. On a cold cache - every
new process, and every hour after - that call sits on the event loop, so one slow upstream blocks
every request in the process for up to ten seconds. It is the only member of tonight's block family
with a ten-second shape, and the shape matches the 2.966-7.416 second blocks the infra watch
recorded at 20:13 and the ten-second stalls chased since the morning.

The early rate answer now runs in `_in_exec`. One change, nothing else in the build.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.614

Base: 3.5.613 (`2830fc6`). A stage name that lied, and the instruction it produced.

The stage called `fx` measured the interval after the source-map lookup and the early rate answer,
not the rate stage. It read 1030ms on every message, including «ازيك عامل ايه؟», and that reading
produced a wrong instruction - make the currency stage conditional - before the code was read. It is
the fifth instrument tonight to name something it was not measuring, and the same class as a feed
timestamp printed as an event date.

Two marks split the interval so the next measurement attributes it: `map_in` before
`await _in_exec(_map_first_answer, msg)`, `map_out` after it, and the old `fx` mark is now
`early_done` and says what it measures. Inside that interval sit the map lookup in the executor and
`_fx_answer`, which can reach `_fx_rates()` - a synchronous HTTP call on the loop when the hourly
cache is cold.

No behaviour changed. This build exists so the next one can be measured through a stage whose name
can be trusted.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed** - the hold window runs
to 19:20Z.

---

## 19 December 2026 — 3.5.613

Base: 3.5.612 (`2dfdc1b`). We were paying for our own churn.

Eleven builds tonight, one every five to eight minutes, and the first turn on a fresh process costs
5.9 to 7.6 seconds against 4.3 on a settled one. Almost every turn a customer took landed on a cold
process, because we replaced it every few minutes.

`_warm_turn` runs one internal turn through the same handler ten seconds after boot, in a thread,
with no network hop - the same `webchat(_synthetic_request(...))` path the web test already uses.
The first real visitor lands on a process that has already served a turn, and the boot is not
delayed by it.

The other half is policy rather than code: one deploy per twenty minutes at most, and no deploy for
a change already covered by a build in the same half hour.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.612

Base: 3.5.611 (`aee3fc8`). The source guard, shipped alone because it is what keeps the current
junk out of an answer.

`news_dates` on 611 showed the six rows behind «ايه اللي حصل في مصر النهاردة» resolving to
**www.facebook.com, aawsat.com and www.365scores.com** - not articles at all, so the date rule had
been asking a football scores page for a publication date and a Facebook page for one it could never
carry. The outlet list is now the guard: a row whose host is not a listed Egyptian outlet is dropped
by construction (`_news_host_ok`), not caught one at a time by a rule.

If that leaves nothing, the answer is the honest one. A product that says it does not know is worth
more than one that says a football result happened in Egypt.

Checked against known rows: a facebook row and a scores row are both dropped, a youm7 article with a
publisher date prints «19 ديسمبر — ...».

**Not built, and it is tomorrow's design:** the three-step leg - outlet whitelist, sitemap for
article URLs, article page for `datePublished`, an outlet that cannot supply both is out with the
reason stated. Sitemap `lastmod` is an edit time and is never printed as a publication date; a
sitemap index is not a list of articles. youm7 disallows non-Googlebot in robots.txt and answers an
empty channel to everyone else, so it is respected rather than worked around.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.611

Base: 3.5.610 (`555c713`). The counter's first reading was six rows, six unreadable, none
unreachable - so the pages open and carry no publisher date. This build carries the fact that
decides why: **the host the page actually landed on**.

`_page_text` records the final host after any redirect in `_PAGE_FINAL_HOST`, and `news_dates`
carries it per answer (`host`, plus up to four distinct `hosts`). If the six resolve to
news.google.com then the news leg has never been reading publisher pages - it has been reading
Google's redirect shell, which has text and no publisher markup, and "unreadable" was the honest name
for a source that cannot be read by construction. If they resolve to the outlets, the shell is not
the cause and the markup search is.

**The stage timer starts at the door.** `_stage("enter")` now runs before `gate_in`, because the
stages summed 4.1 seconds of a 10.1 second turn: the clock was starting at the first stage rather
than at the request, so 40% of the answer was outside the instrument.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.610

Base: 3.5.609 (`841f3d8`). Two counters, both because a number was being inferred from a label.

**`n_flight` on every loop-lag block.** The seven blocks of 2.966 to 7.416 seconds at 20:13 could
not be attributed: the ring said `/api/webchat`, the task label said `legs_probe`, and nothing said
how many turns were in flight, so the reading became a story in both directions. The count is now a
field of its own on every entry. The route string already carried it, but only as text inside
`concurrent(n)` - a fact a reader has to decode is a fact that gets skipped.

**`news_dates` on `/health`.** The last five news answers, each counted by what its rows' dates
turned out to be: verified-today, dated-old, unreachable (the page would not open) and unreadable
(the page opened and states no published date). Until now all four were "the date was not read", and
an Arabic-slug encoding bug hid inside that bucket for weeks looking exactly like a publisher
problem. The unread sentence now shipping live is evidence of a gap as much as of a fix, and this is
the counter that shows which gap.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.609

Base: 3.5.608 (`d8f70ec`).

**The four approved sentences ship verbatim**, and the cause decides which one is used:

- price older than thirty days, under a today question: «ده آخر سعر عندي، من 17 ديسمبر، مش سعر
  النهاردة.» - the date is in the sentence, not in a bracket at the end;
- a today question with nothing from today in the feed: «مفيش حاجة من النهاردة في الأخبار اللي
  وصلتني.»;
- a date that could not be read: «مقدرتش أتأكد من تاريخ الخبر ده من صفحة الناشر، فمش هقول عليه
  النهاردة.»;
- a publisher page that would not open: «صفحة الناشر مش راضية تفتح معايا، فمش قادر أتأكد من تاريخ
  الخبر.» - `pub_unreach` on the row is what separates this from the one above, because
  `_article_date` answers "" for both.

The undated sentence also stops printing a broken outlet: a source field that does not look like a
name is replaced by the host (`_outlet_name`), which is where «(ااوسات.» came from.

**`stages` on `/health`.** The ring could only say `/api/webchat` for seven blocks of 2.966 to
7.416 seconds in one minute, and the static walk names four candidates - `_web_gate` (already
awaited, its store read already in `_in_exec`), two `_price_answer` call sites that are plain sync
calls, and `_anon_known`'s `_kv_get` on the anonymous path - none of which accounts for seven
seconds on its own. The stages were already marked in the turn; they are now timed, per turn, and
the last eight turns are published, so the next burst names the stage. Nothing is moved until a
stage is named.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.608

Base: 3.5.607 (`a4c629f`). 607 fixed the encoding and the live box still printed no date. Two more
reasons, both ours.

- **A cache hit returned no date.** The published date was only captured on a fetch that missed
  `_PAGE_CACHE`, so any page another leg had already fetched - which is most of them, and every row
  on a repeated question - came back with no date, read as unread, and was dropped from a today
  question. The date now travels in the cache entry and is restored on a hit.
- **`_page_text` returns `None` when it cannot read a page**, not an empty pair, so unpacking it
  raised and `_article_date` answered "no date" for a page that was simply unreachable. It now
  handles the `None` and falls back to the day in the URL path.

Checked: the same youm7 article returns `2026-12-19` on a cold fetch and again on a cache hit, and a
host that does not resolve returns the path day instead of raising.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.607

Base: 3.5.606 (`905d1f1`). The date was never being read, and the reason was ours.

606 could only ever refuse the today question, because every row came back unread. The cause is not
the sites and not the markup: `urllib` cannot send a request whose path contains Arabic - it raises
`UnicodeEncodeError` before the request leaves the process - and almost every Egyptian outlet
carries an Arabic slug in the article URL.

Proven against a live youm7 article, both ways from the same box:

- the raw URL raises `UnicodeEncodeError: 'ascii' codec can't encode ...` and nothing is fetched;
- the same URL with a percent-encoded path answers **200**, and the page states
  `article:published_time` `2026-12-19T19:29:01Z` and `datePublished` `2026-12-19T19:29:01+02:00`.

So the site does not refuse our egress, the markup is exactly where we look, and the cache was not
the problem. `_page_text` now percent-encodes the path and query when the URL is not ASCII, keeping
its cache keyed by the original URL. After the fix, `_article_date` on that same article returns
`2026-12-19`.

This is also why the news leg's date rule could only refuse: unread meant undated, and undated means
dropped from a today question.

12/12 gates GREEN, `ci_guard` PASSED unchanged (raw urlopen 108, swallow 469, dup 3). Live state:
**not deployed**.

---

## 19 December 2026 — 3.5.606

Base: 3.5.605 (`893d821`). Main 19:50: a feed timestamp is never an event date.

605 printed «19 ديسمبر» on the Al-Ayat collision, because Google News stamps the 8 November story
with today's timestamp. The rule was satisfied and the reader was misled more precisely than before.
The decision: read the publisher, then say nothing about the date.

- **`_article_date`** reads `article:published_time`, `datePublished`, `itemprop=datePublished` or
  `<time datetime>` from the article page, and falls back to the day in the URL path. It never
  returns the feed's timestamp, and an unreadable page returns nothing rather than a guess.
  The markup is captured inside `_page_text`'s existing fetch, so no new raw-urlopen call site was
  added and the ratchet did not move. It deliberately does NOT use `_page_date`, which returns the
  newest date anywhere on a page: today's date in a page's chrome would stamp a six-week-old article
  as today, which is the defect this build removes.
- **`_news_verify_dates`** runs that in `_in_exec`, off the loop, one fetch per URL, a 30-minute
  cache, and a hard cap of three fetches per answer. Rows past the cap go undated.
- **The publisher's date is the filter for a today question.** An item the publisher dates 8
  November is not an answer to what happened today: it is dropped, not relabelled. A row whose date
  could not be read is dropped too - unverified is not today. If nothing survives, the honest line.
- **An undated row prints undated**, with its outlet named and «التاريخ مش مقروء», rather than
  borrowing a date.
- **`_src_date` asks `pub_date` first**, so the age lead and the sentence can no longer disagree
  about the same row.
- **Hashtag and video rows are dropped** from the news answer (rule 4): «خمسينة اقتصاد … #مصر» was
  being printed as a headline.

Checked against known cases before the gate: the six-week-old row on the today question refuses; the
same row on a general question prints «8 نوفمبر»; a today row prints «19 ديسمبر»; a video row and an
undated row are both dropped.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.605

Base: 3.5.604 (`0972618`). 604 fixed the classifier and the feed answered, and the live gate caught
the next thing in the same minute: every headline was stamped «Sat, 19 De —».

A feed row's `published` can be RFC-822 («Sat, 19 Dec 2026 ...»), and `_news_from_rows` took
`str(published)[:10]`, which is «Sat, 19 De». The date a reader needs was being cut in half - so the
answer named the Al-Ayat collision and carried no usable date, which is the rule Main set at 19:35
failing in a new place. The news builder now runs the same `_feed_date` / `_norm_date` normalisers
the source cards already use, and the sentence reads «19 ديسمبر».

The gate that found it asserts exactly the strengthened rule: an answer naming an event must carry a
date; a refusal passes. It failed three times out of three on 604.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.604

Base: 3.5.603 (`92f734e`). Main 19:35: «do not say today over a stale row» was too weak - it left
an undated six-week-old crash standing, and undated-and-stale is only marginally better than
undated-and-claimed-as-today. The rule is now that an answer naming a specific event carries that
event's date, whatever the question's phrasing.

`_ei_news` did not read «ايه اللي حصل في مصر النهاردة» as news, so the news barrier never fired and
the model wrote prose from a stale row instead of the feed answering with each headline's own date.
The classifier now recognises «ايه اللي حصل/حدث في <place>» - a question about what happened
somewhere is a news question.

Narrow on purpose: the barrier replaces model prose with the feed or the honest line, so it must not
catch a support question. `_SUPPORT_ASK` holds out the caller's own order, account, file, money and
invoice, and the place list is explicit. Five known cases were checked before the gate:
«ايه اللي حصل في مصر النهاردة» news, «إيه اللي حصل في العالم النهارده» news, «ايه اللي حصل في الأوردر
بتاعي» not news, «ازاي اعمل اوردر» not news, «سعر بنزين 92 النهاردة كام» not news.

What this buys: the news builder dates every headline it prints and drops bad cards by construction,
so a phrasing the classifier misses now costs a worse answer rather than a misleading one.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.603

Base: 3.5.602 (`138494e`). 602 shipped with a hole and the live gate caught it on its first run.

The guard read the question from `_turn["msg"]`, and the turn dict is filled late in this request -
the memory save twenty lines below already documents that trap and reads `_body0` for the same
reason. So on a turn where the dict was still empty the guard saw no question, decided the
today-word was not a claim about a row, and let the answer through unchanged: run 2 of the gate
answered «ونشرت وزارة المالية بيانا رسميا اليوم» with no dated card and no rewrite.

The question now comes from `_turn["msg"] or _body0["message"]`. Everything else in 602 stands.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.602

Base: 3.5.601 (`7a4addf`). The news leg stopped refusing and started lying, which is worse.

**What happened.** «ايه اللي حصل في مصر النهاردة» answered three times out of four on 3.5.601 and
what it answered with was the Al-Ayat train collision of 8 November 2026 - six weeks old, with both
publishers' own dates confirming it. The wording claimed the day: «حصل تصادم بين قطارين في العياط
النهارده», «بيانا رسميا اليوم». For five observations the same class had refused, which was honest.
An answer that dates a stale fact as today is the defect the whole day was about, in its worst
shape, because the reader has no way to tell.

**Three rules, applied at the last place an answer is set** (`_news_today_fix`,
`_sources_article_only`), so every path passes them and not only the news builder:

1. **No today-word without a row dated today in Cairo.** If the newest row is older, the date leads
   in the price path's own shape: «آخر خبر معروف من ٨ نوفمبر — ...». If there is no date to stand on,
   the turn refuses with the honest line instead of answering. Same rule as 3.5.592, same wording,
   one place.
2. **A card must resolve to an article.** Both cards on the bad answer were bare domains
   (`https://www.facebook.com`, `https://aawsat.com`): the reply looked sourced and a reader could
   reach neither the article nor its date. A bare domain is now dropped rather than shown.
3. **Never credit an official statement to a Facebook page.** A Facebook host is never a card, and
   an answer that names Facebook while claiming an official statement drops its cards.

Two details that would otherwise misfire: «اليوم السابع» is an outlet name and is held out of the
today match, and an ordinary turn that happens to say «النهارده» without news rows or a news word in
the question is left alone.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.601

Base: 3.5.600 (`832fea9`). The third class: a process replacement with no deploy behind it.

**`mem` and `boot` on `/health`.** At 18:27:52 a 3.5.600 process was replaced with no deploy behind
it - the same version, a fresh `started_at`, a `wall_s` reset - and nothing in our own record said
so; it had to be inferred from a client timeout and an age reset from outside. Two readings make it
visible from inside:

- `mem`: resident size and peak from `/proc/self/status`. The free instance has half a gigabyte and
  the app holds large page payloads and forty-eight executor threads, so an out-of-memory kill looks
  exactly like a silent replacement - no deploy, no ring entry, no log line, because the process
  never got to write one. A resident size climbing toward the ceiling during a burst answers it.
- `boot`: a boot counter, when the previous process started, and how many seconds ago it died,
  written to the store (`boot:last`) so it survives the process it describes.

A restart is not a stall and must not be pooled with the ten-second family: a blocked loop keeps its
age, only a replacement resets it. That distinction is now in the diagnosis document with the other
two classes.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.600

Base: 3.5.599 (`cf891e6`). One measurement that separates two opposite explanations.

**`thread_gap_ms`: how late a 1ms daemon sleep actually ran.** Low CPU under load fits two stories -
the host is not scheduling the process, or the process is blocked on something that waits without
computing. A background thread that sleeps 1ms in a loop settles it: if the host is starving us, its
own sleeps balloon, because nothing in the process is running; if only the event loop is blocked, the
sleeper stays near 1ms while the loop records seconds. `/health` carries `thread_gap_ms` (worst
since boot) and `thread_gap_n`.

The two readings that motivated it: 1.51s of CPU across 39.6s of wall during a ten-turn burst (0.038
cores) against 0.081 at rest, and the watcher's 5.3s across 247.5s of mostly idle process time.
Neither settles the cause, and the two possible fixes are opposite.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.599

Base: 3.5.598 (`99d2fe4`). Instruments keep the worst case, not the latest.

**The ring keeps the eight largest blocks, and `blocked_requests` keeps the sixteen largest.** A
10.038-second block at 17:56:45 was pushed out of `last8` by a burst of smaller ones within five
seconds, so the only surviving trace was `worst 10.045` - which carries no route, no task and no
in-app time. Evicting by recency threw away exactly the evidence the ring was built to keep. Each
entry now carries `at` as well, so a reader can see how old the worst block is.

**The ratio that closed the investigation, measured on 3.5.598:** ten concurrent chat turns, wall
39.6s, CPU consumed 1.51s (user 1.19 + sys 0.32), so **0.038 cores during the burst against 0.081 at
rest**. Lower under load than at rest is a throttled process, not a slow path. Five hypotheses died
before this one - DNS, the store lock, a task timer, synchronous HTTP, and the GIL (a real 240KB news
page parses in 6ms with a 17ms worst loop gap on the loop or in a thread). The free instance has
roughly a tenth of a core, and at that size the product serves single-digit concurrent conversations.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.598

Base: 3.5.597 (`3a25026`). Measurement only, plus 597's field removal.

**CPU seconds against wall seconds, on `/health`.** Four hypotheses about the loop stalls are dead -
DNS, the store lock, a task timer, and synchronous HTTP plus the GIL - and the experiment that killed
the last one is recorded here because it was cheap and decisive: a real 240,181-byte Google News RSS
response parsed with the search leg's own regex pipeline costs 6ms of Python and produces a worst loop
gap of 17ms whether it runs on the loop or in a thread.

What is left is that the loop is not blocked, it is not being scheduled: a free instance gets a
fraction of a core, and under concurrent chat the process competes with itself for CPU the platform
will not give it. `cpu` on `/health` now carries `user_s`, `sys_s`, `wall_s` since the process
started and `cores` - the ratio between them. Under load, a ratio far below 1.0 is starvation; a
ratio near 1.0 with multi-second loop gaps would mean something else entirely.

This is a measurement, not a fix. If it confirms, the consequence is commercial rather than
technical: a free instance that starves under ten concurrent chats is a hard ceiling on simultaneous
customers, and that is a decision for the owner, not a code change.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed**.

---

## 19 December 2026 — 3.5.597

Base: 3.5.596 (`4d600c7`). One field removed.

**`in_app_ms` is gone from the loop_lag ring.** It was added in 3.592 as the same number as
`age_ms` under a name that claimed to be a different measurement, and on the live build all eight
entries read exactly equal (1196=1196, 1896=1896, 394=394). A field that reads like a measurement and
is not one is the worst kind of instrument defect, because the next person trusts it. A block is
recorded while the request is still running, so at that instant there is no completed duration to
report; the real one exists only when the request finishes, and `blocked_requests` carries it there.

12/12 gates GREEN, `ci_guard` PASSED unchanged. Live state: **not deployed** - it ships after the
evening's measurement windows so it does not restart the process under a measurement.

---

## 19 December 2026 — 3.5.596

Base: 3.5.595 (`c18cf0e`). **The chat path stops holding the loop, and a block names the request
that was actually in flight.** Biggest change of the day; one commit, revert-first.

**Six to nine synchronous store statements per chat turn ran on the event loop.** Traced through the
module rather than guessed: `_turn_save_finally` -> `_mem_turn_store` -> `_kv_set`; `_sd_begin_turn`
-> `get` -> `_neon_sql` at depth 2; `_mem_ident` -> `get` -> `_neon_sql`; `_mem_save` -> `_neon_sql`;
`_hist_load` -> `_kv_get`; `_mem_remember_answer` and `_name_question_answer` behind them. Against a
cross-region Neon endpoint at the 0.5-0.9s per statement we have measured, one turn held the loop for
two to seven seconds - which is what a 10-concurrent-turn run reproduced: blocked60 15.916s, twelve
blocks, worst 10.034, per-turn latency 10.7 to 33.0s.

`_NEON_CYCLE` and `_NEON_LOCK` are `threading.Lock`, so a worker thread is safe, and `_in_exec`
already carries a copy of the context per call. Moved onto it: the turn write in the handler's
`finally`, `_sd_begin_turn`, `_mem_ident`, both `_hist_load` calls, and `_mem_save`. The
`request.scope` writes stay on the loop after the await returns. The duplicate pair - identity was
resolved in `_webchat_route_inner` and again in `_webchat_impl_inner` - now runs once, with the inner
handler reading what the outer one wrote.

**A block is attributed to the requests that were in flight, not to one global marker.** The `route`
field was last-writer-wins, so under concurrency every block carried whichever request touched the
marker most recently - the same defect as the sticky task marker in another field. The watchdog now
reads an in-flight registry: one path means that request, more than one is recorded as
`concurrent(n)` with up to three paths listed, and none means the block was not inside a request.

Measured before this build (591, ten concurrent turns, two refused 429 by the per-address limit so
eight effective): blocked60 15.916, worst 10.034, twelve blocks. The same run after deploy is the
number this has to beat, and the gate is the worst loop gap, not wall time.

12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108, swallowed 469, dup 3).
Live state: **not deployed**; it ships after 3.5.592 and 3.5.595.

---

## 19 December 2026 — 3.5.595

Base: 3.5.592 (`33d134d`). **The warm gate, and nothing else** (Main 17:09).

**`/ready` answers 503 for the first ten seconds of a process.** The twenty-minute passive window
settled the shape of the freeze: blocked60 reached 25.4 seconds inside the first two minutes, two
real chat turns were delayed 2.6 and 3.5 seconds in that window, and from three minutes to ten and
a half there were zero blocks in every sample. `/ready` answered "ready" throughout, so every
monitor we run fired real requests into a process that could not serve them and added to the
starvation it was measuring.

Ten seconds is arithmetic rather than taste. The repository carries no `render.yaml` and no
`healthCheckPath` anywhere, so the platform's check is a TCP probe by default - but a dashboard-set
path cannot be read from here. Render removes an instance from routing after 15 seconds of
consecutive failures and restarts it after 60. A ten-second window cannot reach either threshold,
so this cannot cause a restart loop even if `/ready` is the configured health path.

12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108, swallowed 469, dup 3).
Live state: **not deployed**; it ships as the build after 3.5.592, alone.

---

## 19 December 2026 — 3.5.592

Base: the live 3.5.591 bytes (`b2397ac`). Instruments and one answer rule. **Held on the branch
until the deploy hold ends** (Main 16:55: no deploy for thirty minutes so one process lives long
enough to answer whether the block rate depends on uptime).

**Every ring entry carries the app's own time, and a blocked request records its own duration.**
`in_app_ms` on a ring entry is how long the live request had been inside the app when the block was
recorded - a client that saw 7.7s on /ready and an entry reading 40 waited on something in front of
the app. And when a request finishes after containing a block, `blocked_requests` on `/health`
records that request's route, its in-app duration and the lag. Two blocks landed on `/api/webchat`
on 591, so real turns are being delayed; the watcher cannot catch those live without adding traffic
to the window it is measuring, and this answers "app or proxy" after the fact with no extra load.

**A price older than thirty days is not today's price.** 591 answered «سعر كنبة 3 مقعد كام؟» with
2000 جنيه from a row dated 2026-06-10 - the date was in parentheses, which is honest and useless,
because a customer reads the figure as today's. A stale row now leads with its age:
«آخر سعر معروف، مش سعر النهاردة (2026-06-10): قائمة أسعار الكنبة السرير في مصر.. تبدأ من 2000 جنيه
(المصدر: الوطن، 2026-06-10)». A row inside thirty days is unchanged, so the fuel answer still reads
«... تصل إلى 1060 جنيهًا (المصدر: مبت، 2026-12-19)».

Verified locally on the real functions: stale sofa answered with its age, fresh fuel unchanged, the
Mars chair still refused. 12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108,
swallowed 469, dup 3). Live state: **not deployed - held on purpose**.

---

## 19 December 2026 — 3.5.591

Base: the live 3.5.590 bytes (`3e32e96`). Instruments and wording only; no route changes.

**`/ready` says `warming: true` for the first 25 seconds.** Every dated multi-second block of the
investigation landed early in a process's life (7.699s at 5.5 minutes, two more at 54-55 seconds,
blocked60 19.13s on a one-minute-old process) while `/ready` answered "ready" throughout, so every
monitor we run fired real requests into a process that could not serve them and added to the
starvation it was measuring. The field is on the 200 body on purpose: the repository carries no
`healthCheckPath`, so the platform's check is a TCP probe by default, but nobody has read the
service's dashboard value and a 503 there could turn a slow first minute into a restart loop. The
503 variant waits for that one value.

**The price answer cites an outlet and stops repeating itself.** The citation printed the headline
as the source, so a customer read the same sentence twice and a headline where an outlet belongs:
«قائمة أسعار الكنبة السرير في مصر.. تبدأ من 2000 جنيه — قائمة أسعار الكنبة السرير في مصر.. (المصدر:
قائمة أسعار ... - الوطن، 2026-06-10)». Now the outlet is the tail of the headline and the headline is
printed once: «قائمة أسعار الكنبة السرير في مصر.. تبدأ من 2000 جنيه (المصدر: الوطن، 2026-06-10)».
The dedupe keeps whichever half carries the number, because the number is the answer.

Verified: 12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108, swallowed 469,
dup 3). Live state: **branch pushed, not deployed at the time of writing** - the build and the live
gate on both sentences are the next run's first step.

---

## 19 December 2026 — 3.5.590

Base: the live 3.5.589 bytes (`99a8ef4`).

**589 answered a question about a chair on Mars with the price of a train seat.** Live, minutes
after 589: «سعر كرسي المريخ كام؟» returned «الكرسي الأبيض بـ700 جنيه» from an article about premium
train seats. The head-noun rule was too loose - كرسي matched and the figure was framed - and a
plausible wrong number is worse than the refusal it replaced.

A qualifier is now waived only when the row is a price list *about the thing*: the head noun has to
follow a list word in the title itself («قائمة أسعار الكنبة», «أسعار البنزين»), not merely appear
somewhere in the text. The same test, run against every case that created a rule:

- «سعر كنبة 3 مقعد كام؟» -> the sofa price list, 2000 جنيه, answered.
- «سعر بنزين 92 النهاردة كام؟» -> 1060 جنيه, answered.
- «سعر كرسي المريخ كام؟» -> refused (was answered wrongly on 589).
- «سعر الذهب النهاردة» against a movement headline -> refused.
- «سعر ايفون كام» against a dollar rumour -> refused.
- «سعر كنبة 3 مقعد كام؟» against a car-with-ten-seats row -> refused.

`_price_row_verdict` takes the row's title as its own argument instead of reaching for a row
variable it never had - the NameError that made the first cut of this fix refuse the sofa again, and
a reminder that the handler around a verdict turns a bug into a verdict.

Verified: 12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108, swallowed 469,
dup 3). Live state: **not deployed at the time of writing**.

**Held, not shipped: `/ready` reporting "warming" for the first 25 seconds.** Main asked for it on
the startup-block hypothesis. A 503 during warm-up can fail the platform's own health check, and
the health-check path of the Render service cannot be read from outside, so shipping it blind could
turn a slow first minute into a deploy that never passes. It needs the health-check path confirmed
first, and then it is a small change.

---

## 19 December 2026 — 3.5.589

Base: the live 3.5.588 bytes (`960c2ea`).

**The price class answers now, and the row was never missing.** 588 proved the source half on the
live route - `goods` and `fuel` both landed one priced row from google-news in under half a second -
while the customer still got the same 72-character refusal. Reproduced locally against the real
functions in two seconds: `_live_rows_answer` rejected the row as `relevance`, and then
`_price_from_pages` rejected it as `news_wrapper`. So the question was never "is there a source".

Four gates sat in series, and each one demanded the row restate the whole question:

- `_need_hits` demanded two matching tokens from a question that has one («سعر بنزين 92 النهاردة
  كام؟» - بنزين is the only token, 92 is a digit), so no row could ever pass.
- The relevance test called «قائمة أسعار الكنبة السرير في مصر.. تبدأ من 2000 جنيه» unrelated to
  «سعر كنبة 3 مقعد كام؟» because it names the sofa and not the seat count.
- `_price_row_verdict` then required every distinctive token *and* every digit in the question to
  appear in the row, which a category price list cannot do.
- The movement-frame test read «تكلفة تفويل 40 لترًا تصل إلى 1060 جنيه» as a change story, because
  the words before the number were not one of the frames it knew.

What changed: a requirement cannot exceed the evidence available to meet it (`need = min(2,
tokens)`); a price row is evidence when it carries the question's head noun and a pound figure; a
qualifier is optional only when the row is a price list that states a price; and a figure a row
introduces as a cost is a stated price. The protections that stopped a wrong row being read as a
price are untouched, and each was tested against the case that created it: a dollar rumour for
«سعر ايفون كام» stays `row_foreign_price`, the gold movement story stays `row_movement_frame`, the
Saudi pharmacy and the car-with-ten-seats rows stay `relevance`. Measured locally on the real
functions: كنبة → 2000 جنيه, بنزين → 1060 جنيه, both with the article's own date.

**`/ready` says how long the app itself spent (`ms_in_app`).** The first dated multi-second block of
the investigation was 7.699s on `/ready`, with no task named and no store busy, ending 5.5 minutes
into the process. A client that sees 7.7s and reads `ms_in_app` 40 waited on something in front of
the app; one that reads 7700 was blocked in our code. One field, no new route.

**A price leg cannot spend the turn in the browser door.** One google-news read spent 50.6 seconds
in `_browser_read` during a local run. The news query now asks with a 5.0s timeout and no second
door; a price leg that cannot answer in five seconds is a dead leg, not a stalled turn.

Verified: 12/12 gates GREEN, `ci_guard` PASSED unchanged (31 files, urlopen 108, swallowed 469,
dup 3). Live state: **not deployed at the time of writing**; the deploy and the live gate on both
customer sentences are reported to Main with the numbers they returned.

---

## 19 December 2026 — 3.5.588

Base: the live 3.5.587 bytes (`1d5595e`).

**A price question now has a source that can answer it in Arabic.** Measured on 587 with the new
`/diag/sources` ring: «سعر كنبة 3 مقعد كام؟» classified `mobile`, phones7 was asked for
`/eg/prices/3-price-in-egypt/` - the slug regex keeps only `[a-z0-9]`, so an Arabic sentence reduces
to its digits - and the site answered 404. The fallback was Bing RSS, which returned ten IMDb pages
for «سعر بنزين 92 النهاردة كام؟»; the token filter correctly dropped all ten, and that zero was read
as "no answer exists". Three defects stacked so that fixing one changed nothing.

- `classify()` no longer maps every «سعر» to the phone entry: household goods and electronics
  (كنبة، تلفزيون، ثلاجة، تكييف، أثاث …) classify as `goods`, phone brands as `mobile`, and the
  generic price rule lands on `goods`. Goods are named before the brands because «تلفزيون سامسونج»
  carries a phone brand and is not a phone.
- `_mobile` refuses to build a phones7 URL from a slug with no Latin word in it, instead of paying
  212ms for a 404.
- `_news_price` is the first leg for `goods`, `fuel` and `car`: Google News Arabic, queried with the
  question's own head noun («أسعار كنبة»), keeping only rows that mention that noun (alef/hamza
  folded, so «ايفون» matches «آيفون»), with a row that states a price first. Measured locally:
  كنبة → «قائمة أسعار الكنبة السرير في مصر.. تبدأ من 2000 جنيه»; بنزين → «تكلفة تفويل 40 لترًا تصل
  إلى 1060»; كورولا → three priced Toyota rows; ايفون → three rows, phones7 skipped.
- `_text()` unescapes before stripping tags, so a Google News CDATA description no longer reaches
  the answer as a literal `<a href=...>`.

**`loop_lag.blocked60` - the sum of blocked seconds in the last minute.** `count` saturates: the
watchdog awaits once and records once, so a one-second hold is one record of 1.0s, not ten. Under
load blocks merge and the count stops rising while the process is more blocked - which is what made
a fixed-rate timer look like the only explanation for a flat 20-26/min. A sum does not merge.

**The task mark is evidence only while it is fresh.** 587 made the loops mark each pass, which is
true and useless when a pass lasts six hours: `legs_probe` marked, slept `6*3600`, and labelled every
block in between. `_task_name_now()` publishes the name only while the mark is under five seconds
old, and `_task_wrap` clears it in a `finally` so a loop that returns leaves nothing behind.

**`store_wait` - the queue, not only its failure.** `store_busy_who` records only a waiter that
times out at `_NEON_LOCK_WAIT = 2.0`; a thread that waits 1.9s and then gets the lock wrote nothing,
so a busy store read as an idle one (1847 requests at eight threads reproduced the tail and never
filled the ring). Every acquire over 250ms is now counted, with the worst and the caller names.

Verified: 12/12 gates GREEN on a tree copy (`run_gates.sh`, gate-set GREEN); `ci_guard` PASSED (31
files, urlopen 108, swallowed 469, dup 3 - unchanged, one `except Exception: pass` in `_task_wrap`
was removed rather than baselined). Live state: **not deployed at the time of writing** - the entry
lands with the commit, and the deploy and the live gate on the customer's sentence are recorded in
the next entry or in the deploy note.

---

## 19 December 2026 — 3.5.587

Base: the live 3.5.586 bytes (`f81510a`).

**A block of exactly 2.000s is `_NEON_LOCK_WAIT = 2.0`, and this build names who waited it out.**
When the store's single kept-alive connection is not free, `_NEON_CYCLE.acquire(timeout=2.0)` waits
the full timeout and then raises `_StoreBusy`. A lag that lands on exactly two seconds and stops is
that wait, not a computation. Every raise now records the caller's function name in a small ring,
exposed on `/health` as `store_busy_who`, so the next burst says which function waits - and whether
it is on the event loop, which is the difference between a slow request and a frozen process.

**The task marker belongs to the iteration now, not to the thread.** It was set once when a
background thread started, so `last_task` named whichever loop started last and never changed:
`legs_probe` appeared on every observation while `last_route` walked through five different routes.
An instrument that answers with confidence while measuring nothing - it briefly sent the hunt at the
wrong loop. `legs_probe`, `self_ping`, `monitor_loop` and `reminder_deliver` mark each pass.

**`/diag/sources`: the last twenty source-map decisions, where a person can read them.** Each entry
carries a hash prefix of the question rather than its text, the classified kind, every source queried
with its row count, the verdict and the milliseconds. The 575 record wrote to stdout, which nobody
outside the container can read - which is why the price refusal and the news alternation have been
blocked on visibility rather than on anything difficult. The rule this establishes, three for three
today (`process_id`, `loop_lag`, and this): **if a decision matters, expose its last few outcomes
where a person can read them.** Not a dashboard, not a log aggregator - one route returning the last
N decisions.

---

## 19 December 2026 — 3.5.586

Base: the live 3.5.585 bytes (`5287ac2`). Instrument only.

**`loop_lag` keeps the last eight blocks**, each with the lag, the marker and the age of the route
that was running. The age is what separates "a request was in flight" from "no request at all",
which a single `last_task` could not do - and the marker itself turned out to be per-thread rather
than per-iteration, which 3.5.587 corrects.

---

## 19 December 2026 — 3.5.585

Base: the live 3.5.584 bytes (`5e88889`).

**A DNS test, because the ten-second stalls look like a resolution timeout paid twice.** A fixed
host, three numbers, no input from the caller: `GET /diag/latency` times a name lookup, a TCP connect
and one HTTPS request to `api.brevo.com`, and returns the milliseconds. If resolution is about five
seconds, the five-second store wait is one lookup and the ten-second stall is two - and every fix
inside `_neon_sql` was always going to be insufficient.

**And the measurement that reframes the day:** `loop_lag` on this build never exceeded 0.7s, so a
10-second `/secret` stall was **not** a blocked event loop - it was a request waiting on I/O. The
all-routes freeze (loop blocks, measured) and the single-route stall (I/O wait, measured) are two
different faults, and today's ten-second figures are a floor set by whatever cuts the request at ten,
not a measurement of the true duration.

**Also recorded:** steady idle produces no loop blocks at all - `recent60` went 15, 5, 0 within three
minutes of boot on 3.5.584. The twelve blocks seen in the first two minutes of a process are the
startup threads, not a property of an idle service.

---

## 19 December 2026 — 3.5.584

Base: the live 3.5.583 bytes (`8cd44e0`).

**Background loops say their name, so an idle-process block can be attributed.** On 3.5.583 the
watchdog counted twelve blocks over 50ms in about two minutes with no client traffic at all - the
worst 404ms - which means the loop is held by periodic work inside the process, not by a request
handler under load. Every background loop now marks itself (`self_ping`, `monitor_loop`,
`jobs_start`, `legs_probe`, `reminder_deliver`, `store_warm`, `eval_reap`, `maint_boot`) and the lag
line carries `task=`, so a block with no route names its suspect instead of saying "none".

**Measured on 3.5.583 during a 90-second ten-client burst:** 3,270 samples, eight over one second
(`/privacy` only), p50 0.297 / 0.215 / 0.202 for `/privacy` `/health` `/ready`, and `loop_lag` moved
from `worst 0.404, count 12` to `worst 0.695, count 91` - 79 blocks during the burst against 12 in
the two idle minutes before it. So the load does cause blocks; it is not only periodic work.

**Not claimed:** nothing fixed. Two hypotheses have already failed their gates and are recorded as
failed; this build is the instrument that can name the third.

---

## 19 December 2026 — 3.5.583

Base: the live 3.5.582 bytes (`2a225f6`).

**A loop-lag watchdog, so the freeze can be named rather than inferred.** An async task sleeps
100ms and records how much longer it actually took; when the lag crosses 50ms it logs the lag, the
last route the middleware saw, and how long ago that route started. `/health`'s owner body carries
`loop_lag` (worst seconds, count).

Why: on 3.5.582, ten clients for twenty-five seconds on `/privacy` gave a client total p50 0.211s
while `x-omega-ms` said **0.096s inside the app** - and the same page alone is 1ms in-app. So roughly
half the wait is outside the app and the other half is the app holding a trivial handler for a tenth
of a second. That is the event loop being blocked, and a watchdog says for how long and, as far as
one field can, while what.

**Not claimed:** nothing is fixed. The two hypotheses before this - the store retry and the
off-loop call sites - were tested and failed their gates, and both are recorded as failed.

---

## 19 December 2026 — 3.5.582

Base: the live 3.5.581 bytes (`1073aa7`).

**The app now says how long it took, on every response.** Two headers: `x-omega-ms` (time inside the
app, from middleware entry to the response being ready) and `x-omega-recv-ms` (when the app received
the request, epoch milliseconds). The point is that the two numbers can disagree. If a client under
ten-way load sees 0.4s while `x-omega-ms` says 5ms, the wait is before the app - gateway, CPU share
or the accept queue - and no change inside a handler will move it. Until now every measurement of the
freeze was end-to-end from outside, which cannot separate the app from everything in front of it.

Two hypotheses are already dead by reading, not by guessing: `_EXEC` is a 48-worker pool, so ten
clients cannot be queued by it; and `/privacy` touches no store, so `_NEON_CYCLE` is not on its path.

**Not claimed:** nothing about the freeze. This build adds the instrument that can locate it, and the
next measurement is the one that counts.

---

## 19 December 2026 — 3.5.581

Base: the live 3.5.580 bytes (`5743522`).

**A named class, not two fixes: state a follow-up request depends on must live in the store or in
the request, never in a module-level dict.** Today it bit twice. This morning `rndr-id` stood in for
an instance id and produced a confident wrong version split; this afternoon `_mem_shown_put()` kept
the order the memory list had just shown in a process-local dict, so «امسح 2» - a follow-up request -
landed on the other instance, found nothing, and answered «قولي «افتكرني إيه؟» الأول» immediately
after showing the list. Both were invisible from outside and both produced a confident wrong answer.
The memory order is written to the store as well now (`memshown:<cid>`, same 30-minute TTL) and read
back when this process has nothing.

**The list numbers every row it prints.** `_mem_report_numbered()` only numbered lines beginning
`- `, so a fragment line stayed bare next to a numbered one - and a delete keyed on a number is only
as reliable as the numbering.

**«امسح المحادثة» says what it did and what it did not.** The reply is now: «المحادثة اتمسحت. اللي
فاكراه عنك لسه موجود — عشان يمسحه اكتب: امسح اللي فاكراه عني». Memory is a separate store with a
separate command, and the old reply said only the first sentence; a person told their chat was
deleted reasonably believed their saved facts went with it.

**Not claimed:** the numbered delete is fixed at the code level and has not been exercised on the
live page - the gate is the same five-step retest on a fresh account (save, list, delete by number,
re-list, clear chat and confirm memory survives with the new wording), and it is the next thing run.

---

## 19 December 2026 — 3.5.580

Base: the live 3.5.579 bytes (`146de83`).

**The store is woken at boot, not by a visitor.** On 3.5.579 a fresh process was cheap at 18
seconds of uptime (`/ready` 0.105s) and then stalled **10.035s** at 35 seconds, which is two waits
of about 5.02 - the `_neon_sql` retry paying the same cold wake twice. The candidate that fits every
number is Neon's free compute scaling to zero: the first real statement after a process starts is
what wakes it, the wake exceeds the per-attempt ceiling, fails, and the retry pays again. One
`SELECT 1` now runs at startup in its own thread, so the wake is paid where nobody is waiting and
`/ready` stops claiming readiness over a cold database.

**What 3.5.579 did not do, stated plainly:** the concurrency gate did not improve. Ten clients for
forty seconds on 3.5.579 gave `/privacy` p50 0.302 / p95 0.897 / max 1.098, against 0.294 / 0.800 /
0.903 on 3.5.578 - no better. Moving the 21 async call sites off the loop was necessary and was not
sufficient, which means the stall that holds the static route is elsewhere: the request path shared
by every route, not the handlers. That is the next measurement, and this entry does not claim a fix.

---

## 19 December 2026 — 3.5.579

Base: the live 3.5.578 bytes (`b4643de`).

**Twenty-one store calls were still blocking the event loop.** `_in_exec()` exists for exactly
this - it runs a synchronous store call in a worker thread with the turn context copied - and 21
call sites inside async handlers had been missed, including the chat path. Under ten concurrent
clients on 3.5.578 every route slowed four to six times, **and the static route with no database on
its path was the slowest of the three**: `/privacy` p50 0.294 / p95 0.800 / max 0.903, `/health` p50
0.207, `/ready` p50 0.201, against 0.053-0.070 measured sequentially. A page that touches no store
cannot lose a quarter second to one; the loop had stopped. All 21 sites now go through `_in_exec`,
and the same script - ten clients, forty seconds, `/privacy` as the control - is the gate.

**The retry loop that hid itself.** `_neon_sql` retried the store call (`for _attempt in (1, 2)`),
each attempt a full HTTPS round trip - so a stalled store cost twice the per-attempt ceiling, which
is where a ten-second stall came from with no ten-second constant anywhere to explain it. Worse, the
timing was taken once at the end, so a doubled stall was logged as a single slow statement and the
retry was invisible: the symptom was measurable from outside and unexplainable from inside. Now each
attempt is timed and named in the log, a retry that succeeds says so, and the budget belongs to the
call rather than to each attempt - `_NEON_TOTAL_WAIT = 5.0`, with the socket ceiling set to what is
left of it. A caller that has already waited is better served by a fast "unknown" than by another
full wait.

**The alert record is a receipt now.** `_auth_send_mail` already returned the provider's own
`message_id` for Brevo; the guard order never kept it. It is written as `last_alert_message_id` when
a send succeeds, so the next question - did it deliver, to which address, when - has an answer that
is not our own assertion.

**Docs brought current, and kept current from here.** `HANDOFF.md` is the state document and says
so from its first line; `docs/README.md` now points at it, because a session that went looking for a
`PROJECT_STATE.md` concluded there was none. `REQUIREMENTS.md`'s glance section is dated against
3.5.578 with a measurement behind every line. From this build on the docs get a line or two per
build, the way the changelog does.

**Not claimed:** the freeze is measured before, not after. If `/privacy` p95 has not come back near
its sequential band on the next run of the same script, this build did not fix it and the changelog
will say so.

---

## 19 December 2026 — 3.5.578

Base: the live 3.5.577 bytes (`14a7bc3`).

**The deletion click gate, run for the first time on 3.5.577:** a new throwaway account, created at
`/signup`, signed in, `/account/delete`, the password typed, «احذف الحساب نهائياً» pressed. No 401 -
the form fix works, proven by a click. It ended on «الحذف ما كملش»: content was partly removed, one
of the eight purge steps refused, so the account row was kept by design and the account survived two
attempts. That page had never been rendered before.

**The failure is now nameable.** Only the count was logged (`failed=3`); the step labels are logged
now, so the next attempt says which table refused instead of leaving it to guesswork.

**A customer's right to leave no longer depends on our cleanup code.** Keeping the account row until
every content step succeeds is right - never half-delete someone - but if one step is permanently
broken the person can never leave, however many times they try, and nobody at our end is told. After
three recorded attempts the account row is deleted anyway, the customer is told the account is gone
and that a little data is being removed from our side, the remaining steps are queued under
`acctcleanup:<sub>` with their labels and the attempt count, and `account_purge_stuck` is raised as
a guard error plus an error log. Deleting the account is their decision; cleaning our tables is our
problem, and it is not outsourced to their patience.

**Not claimed:** deletion has still not completed cleanly. The gate for this build is the same click,
three times, until the account is gone and `/account` stops loading - and if a step still refuses,
the queue row and the guard error are the record, not a promise.

---

## 19 December 2026 — 3.5.577

Base: the live 3.5.576 bytes (`9be293c`).

**Every HTML form on the site was being read as empty.** `await request.form()` needs
`python-multipart`, which this image does not carry, and without it the call returns an EMPTY form
rather than raising - so every handler that used it behaved as if the visitor had typed nothing.
Measured live on 3.5.575: a signed-in email+password account typed its correct password on
`/account/delete`, clicked «احذف الحساب نهائياً», and got 401 «التأكيد مش مظبوط», while the same
password authenticated at `/api/auth/login` in the same minute. The same defect had already killed
the studio's approve button (3.5.576).

Four handlers called it: `/account/delete`, `/studio/decide`, `/owner/support`, `/owner/sub`. All
four now use one shared `_form_body()`: raw body first, urlencoded parsed by hand, the framework's
parser only if a multipart parser is actually installed. **No dependency added** - every form on
this site is ours and every one is urlencoded, and the only `multipart/form-data` strings in the
code are requests we send outward. Gated on four shapes: a password form, a decide form, an empty
body, and percent-encoded values, each field arriving exactly as sent.

**Not claimed:** account deletion has never completed end to end, so the success page and the
partial-failure page remain unverified. A live click gate - create a throwaway account, delete it
from the page, read the confirmation, then check from outside that the data is gone - is the next
step, and until it passes this build says the form works, not that a customer can leave.

---

## 19 December 2026 — 3.5.576

Base: the live 3.5.575 bytes (`3119e65`).

**The approve button did nothing, silently.** `/studio/decide` parsed its form with
`await request.form()`, which needs `python-multipart` - not in this image. The form arrived empty,
the step index failed to parse, and every real click on «وافق» bounced back to `/studio` with the
run still `waiting_approval`: no error, reproduced twice. The page's only human control was dead
while the JSON route answered 200, so the API was the only way through. The body is parsed here the
way the secret-link route already parses it - urlencoded, no dependency added to the image.

**A repeat lost its reason.** After `step.ran`, a second post returned `already_ran`, the log gained
`step.repeated`, and the branch returned without saving - so on reload the step read "done" with
nothing under it and only the log line survived. A human was told a repeat happened and never why.
The run is saved before returning; the reason now survives the page.

**A step's status was its shape, not its outcome.** The view dropped the runner's answer, so a
publish that answered `no_page` read "done". Two things are shown now, never blended: a fixed Arabic
label for the runner's enum, written once and reviewable as customer-facing copy, and under it the
runner's own field verbatim, headed as its own answer - so a reader can tell our label from the
machine's words. Labels: `ok` «تم», `no_page` «الصفحة مش موجودة», `model_returned_no_page`
«الموديل رجّع صفحة فاضية», `refused` «مترفض», `not_found` «مش موجود», `missing_input` «ناقص بيانات».
A value with no label prints «نتيجة مش معروفة من المشغّل (القيمة)» - an unlabelled value must never
read like a success.

**Bidi on a page whose purpose is being read.** On the RTL page «19 Dec 11:18 · run.started ·
2eef95255641» pushed the 19 to the far end, «خطوة 1 ·» rendered as «· 1 خطوة», and «وبيخلص بعد
23 h 59 m» split 23 from its unit. Every date, hash, step number and countdown is wrapped in
`<bdi>` so each run renders in its own direction and order.

**The page could start nothing.** Creating a run existed only as `POST /api/studio/run`, so the
studio was a viewer. `/studio` now carries a two-step form: an action, its own target fields, and
what will change. Every action carries an Arabic sentence saying what it does («يعدّل محتوى صفحة
موجودة، من غير ما ينشرها», «ينشر الصفحة للناس على اللينك») and every target field an Arabic label -
a dropdown reading `edit_page` beside a field called `path` would have been the JSON textarea with
a nicer box. The form validates each step through the same `_studio_declare` the run path uses, so
it cannot create a plan the API would reject. Approving a step already executed it; that half was a
missing control, not a missing function.

**`/health` was the slowest route on the site.** The handler assembled the whole owner diagnostic -
caps, jobs, module hashes, the session - and then threw it away for a stranger. Measured before:
0.51s median over five samples, against 0.07s for `/ready` and `/privacy`. The public answer is now
built first and alone, and the owner path builds the rest. The `process_id` field was not the cost -
it is a module constant read as-is; the waste was everything assembled around it. Measured after
deploy with the same five samples.

---

## 19 December 2026 — 3.5.575

Base: the live 3.5.574 bytes (`229992f`).

**A job could name an order it did not own, and the product would send that order's alert.**
`POST /api/jobs` read `chat_id` from the request body and passed it straight to
`background_job_create`; the guard notify hook treats any chat id beginning `guard:` as an order id
and mails that order's contact. Measured live on 3.5.574: a free test account created a job with
`chat_id: "guard:<an order id it did not own>"` and the alert path accepted it - our text, our
sender, our domain, to a paying customer's address, about a page he never bought a watch on, and
the reply it invites comes to us. The route now refuses a reserved chat id (`chat_id_not_allowed`).
The guard's own jobs are created by the admin-key route and do not pass through here, so nothing
legitimate needed the prefix. Gated: the reserved id refused, the same id with case and spaces
refused, `web` and `guard-orders` still allowed.

**Every price question was a phone question.** `classify()` sent any message containing
`سعر / بكام / أسعار` to `mobile`, the phone-and-device entry, whatever the price was for - a car
model or a litre of petrol looked up on a phone-price site. Measured on 3.5.574, four kinds of
price question refused with the same sentence, and the car and fuel ones refused in 3.6s and 2.8s:
too fast to be a search that failed. `car` and `fuel` are now named before the generic price rule,
each with its own entry in the map.

**What this build does not claim.** Whether a car or fuel question now returns a priced row is
measured after deploy with a probe we did not write, and the result is reported with its numbers -
it is not asserted here. The source each new kind has is the RSS fallback: the car listing sites
tested answered 403 (hatla2ee, motory, carswitch), Bing's RSS endpoint answered 200 with an empty
feed, and Google News rows are redirect wrappers returning 14 characters, so an article body cannot
be read through them. Until a source returns a figure the honest line stays: **cars and fuel are
routed correctly and still refuse; rent, appliances, furniture, tickets and travel still route to a
phone-price site and refuse.**

**A refusal now says what happened, in the log.** When a route is walked and returns nothing, one
line names the kind, the sources tried, the milliseconds and the question. Before this, a routing
miss and an empty result produced the same customer sentence and the same silence.

---

## 19 December 2026 — 3.5.574

Base: the live 3.5.573 bytes (`967dbf2`).

**`/health` now says which process answered.** A random id made at boot (`process_id`, e.g.
`p_fe9a630d`), from the RNG alone - not the host, not the account, not the environment. It is
public on purpose: two live processes can be counted from outside, a rollout overlap can be told
from steady state, and a draining instance serving the old version becomes visible instead of
being inferred from a routing header. The routing header is not an instance id - eighteen
`/health` reads in ninety seconds returned eighteen distinct `rndr-id` values, which is why this
field exists.

**K-023 status, unchanged by this build: built and gated, never delivered.** The alert record now
distinguishes delivered, logged, disabled and rejected (3.5.573), but no alert has yet reached a
real address. Until one does, every claim that a shop owner was told his page changed is false,
and this line is the honest one to read. It changes the day a real send is seen, with the
provider's own response behind it.

---

## 19 December 2026 — 3.5.573

Base: the live 3.5.572 bytes (`7a671a6`). One defect, found by asking the right question about the
record.

**The alert record reported success for a message that was never sent.** `_auth_send_mail` returns
`{"ok": True, "provider": "log"}` when no real sender is configured — it wrote the message to our own
log. `_guard_notify` recorded `email:ok` for that, so the order said the customer had been told when
nobody had. Same shape as a green build carrying the wrong version: a record reporting an outcome
that did not happen.

Now four states, measured:

| what happened | `last_alert_via` | `last_alert_ok` |
|---|---|---|
| a real sender delivered it (brevo/smtp/mailjet) | `email:ok` | true |
| the log provider only wrote it to our log | `email:log` | false |
| mail is switched off | `email:mail_disabled` | false |
| the provider refused (e.g. capped) | `email:mail_capped` | false |
| a phone number, no approved template | `no_address` | false |

Also recorded: `/health` deliberately answers a stranger with five fields — status, service, version
and the two style fields — so `started_at` is not visible publicly. That is a privacy rule, not a
defect, and it means a public reader cannot tell two instances apart by that field; `/ready` carries
`started_at` because 572 added it for attribution, which is a deliberate inconsistency to revisit if
the owner decides the start time is his alone.

Verified locally: the four send outcomes above, each driven through `_guard_notify` with a stubbed
sender, plus builder's funnel probe PASS and `run_gates.sh` GREEN.

---

## 19 December 2026 — 3.5.572

Base: the live 3.5.571 bytes (`0bc70ea`). K-023: the guard alert reaches the customer, and `/ready`
names its process.

**K-023, closed for email addresses.** The watch ran on the owner's account and every alert stopped
there, so a paying customer heard nothing unless someone relayed it. The jobs module already takes a
notify hook — `notify(client_id, chat_id, text)` — and the confirm route already names the chat
`guard:<order id>`, so `_guard_notify` finds the order, and with it the address the customer gave,
from the hook itself.

The alert is written for a shop owner who does not know what a 500 is. It says three things and only
three: **what changed** («صفحة نور كافيه اتغيرت» + the page + the time of the last check), **what he
can do** («افتح اللينك وشوف التغيير. لو إنت اللي عدّلت الصفحة، مفيش حاجة تعملها»), and **what it
cost** («الفحص ده جاي ضمن الاشتراك الشهري. مفيش أي مبلغ زيادة عليه»). No status codes, no log words.

**What it does not do, said plainly.** A phone number and no approved WhatsApp template is not an
alert: the order records `last_alert_via: no_address` and the owner hears the same text, so nobody
is told a message went out when it did not. Delivery is the app's existing mail sender
(`_auth_send_mail`), so it is switched by `OMEGA_MAIL_ENABLED` and a provider, like every other
message the service sends.

**`/health` and `/ready` share one source, and this version makes a divergence attributable.** Both
read the same `VERSION` constant, so they cannot disagree by construction; the 12:26 reading
(`/health` 3.5.568, `/ready` 3.5.569) was two instances during a Render rollout, not two sources.
`/ready` now carries `started_at` too, so two answers with two `started_at` values are two
processes — and one process cannot report two versions.

Verified locally, one run: an email order gets the alert (message sent, all three parts present, no
status code, the page named, `last_alert_via` recorded); a phone-only order sends nothing and records
`no_address`; a chat-created watch is untouched; the hook is wired at jobs start; `/ready` carries
`started_at`. Builder's funnel probe **67 checks PASS**, brief-merge probe **27 checks PASS**,
`ci_guard` PASSED at 469, `run_gates.sh` GREEN.

**The alert has not been fired by a real watch on production** — that needs a real page to change
under a real order. The gate drives the hook with a real order record and a stubbed sender.

---

## 19 December 2026 — 3.5.571

Base: the live 3.5.570 bytes (`7a72149`). The job link answers the browser that asked.

**The defect.** A client asks in the chat, gets a job link, and that link answers `not_found` in the
same browser. The chat build path recorded `own = "anon:<visitor id>"` **unconditionally**
(`api.py:24005`), even for a signed-in client, while the job reader resolves the session's account
first (`_codelab_job`). The two paths disagreed about who the owner was, so the owner could not read
his own job. Measured: an anonymous request with its cookie jar read its job (`own`
`anon:QR3m9iHlG0GvxTabLv89G7wy`, 200); the signed-in browser that built `32d8b6924c99c904` got
`{"error":"not_found"}`.

**The fix, in two halves, and neither loosens the check.**
1. The chat path records the session's account when there is one and falls back to the visitor id.
2. The reader accepts two candidate identities — the session account and the signed visitor id — and
   a job is readable when its owner matches either. That also opens jobs recorded before this build,
   whose owner is the visitor id of a browser that still holds that cookie. A stranger holds neither
   the session nor the cookie, so nothing becomes readable to anyone else.
`_cl_job_readable` takes a list or a string, so every existing caller keeps working.

**Also:** `README.md`'s three stale figures corrected against the measured tree — 3.5.571, 65,487
lines, 469 swallowed exceptions (it said 3.5.557, 64,135, 471).

Verified locally: `_cl_job_readable` six cases — a session account cannot read an anon job, the same
browser can by its visitor id, a string caller still works, a stranger's visitor id does not, no
identity no read, the owner reads anything — all PASS; the chat path's source carries the session-first
owner. Builder's funnel probe **67 checks PASS**, brief-merge probe **27 checks PASS**,
`gate_569_routing.py` PASS, `ci_guard` PASSED, `run_gates.sh` GREEN.

**The paid publish leg is still proven against a stub, not live**, because no paid account exists on
production and creating one is what we refused. The live confirmation of the brief-merge page is
measured on the live service rather than assumed.

---

## 19 December 2026 — 3.5.570

Base: the live 3.5.569 bytes (`b400493`). Two things: the builder's corrected tree, and the routing
change from 569 carried on top of it.

**Why 570 and not 569.** 569 went out at 12:24:33 with the routing change alone, because the
correction arrived after it had already been merged and deployed. The one-mark guard was not in live
568 and is not in 569 either: live 569's `/p/page-19d554` carries **two** «اتعملت بـ OMEGA AI» lines,
measured. A published tag is not re-pushed, so the correction ships as the next version.

**What this version changes.** `_pub_free_markup` now skips the mark when the page already carries
`id="om-made"`, `class="made"` or any «omega ai» text — and every built page ends with its own
`class="made"` footer link, so a free page gets one quiet line instead of two differently-worded
ones. The routing from 569 is unchanged: a free publish lands on `/p/<slug>`, a paid publish on
GitHub Pages.

**The day's lesson, in one line.** A version was reported live with a fix that was in a different
file than the one deployed. The builder caught it by reading `main`'s raw bytes rather than trusting
`/health` and a report. Reading the deployed file's md5 from the remote — not the version string — is
the standard for every build we call done.

Verified locally:

| gate | result |
|---|---|
| builder's funnel probe (67 checks, 11 groups, through the real routes) | PASS |
| `gate_569_routing.py`: free → `/p/`, no `_gh_publish` call, served bytes carry noindex and the mark, no `seo:pub:`, paid → github.io, second account → 403 | PASS |
| `ci_guard.py app ci_baseline.json` | PASSED |

Live, on 569 before this version, with the defect measured rather than assumed: a free publish
returned `https://omega-ai-z5fx.onrender.com/p/page-19d554`, **200**, `<meta name="robots"
content="noindex">`, the page's own content, **2 marks**, and the repository count under
`mrb282020-dev` stayed at **4** before and after — no repository created by a free publish.

---

## 19 December 2026 — 3.5.569

Base: the live 3.5.568 bytes (`faa5e12`). The routing decision, taken by Main on 12:18.

**A free page no longer publishes into his public GitHub.** `_gh_publish` writes into a public
repository under his account, and until this morning only a paid account could publish there. Now
anyone can, five an hour, so one abusive page from a stranger would put at risk the account the
build, the deploy hook and the image registry all hang off. That is a risk to the deploy path, not a
moderation problem.

- **free tier → `/p/<slug>` on our own origin**, the path that already exists and already carries the
  `connect-src 'none'` CSP from 3.5.551, the `noindex` and the mark. It never calls `_gh_publish`.
- **paid tier → GitHub Pages**, because a paying customer wants an address that is his, and he is the
  one whose content we are vouching for. The local publish stays its fallback.
- The success sentence already followed `indexable:false`, so a free publish stops handing over a
  github.io address it does not own. The rate limit and the sitemap guard are unchanged on both legs:
  a free page is not written to `seo:pub:` and never enters `/sitemap.xml`.

**The drift question, answered rather than assumed.** `/p/<slug>` serves the same stored bytes the
GitHub leg would have pushed: `_pub_free_markup` is applied to `_html` before either leg, and the
local leg then applies `_pub_seo_apply` and rewrites `__OMEGA_CANONICAL__` to the address the page is
actually served from. The gate reads the served page and finds the robots tag, the mark and the
page's own content in it.

Verified locally, `gate_569_routing.py`, one run:

| case | result |
|---|---|
| a free publish lands on `/p/` with `via: own_domain` and `indexable: false` | PASS |
| `_gh_publish` was not called at all for a free publish | PASS |
| `/p/<slug>` serves 200 with the robots `noindex` tag, the OMEGA mark and the page's content | PASS |
| a free page writes no `seo:pub:` entry | PASS |
| a paid publish lands on github.io, `indexable: true`, `_gh_publish` called once | PASS |
| a second account publishing the same page → 403 `not_yours` | PASS |

Also green: the builder's funnel probe (65 checks, including its end-to-end and restart groups),
`gate_566.py`, `gate_567_funnel.py`, `ci_guard`, `run_gates.sh`.

**One thing for whoever reads a publish log:** a GitHub Pages publish returns **404 for roughly the
first 40 seconds** while Pages builds the repository. 3.5.568's live walkthrough saw exactly that
and then a 200 with the full page. A publish inside that window is building, not broken.

**What this did not do.** The paid publish leg is proven against a stub, not live: there is no paid
account on production to drive it with, and creating one to test is the thing we just refused to do.
The free leg is proven live.

---

## 19 December 2026 — 3.5.568

Base: the live 3.5.567 bytes (`03502a0`, md5 `04dc07e1cbe7717fbd85d88064f4b99d`). This is the
builder's funnel cut re-cut against that base, merged with the two things 567 already shipped, plus
one housekeeping route.

**Why this is a merge and not a third build.** 567 and the builder's cut were made in parallel from
the same brief, so both implemented the claim. One survives: the cut's `_cl_visitor_owns` and
`_cl_claim_anon` are kept because the cut also writes the visitor's own page list at build time, so
the check reads a fact the build recorded rather than re-deriving one; `_cl_page_adopt` from 567 is
kept and now also files the page under the account.

**The collision that would have shipped silently.** 567 added `free` to `_PUB_TIERS` to let a free
account publish. The cut used that same tuple as the *indexed* set, so a straight re-cut would have
published free pages indexed and unbadged: the paid tier buying nothing on this path, and a free page
telling search engines to index it. The cut splits them — `_PUB_TIERS` (who may publish) and
`_PUB_INDEXED` (business/pro/owner, whose pages are indexed and carry no badge). A free page is
`noindex` and carries «اتعملت بـ OMEGA AI».

**Why 567's claim refused the browser that built the page.** The page's record named nobody: the chat
door passed `""` as the owner, and 567 did not touch that line. The decision was right and the record
was wrong. The cut passes the visitor id there.

**Also in this version:** the publish bar renders for the browser that built the page (same signed
visitor cookie the claim uses), a signed-out press links to `/login?next=<this page>` instead of
failing, `/my` lists a visitor's own pages so a closed tab is not a lost page, and a free page is not
written to `seo:pub:` so `/sitemap.xml` never lists a page that asks not to be indexed.
`POST /api/guard/cancel` (from 567) stays.

Verified locally:

| gate | result |
|---|---|
| builder's funnel probe, 11 groups, end to end through the real routes | **PASS, 65 checks** |
| `gate_566.py` (the content rule, both directions) | PASS |
| `gate_565_title.py` | PASS (its last case now allows an empty kept item, which is 566's rule) |
| `gate_567_funnel.py` (free tier, claim, adoption, cancel) | PASS |
| `ci_guard.py app ci_baseline.json` | PASSED — 31 files, urlopen 108, swallowed 469, duplicates 3 |
| `run_gates.sh`, 12 gates | GREEN |

**Two limits, measured rather than assumed, and accepted:** an ownerless page with no list entry
stays an unpublished preview (the two evidence pages from this morning are that), and a visitor
cookie reissued between build and publish means that browser cannot publish that page — the
alternative is trusting the record alone, which would let anyone publish anyone's page.

**What this did not do.** The guard alert still reaches the owner rather than the customer (K-023).
`ok_claim` is still word containment for descriptions. The `/services` duplicate `_services_html` is
still there.

---

## 19 December 2026 — 3.5.567

Base: the live 3.5.566 bytes (`a112db3`). The funnel, plus two housekeeping items.

**The decision and its reason.** Build without an account, publish after a free account, sign-in
adopts the page. Publishing was gated on a paid tier (`_PUB_TIERS = business/pro/owner`); he has no
card and his customers have no cards, so a paid gate on publishing means nobody publishes. The
account is what gates it now, and the existing five-an-hour rate is what keeps it from being a free
host. Adoption is possible at all only because a build records its owner as `anon:<visitor id>`: no
session can ever match that string, so the page has to be claimed by the browser that built it.

**The claim and why it is safe.** The visitor id is HMAC-signed with the session secret
(`_anon_sign`/`_anon_verify`) and lives in a cookie, never in a URL. `_cl_page_may_publish` accepts
an `anon:` page only when the request's verified visitor id is exactly the one in the page's record:
a second browser carries a different id and is refused, and a forged signature fails verification
and is refused. On the first successful publish `_cl_page_adopt` re-homes the page to the account,
so the claim path is used once and later publishes are the ordinary ownership check.

**Housekeeping.** `POST /api/guard/cancel` behind `_admin_ok` marks an order cancelled, cancels its
job if it has one, and takes it out of the pending and active lists — an owner list you cannot clean
is a list you stop trusting.

Verified locally, `gate_567_funnel.py`, one run — **566 (control) fails, 567 passes**:

| case | 566 | 567 |
|---|---|---|
| the free tier may publish | FAIL (`business/pro/owner`) | PASS |
| the building browser claims its page | FAIL | PASS |
| a second browser cannot | PASS | PASS |
| a forged visitor id is refused | PASS | PASS |
| no cookie, no claim | PASS | PASS |
| publishing re-homes the page; the account publishes it again without the cookie | — | PASS |
| the existing signed-in path: owner publishes, another account cannot | PASS | PASS |
| guard cancel: 404 without the key, cancelled with it, gone from both lists | — | PASS |

Also green: builder's probe 99 checks, `ci_guard` PASSED, `run_gates.sh` GREEN.

**What 3.5.567 did not do, and what is UNRUN.**

- **The live adoption is UNRUN.** Driving it needs a signed-in free account in the same browser as
  an anonymous build; there is no test account on production and creating one would put a real
  account in his database. The gate drives the decision against a stubbed session and a stubbed
  store, and says so. The first real visitor who builds, signs in and publishes is the live proof.
- **The live guard confirmation is still UNRUN, on purpose.** It would create a real 24h watch on a
  domain that is not ours, which is a worse side effect than the evidence is worth. It stays in
  `gate_566.py` against a stub and will be driven live the first time there is a real customer page.
- A page built before this version has no adoption path unless its record still holds the `anon:`
  owner; pages already re-homed are unaffected.
- Nothing here touches the publish-to-GitHub leg or `/p/<slug>`; both behave as they did.

---

## 19 December 2026 — 3.5.566

Base: the live 3.5.565 bytes (`1c38991`). Two changes, and the first one changes the primitive
rather than moving the same test to a fourth field.

1. **Nothing is deleted for a content reason.** An item is never removed: it keeps its name and its
   price and loses only what in its description is not the client's. A section is never removed: it
   keeps its heading and its items and loses only an ungrounded intro. The description now keeps the
   client's words and drops the model's, instead of emptying the field — emptying it lost
   «بطماطم وخيار وجزر وخس» from a live page because the model had added the word «مشكلة».
2. **The tagline is always `_cl_from_brief`'s own clause; the model's tagline is never used.** A
   live 564 page turned «خدمة سريعة وأسعار مناسبة» into «قهوة سريعة وأسعار مناسبة»: every word
   contained in the brief, the claim rearranged into one the client never made. The tagline is the
   meta description, `og:description`, `twitter:description` and the JSON-LD description.
3. **The guard order is a record that activates.** `POST /api/guard/order` writes a `pending` row
   (https page, contact, no money); `POST /api/guard/confirm` behind `_admin_ok` creates the
   `page_change` job at 24h, records its id and sets `active`; a failed job creation leaves the row
   `pending` with the error on it; `GET /api/guard/orders` lists what is waiting. The page's form
   posts to that route and its success line is «وصلنا طلبك، وهنبدأ المتابعة أول ما نأكد التحويل.»

Verified locally, `gate_566.py`, one run:

| case | 565 (control) | 566 |
|---|---|---|
| brief B: item kept, name, price «40 جنيه», «بطماطم/خيار/جزر/خس» render | FAIL (name only, no text) | PASS |
| brief B: the model's own word «مشكلة» does not render | PASS | PASS |
| brief A: no invented ingredient renders | PASS | PASS |
| the model's rearranged tagline is not used | FAIL | PASS |
| order → `pending`; non-https → 422; confirm and list without the key → 404 | FAIL (no route) | PASS |
| no jobs module → 503 and still `pending`; failed creation → 422 and `pending` | — | PASS |
| with the key → `active`, job id recorded, `page_change` at 24h | — | PASS |
| 563's card case: a stated claim renders, an unstated one does not | PASS | PASS |

Also green: builder's probe 99 checks, `ci_guard` PASSED, `run_gates.sh` GREEN.

**What 3.5.566 did not fix.** `ok_claim` is still word containment, so a description assembled from
the brief's words in a different order still passes — the tagline is now immune because it is never
the model's, the description is not. Stripping words from a sentence can leave an odd line where the
removed word was a connector; the residue under two words is dropped rather than rendered, but a
three-word fragment can still read awkwardly. The guard watch still runs on the owner's account and
alerts the owner: there is no per-customer delivery address (K-023), and the order's copy promises no
alert to the customer for that reason. 563's card case is proven deterministically in the gate, not
on a live page — the live model has not been observed emitting a card for a brief that states one.

---

## 19 December 2026 — 3.5.564

Base: the live 3.5.563 bytes (`f3fa770`, `app/omega/api.py` md5 `b786f2d0fa3b32970f6da99f9c8d779b`),
which is what the builder cut against rather than the tree he had been sent. After the cut:
`55f562713f7f7580b192eac37a241614`. `VERSION` and the first line of the `Dockerfile` moved together
(D-001).

Three changes in one version, each with its own gate so a failure names itself instead of saying
"564 broke":

1. **Every assertion about the business is the client's sentence, or it is absent.** Five sites that
   were held to the half-the-words test now use `ok_claim`, which needs every word of the claim to be
   in the brief: section item text (the salad), product descriptions, the tagline and eyebrow,
   `sections[].intro`, and hours. The cta is a label, not a sentence. Where a value fails,
   `_cl_from_brief`'s own clause replaces it, so a page keeps the client's real summary instead of
   losing the field. The tagline matters most: it is the meta description, the og and twitter
   descriptions and the JSON-LD description, so an invented one is invented everywhere a crawler or a
   share card reads the page.
2. **`docs/`** — the eleven documents, at the repository root, as D-014 requires.
3. **`/business/guard` sells the daily check at 299 EGP/month** (D-021). The page promised hourly
   monitoring and a weekly Arabic report; the only job kind anything creates is `page_change` at
   24h. The page, the chat's own price row and the `/services` card now state the daily check and
   nothing more.

Verified locally, printed as values:

| gate | result |
|---|---|
| builder's probe on the 564 bytes | **PASS, 99 checks** |
| builder's probe on the 563 bytes (the control) | **6 FAIL**, each naming a live invented value — the gate discriminates rather than always passing |
| `python3 ci_guard.py app ci_baseline.json` | **PASSED** — 31 files, `urlopen` 108, swallowed 469, duplicate definitions 3 |
| `run_gates.sh`, 12 gates | **GREEN** |
| `_product_page_html("guard")` rendered | «299 جنيه» present; «499» absent; «على مدار الساعة», «كل أسبوع», «تقرير أسبوعي», «كل ساعة» absent; «كل 24 ساعة» present |
| `SERVICE_CATALOG` guard row | «299 جنيه في الشهر، بفحص لصفحتك كل 24 ساعة وتنبيه أول ما تتغير.» |

**What 3.5.564 did not fix.** Written down because an entry that lists only the closures teaches the
next session that the area is finished:

- `ok_claim` is word containment, not meaning. A brief that contains the words anywhere still lets a
  rearranged sentence assert something the client did not say.
- The guard watch is created by the chat tool on the owner's own account: the alert reaches the
  owner, who relays it. There is no per-customer delivery path and nothing turns a transfer into an
  active watch (K-023).
- The tagline falls back only to the brief's own clause. A brief with no description at all still
  yields a page with no tagline, which shares as a bare title. The builder's decision; accepted.
- `_services_html` is defined twice (`api.py:31605` and `api.py:52767`). The later definition wins,
  so the product cards with prices in the first never render on `/services`; the guard card's price
  was already invisible there before this version. Not fixed here.
- When the client's own cta is not a label, the default label is still ours.

---

## 19 December 2026 — 3.5.538 → 3.5.563, one day

Live at the end of this window: **3.5.563** (`/health`, measured 11:29:09 EET, 22 seconds after it
reported `starting`). The window opened at 3.5.538.

| version | what changed | commit(s) | how it was verified |
|---|---|---|---|
| 3.5.538 | the event loop stops blocking on the store; the slow-probe line stops hiding | `4a2e89b` | build + deploy (artifact path) |
| 3.5.539 | batch 2: device price, spacing rule, conditional small-talk | `c421120`, `1513dd2` | as above |
| 3.5.540 | `_beh_filter` runs per line, list newlines survive | `df97862` | as above |
| 3.5.541 | steps on their own line (4أ); a model number is not a price | `abc2d0c` | as above |
| 3.5.542 | revert the w3-03 hit-threshold hunk — a device price no longer answers a rumour | `4ea4fb6` | as above |
| 3.5.543 | the revert as its own tree | `638cb61` | as above |
| 3.5.544–545 | w3-04 + w3-05 (market answers) | `9aec896`, `df3a07a` | as above |
| 3.5.546 | w3-06 office guard | `ec07dc6` | as above |
| 3.5.547 | w3-07 English office guard | `d8ffa3c`, `ba2c1c4` | as above |
| 3.5.548 | **flat build**: `FROM python:3.12-slim`, no previous app image in the ancestry | `2bd4cd0` | image boots and serves |
| 3.5.549 | w3-07 on the flat base; `VERSION` moves with the tag | `ee44f38`, `8a3627d` | `/health` on the new image |
| 3.5.550 | p431 steps rule + product-number fix; a refusal in front of a bare source line | `c698328`, `bc886d6` | artifact build |
| 3.5.551 | **closes the `/selftest` and `/diagnostics` exposure**: harness key compared as bytes, `_admin_ok` for destructive routes, CSP on public pages, build-save script check | `2c4355f`, `f0d3e14`, `ebffffd` | endpoint probes; the non-ASCII-header bypass no longer opens the gate |
| 3.5.553–554 | the build job records its owner, so the visitor's own link survives the build | `7d395e6`, `86237b6` | build + chat job |
| 3.5.555 | **first build from the repository itself** (`main` `9038da0`) — no uploaded artifact in the path | `9038da0`, `f6c675b` | `verify.yml` green, deployed |
| 3.5.556–557 | the api file carried through the repo build; the README rewritten to describe the running system; the `tests/` suite and the `Dockerfile` test stage added; the two English documents made public | `4d0915c`, `abce373`, `b299bb3`, `13189b7` | `verify.yml`: image builds, boots, serves the public pages, refuses `/vault`, runs the suite |
| 3.5.558 | the source map stands down for a build ask; the refusal the price path writes is named; the ci ratchet drops to what the tree measures | `cbaef38`, `f660e85` | as above |
| 3.5.559 | the builder answers a thin brief with a question and a full one with a page | `d76bb99`, `e17bb96` | build + live build job |
| 3.5.560 | **the last mile**: build pushes `:latest` and calls the Render deploy hook after the push, on `main` only; the `Dockerfile` names the version | `cc8549a`, `573e936`, `31356cf`, `3346ba3`, `408d6a5` | merge → image → Render → `/health` advanced without a person |
| 3.5.561 | the phone-number rules on a built page (the client's number, never OMEGA's), the brief's verbs, and the guard that every line under a `tags:` block is a registry reference | `9c3fa79`, `8d88323` | `verify.yml` (this is the version whose first run failed at 08:56Z on the version-agreement step, then passed) |
| 3.5.562 | **the probe key reads nothing under `/selftest`; the admin key writes, and both fail closed** | `fd42e8c`, `8bcc96e` | endpoint proof: `gh-token`/`gh-put` with no credential → 404; with the admin key → the route's own 422, not the gate's 404; GET `/selftest/keys` → 404; malformed bearer neither raises nor passes |
| 3.5.563 | (a) the admin key can reach a write route at all — the OR sits outside the try that computes the harness answer; (b) **the feature cards and the FAQ render only from the brief's own words, or not at all** | `ba5340b`, `814a112`, merge `f3fa770` (PR #9) | `verify-build` green 09:24Z; probe 81 checks, 8 fail on 3.5.562, all pass on 3.5.563; control: a brief that states the claim still renders it. Deployed: `build-omega-image` run `50470679634` success 09:26:37Z, `/health` `3.5.563` at 09:29:09Z. **Behaviour not re-measured on production** — no build was submitted to the live service |

### What 3.5.562 did not do

It closed the read path and gave the admin key the write path — but on the deployed image the
admin key **cannot reach** a write route, because the middleware still asks only `_harness_ok`
before the write check. That is the first half of 3.5.563. Until 563 ships, `OMEGA_ADMIN_KEY` is
inert on the live service: a write under `/selftest` carrying the admin key alone answers 404,
because the request never gets as far as `_admin_ok`. (The owner's own browser session and the
per-boot harness key still reach those routes, so this is a missing path for the admin key, not a
lockout.)

### What 3.5.563 does not do

It does not touch the tagline («أحلى كشري في المعادي» is the same family of claim but a separate
rule), and it does not add a test to `tests/` — its gate is a per-version probe script, which is
the pattern `TESTING.md` §5 calls a gap.

---

## The chain before 3.5.538 (by reference)

`DEPLOY_RUNBOOK.md` "The chain as built, 17 Dec" records 3.5.526 (account deletion), 3.5.527
(sessions you can see and end), 3.5.528 (roles through the access table + the audit log) and
3.5.529 (TOTP), each as a separate GHCR tag with its amd64 manifest digest, its `api.py` md5 and its
Actions run id. Those four are the most recent entries with that level of recorded evidence; the
versions between then and 3.5.538 were shipped through the uploaded-artifact path and their
per-version evidence lives in the runbook's later sections, not here.

The runbook's §1 table still says live `3.5.498` / target `3.5.537`. It is stale (K-010). `/health`
is the arbiter of what is live.

---

## Format for the next entry

```markdown
## DD Month YYYY — 3.5.NNN

Base: main `abc1234`, api.py md5 `…` (live 3.5.NNN-1)
Changed: <one line per behaviour change, with file:line>
Verified: <the exact request/probe and its result — not "tests pass">
Deployed: <image tag, deploy id if known, /health after>
Did not do: <what a reader might assume this fixed and it did not>
Issues touched: K-00x opened/closed
```
