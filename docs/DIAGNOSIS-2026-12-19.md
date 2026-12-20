# The loop-stall investigation — 19 December 2026

> **CORRECTION, 08:55 on 20 December: the "17 unbounded sites" do not exist.** The earlier line in
> this file - "31 reachable from the chat path, 17 of those with NO timeout" - came from scanning
> four lines after each `urlopen(` for a `timeout=` keyword and reporting a miss as absence. Every
> one of those 17 passes a timeout: `_cf` 12.0, `_firecrawl_scrape` 12.0, `_gemini_answer_raw` 20.0,
> `_gemini_grounded_search` `_cap(25.0)`, `_gnews_search` 4.0, `_groq_only` 20.0, `_http_text` 6.0,
> `_judge0` 30.0, `_resolve_link` 4.0, `_wiki_text` `float(timeout or 5.0)`, `_worker_search` 12.0,
> and `_pool_call`, `_gemini_stream_call`, `_groq_stream_call`, `_wd_cached_get` take `timeout` as a
> required argument. The chat-path distribution is 3 to 45 seconds, all bounded. The two worst are
> `_pub_http` at 45 and `_judge0` at 30 - too long for a turn, but bounded, which is a different
> defect from an unbounded one.
>
> **The same mistake as `last8`:** an instrument that looks a fixed distance past a call site
> reports absence as fact. Both were mine. A claim of "none" needs a scan that cannot miss, or it is
> a guess wearing a number.

# The loop-stall investigation — 19 December 2026

> **On the `/ready` number, and the health-check risk - added 08:37.**
>
> **Every route in the process waits behind a blocked loop; `/ready` is just the one that is
> measured.** Its 2.799s during a 7.781s chat block is not a slow readiness check, it is a slow
> everything. `/ready` is already off the store (`run_in_executor` with a capped wait) and already
> caches its verdict, so there is nothing in the handler to make faster - a single-process ASGI app
> cannot serve any route while the loop is held.
>
> **The health-check risk, argued from survival and not from the config.** 3.5.617 ran eleven hours
> and took blocks of 7-15 seconds throughout, five of them in 48 seconds at 08:34 from a real
> client. A health check with a timeout near three seconds would have restarted the process during
> that night. So either no health check is configured, or its timeout tolerates what we see. **This
> is an inference from survival, not a reading** - the configured path and timeout live in the
> Render dashboard and no Render API key is present on this box (`/home/sandbox/.vault/` has an
> empty `render-api-key-omega-598a46/` directory). It goes to Omar as one line, and the inference is
> replaced by the actual value when he gives it.

# The loop-stall investigation — 19 December 2026

> **Two rules from 20 December, written down because both were learned the hard way.**
>
> **Gate before push, not after.** 3.5.618 went to main at 08:16:50 with a fix whose own gate had
> not been run against a live build, and the gate failed it: the interleaved price/advice check came
> back 1 of 3 on the price line and 2 of 3 on the advice question. A build that has not passed the
> gate for the thing it changes is not a candidate for main, whatever the deploy interval says. The
> twenty-minute floor stays, behind this, as the limit on churn rather than the test of readiness.
>
> **The gate has to interleave.** A sequential three-of-three passes with the shared-global bug in
> place, because the bug needs two turns alive at once. 617 passed four sequential runs and failed
> the fifth; 618 failed on the first interleaved run; 619 passed three interleaved rounds, 3 of 3
> exact on the price line and 3 of 3 clean on the advice question.
>
> **And a third, from the fix itself:** `_TURN.reset(_tok)` runs at 40797, before the exit guard at
> 40975, so a guard that reads the turn context reads the *previous* turn. The message has to be
> taken from the local the turn dict was read into (40864), which survives the reset. 618 fixed the
> write and not the read, and the gate is what caught it.


> **The defect class, added 05:40 on 20 December: a module-level global standing in for per-turn
> state.**
>
> `_LAST_MSG = [""]` (api.py:42055) is written by every request at 42684 and read on the answer
> path at 40237 (`_de_list`) and 40975 (the price exit guard). One slot, all requests. When two
> turns overlap, the slot holds whichever request wrote last, so **one customer's message can
> decide another customer's answer**.
>
> Measured on 617 at 05:35, in the same minute, in opposite directions:
> - an advice turn («عايز أشتغل أونلاين في البيت، أعمل إيه؟») read a *price* question from the slot,
>   `_price_word` came back true, the answer carried no figure, and the price refusal
>   «مش لاقي مصدر واضح عن السعر النهاردة…» replaced a good answer;
> - a price turn read an *advice* question from the slot, `_price_word` came back false, the rule
>   stood down, and the model's own 5د refusal went out - one in three at 05:35 against six of six
>   at 22:14 and 23:14 when nothing else was running.
>
> Both are the same line of shared state. It also explains why the 617 gate passed four runs and
> failed the fifth: a sequential three-of-three never has two turns alive at once.
>
> **The fix, in batch one:** at 42684 also write the message onto the turn dict
> (`_t = _TURN.get(); if isinstance(_t, dict): _t["msg"] = _msg`), and at 40975 read the turn first
> (`_own_msg = str((_TURN.get() or {}).get("msg") or _LAST_MSG[0] or "")`). One change closes both
> directions and the `_de_list` read.
>
> **The class audit, done from the tree at 05:39.** There are 166 module-level mutable globals with
> index writes in `api.py`. The ones that carry *per-request* state rather than a cache, counter or
> circuit breaker are two:
> - `_LAST_MSG` - answer-deciding. The defect above.
> - `_CUR_ROUTE` (declared 8559) - written per request (path and start at 8868-8869, task at
>   8600-8601) and read for lag attribution at 8821. It cannot change an answer, but it can label
>   one request's block with another request's route, which is the same shape as the "ring naming
>   whichever loop started last" fault from earlier in the night.
>
> The rest are global by design and were checked: `_SEARCH_DIAG` and `_STORE_DIAG` (diagnostics),
> `_KB_STATS` (counters), `_DOS_ST` and `_PROV`/`_HSTAT` (per-provider breakers), `_HEALTH`/`_HEAL`
> and `_MAINT` (background state), `_LOOP_LAG` and `_REM_LOOP` (owned by their own loops).
>
> **The gate lesson:** the negative gate is what would have caught this - the advice question must
> never return the price line - and it has to be asked *interleaved* with the price question, not
> after it, because the failure needs two turns alive at once. That is the third time this night a
> gate was the fix.

# The loop-stall investigation — 19 December 2026

> **Two instrument notes that replace a week of guessing, added 03:45.**
>
> **`loop_lag.last8` is a top-eight-by-lag ring, not a chronology.** A 3.4s block incremented
> `count` and added no entry at all, and the stored entries are not in time order. Every claim of
> the form "the blocks cluster at ..." was read off this field and is an artefact of which eight
> samples survived: the :13-:19 hourly pattern and the 36-42 minute age clustering were both
> withdrawn for this reason.
>
> **`loop_lag.last_at` is the timestamp of the most recent block**, and `last_task` rides with it.
> It holds still while `count` is flat and jumps the moment `count` moves, so polling it gives a
> block timeline at whatever resolution the poller can afford, without the ring at all. Measured
> 03:36-03:40: `last_at` sat at 03:36:45 for two and a half minutes while `count` stayed at 137,
> then moved again only when a new block landed.
>
> **The label gap.** The app sets `legs_probe` as the chat turn's own task label, and the biggest
> blocks are stored with an empty `task`. So those blocks land outside the labelled section of the
> turn - before it starts or after it ends - which is where the next stage mark belongs.
>
> **Ruled out from the code, so nobody re-checks them:** `keepalive.loop` pings `/health` every
> 600s from its own thread and does nothing else; `_self_ping_loop` does the same at ~570s with a
> 20s timeout; `/health` is a plain `def` reading only in-memory diagnostics, so FastAPI serves it
> from the threadpool and it touches no store. `_visit_tick` - the only Neon write near a request -
> is attached to the HTML page route alone, not to `/health` and not to `/api/webchat`. None of the
> three can hold the loop, and there is no hourly timer in the process: the only `while True` loops
> are the 1ms thread-gap watch, the 0.1s lag watch, the 6h legs probe and the 0.01s audit worker.
>
> **What the sampling showed anyway, with nothing but /health reads from this box:** 03:36:17
> `count` 135, `blocked60` 21.6; 03:36:28 `count` 136, `blocked60` 25.7, `recent60` 4; 03:36:46
> `count` 137. Then flat - `count` 137 and `blocked60` 0 from 03:37:50 to 03:40:31. Three turns
> inside thirty seconds produced 25.7 seconds of blocked time in one minute, and then nothing for
> two and a half minutes. Three turns in half a minute is not heavy load, which is why the fix is
> the blocking call sites and not capacity.

> **The finding of the day, added 23:26 at the top because it outranks everything below.**
>
> **92 blocking `urlopen(` call sites against 12 `run_in_executor` sites.** Counted on the 617 tree
> (`omega/api.py`, comment lines excluded): 92 sites, of which **31 are reachable from the chat
> path** by static call graph, and 61 sit in workers, auth, publishing and self-tests. The blocking
> sites carry timeouts of 3, 4, 5, 8, 10, 12, 15, 20, 25 and 45 seconds, and 17 of the 31 chat-path
> sites pass no timeout at all. The observed block lengths on 617 - 9.894, 7.753, 7.679, 7.620,
> 7.550, 7.241, 6.901, 6.851 - sit inside that band.
>
> 615 moved one call off the loop (`_fx_answer` through `_in_exec`) and left ninety-one. That is
> the freeze, and the day was spent measuring its shadow.
>
> The 31 chat-path sites, by function and timeout:
>
> | function | timeout | sites |
> |---|---|---|
> | `_pub_http` | 45 | 1 |
> | `_page_text` | 15 | 1 |
> | `_paiza` | 15 | 2 |
> | `_anim_dispatch` | 12 | 1 |
> | `_fx_rates` | 10 | 1 |
> | `_gemini_list` | 10 | 1 |
> | `_sports_feed_line` | 8 | 2 |
> | `_weather_answer`, `_weather_wttr` | 8 | 2 |
> | `_wiki_api` | 5 | 1 |
> | `_wd_search` | 4 | 1 |
> | `_wiki_fact_search` | 3 | 2 |
> | `_cf`, `_firecrawl_scrape`, `_gemini_answer_raw`, `_gemini_grounded_search`, `_gemini_stream_call`, `_gnews_search`, `_groq_only`, `_groq_stream_call`, `_http_text`, `_judge0`, `_pool_call` (x2), `_resolve_link`, `_wd_cached_get`, `_wiki_text`, `_worker_search` | none | 17 |
>
> Method and its limits: functions are delimited by `def` and indentation, edges are name-calls
> found in each function body, and reachability is a breadth-first walk from `webchat`,
> `_webchat_impl_inner`, `_core_answer`, `_core_answer_v1`, `_price_answer` and `_fx_answer`.
> Dynamic dispatch, `getattr` and string-keyed lookups are invisible to it, so the 31 is a floor,
> not a ceiling - a site listed as off-path could still be reached through a table.
>
> `_fx_rates` (timeout 10) is on the chat path, which is consistent with the price turn being the
> one that blocks. Tomorrow's order therefore changes: inventory first, then move the reachable
> sites off the loop in batches, with the loop number and the turn number after each batch, and the
> outer request marks riding in the first batch so the next one can be measured.


Written the same evening, from the measurements, so the next session starts from numbers rather
than from the story. Every claim here has the measurement that produced it; anything that was
argued and not measured is marked as such.

## The two stall families, and their sizes

1. **Host starvation, up to about half a second.** `thread_gap_ms` on 3.5.600: 153,382 sleeps of a
   1ms daemon thread, worst gap 550.7ms. The process is genuinely not being scheduled in short
   bursts. This is the free instance's CPU share - `cpu.cores` reads 0.038 under a ten-turn burst
   and 0.081 at rest, and lower under load than at rest is a throttle, not a slow path. Nothing in
   our code fixes it. The answers are the concurrency cap, accepting it, or paying for capacity.
2. **The loop held by a synchronous call in a request path, up to about 4.5 seconds.** In the same
   window the loop blocked 4.384s while the sleeper's worst gap was 550ms - eight times longer than
   any host gap, with other threads in the process still running. That part is ours. Next build:
   `_price_answer` (42848, 42880) and `_web_gate` (39682), both reaching the store with no
   `_in_exec` between them and the loop.

Do not let one explain the other. They are different causes with different fixes.

## The third class: a process replaced with no deploy behind it

Found at 18:35, after the fact, and it is neither of the two above.

At 18:27:52 the 3.5.600 process that 3.5.600's own deploy had started at 16:16:20 was replaced. The
version stayed 3.5.600; `started_at` moved to 16:27:41; the loop ring, `wall_s`, `cpu` and every
age since boot reset with it. Nothing else moved: main was still `832fea9`, no deploy ran, no
version changed. Uptime at the moment it was replaced was eleven and a half minutes.

It was found from outside, and only because two readings disagreed with what we already knew: a
client timed out mid-request, and an age that should have been forty minutes read four. There was
nothing in our own record to say the process had changed - no ring entry, no log line, no counter -
because the old process never got to write one, and the new one had no way to know it was not the
first.

**Why it matters more than a stall.** A stall costs seconds. A replacement costs the turn that was
in flight, silently: the client sees a timeout with no error behind it, and every measurement taken
afterwards is about a different process than the one before. Worse, the two look identical from
outside unless you know to check `started_at` - which is why the deploy proof is `/ready` twice,
and why a version match with a new `started_at` is a silent restart, not a deploy.

**How to tell them apart.** A blocked loop keeps its age. Only a replacement resets it. Any reading
that resets without a version change is this class, not the ten-second family, and it must never be
pooled with it.

**What makes it visible now (3.5.601).** `mem` on `/health` gives resident and peak from
`/proc/self/status`; `boot` gives a boot counter, the previous process's start, and how many seconds
ago it died, written to the store as `boot:last` so it outlives the process it describes. The first
readings on a fresh 3.5.601 process, 75 seconds after boot with no traffic: `rss_mb` 290.5,
`peak_mb` 341.5, `boot` n 1, `prev_at` 0, `since_prev_s` null.

**The out-of-memory reading, tested and cleared the same night.** The free instance has 512 MB and
peak read 341.5 at rest, with nothing running - about 170 MB of headroom - and an out-of-memory kill
produces exactly this signature: no deploy, no ring entry, no log line, because the process is gone
before it can write one. So it was run: ten concurrent chat turns on 3.5.601, `peak_mb` read before,
immediately after, and two minutes after.

| | rss_mb | peak_mb | process |
|---|---|---|---|
| before | 287.4 | 341.5 | `p_bf9ab7a7` |
| immediately after (35.0s wall) | 292.8 | 341.5 | same |
| two minutes after | 292.9 | 341.5 | same |

The burst added 5 MB and did not move the peak at all. The 341.5 watermark was set during startup,
not under load, and it was still 341.5 two minutes later - no growth, no spike, nothing to recover
from. The process did not restart (`process_id` and `boot.n` 1 unchanged throughout). **OOM is
cleared for concurrent chat load.** The 18:27:52 replacement is therefore still unexplained, and it
is recorded here as unexplained rather than given a story.

Two things the same burst did show, both for tomorrow rather than tonight:

- One of the ten turns came back **429 Too Many Requests**. The rate limiter is in-memory and keyed
  by IP, so ten concurrent turns from one address trip it; nine turns actually ran, and the load
  numbers below are nine turns.
- `store_wait` over 250ms three times in that burst: `_kv_set:_mem_turn_store` at 583 and 585 ms and
  `_preamble_read:_run` at 438 ms. All chat-path store calls. They belong with the same fix family
  as `_price_answer` and `_web_gate`, and none of them is the 4.4s block.

The stall numbers are unchanged by 601, as expected - nothing in it touched a request path: worst
4.439 s and `blocked60` 16.44 s against 600's 4.384 and 14.21, with `thread_gap_ms` 608.2 against
489.0 at rest and 505.2 before.

## What was fixed, and what each fix was worth

- **596** moved five store statements per chat turn into the executor. Measured on 599 across the
  same fourteen-turn burst: worst 10.045 -> 4.635, blocked60 20.587 -> 15.378, and `store_wait`
  empty across the whole burst where 596 had three waits over 250ms with a 435ms maximum. The cost
  was turn latency; 599 gave some back. Kept, on the numbers.
- **592/590** made the price class answer from a real source with its own number and date, and lead
  with the age when the row is older than thirty days: «آخر سعر معروف، مش سعر النهاردة (2026-06-10)».
  Before that, a chair on Mars was answered with the price of a train seat.

## The hypotheses that died, and what killed each

1. **DNS** — `/diag/latency` timed `getaddrinfo` at 3-8ms.
2. **The store lock** — `store_wait` max 435ms across a burst whose blocks were 2.5-10s; and
   `store_busy_who` never fired in 1,847 requests at eight threads.
3. **A periodic timer** — an idle window of 50s with zero requests: `count` frozen at 48,
   `recent60` fell 21 -> 0. A 2-3s timer would have added about twenty blocks.
4. **Synchronous outbound HTTP on the loop** — every call on the chat path already sits behind
   `await _in_exec(...)`; the check that killed it is in the 3.5.598 entry.
5. **The GIL** — a real 240,181-byte Google News response parsed with the search leg's own regex
   pipeline costs 6ms and produces a worst loop gap of 17ms, on the loop or in a thread.
6. **Host starvation as the whole story** — killed by `thread_gap_ms` itself: the sleeper stayed
   flat while the loop lost 14.2s. Starvation is real but it is the smaller half.

## The instruments that lied, and how each was caught

Six in one day, every one silent rather than loud, every one found by checking it against a known
answer:

1. A health check that read the first 300 bytes and passed by luck.
2. A task marker set once per thread, so `last_task` named whichever loop started last.
3. A route marker that was last-writer-wins, so blocks were attributed to whatever request touched
   it most recently. Replaced with an in-flight registry: one path, or `concurrent(n)`.
4. `in_app_ms` in the ring, which was `age_ms` under a lying name. Removed.
5. `store_busy_who`, which could only fire on a 2.0s timeout, so a busy store read as idle.
6. A ring that evicted by recency, so a 10.038s block was pushed out by smaller ones within five
   seconds. Now keeps the eight largest.

**The rule that survives the day:** an instrument must be tested against a case where the right
answer is known before it is trusted to report on a case where it is not.

## The commercial fact

The free instance has roughly a tenth of a core. At that size the product serves single-digit
concurrent conversations: six concurrent turns on 600 took 22.9-37.8 seconds each and cost the loop
14.2 seconds of every 60. That is a capacity decision for the owner, not a bug, and it belongs next
to the prices.

## The login path: the same family, found the same night, not built

`_auth_verify_password` is called synchronously inside the async `/api/auth/login` handler, so the
whole scrypt runs on the loop. Every sign-in freezes every other request for about a second, and
about five on the success path. Same family as `_price_answer` and `_web_gate`, same fix: move it
with `asyncio.to_thread`.

Measured live at 19:00, two attempts each, all 401 `bad_credentials`:

| request | wall |
|---|---|
| address that does not exist | 1219 ms, 1284 ms |
| existing account, wrong password | 917 ms, 790 ms |
| successful sign-in (earlier reading) | ~5016 ms |

**A correction that belongs in the record.** The 5:1 was first read as an account enumeration
oracle: slow means the account exists. It is not. The comparison group for the five seconds was a
*successful* sign-in, which after a correct password does `touch_login`, a token lookup, possibly a
verification mail, the audit write and a session mint - work an attacker never reaches without the
password. The comparable pair is existent-with-wrong-password against nonexistent, and that gap is
about 1.4:1 and *inverted*: the existing account answers faster. A real signal, but a weak one, and
not what the first reading claimed.

`_auth_dummy_verify` already exists and already runs the same verify on the no-stored-hash path, so
the usual half of the fix was already in the code. What may explain the inversion is that a stored
hash carries its own `n, r, p`: if older rows carry smaller values than the current constant, an old
account verifies faster than the dummy does. One query against the account store answers it.

**Two decisions to keep.**

1. **Do not lower the scrypt cost.** N = 2^14 (16384), r = 8, p = 1, dklen 32, `maxmem` 64 MB, at
   api.py 60503-60505, travelling with each hash. On a normal core that is roughly 50-80 ms; on this
   instance it measures 0.8-1.2 s, the same 15-20x slow factor the 0.048-core reading predicts. The
   parameter is not wrong for the hardware's sake - if anything 2^14 is at the low end of current
   guidance - and lowering it would weaken every stored password to buy back time that belongs to
   the loop, not to the hash. The fix is *where it runs*. Anyone proposing a smaller N is solving
   the wrong problem.
2. **Rehash on login.** If stored rows carry mixed parameters, the standard answer is to rehash every
   old row on its next successful sign-in, which removes the class rather than making the dummy
   verify imitate each row's age. Until that lands, a dummy that matches the current constant will
   not match old rows, and any timing gap will differ by account age rather than by existence.

---

## The night's second half: what 601-617 actually changed

Seventeen versions reached an image between 16:00 and 21:37. This section records the four that
changed behaviour, the one that did not, and the number the next session should optimise.

### The price guard: the leak was not in 616

The report was that the Mars-chair question «سعر كرسي المريخ كام؟» came back in the model's voice
instead of the fixed product line. The first suspicion was 616, because it landed seven minutes
after 615 and mid-burst. That was wrong, and the diff says so: `git diff b189516 80b3dc4` touches
32 lines in `api.py`, all of them timing inside `_fx_answer`, plus the changelog and the Dockerfile
version line. No guard code, nothing near `_in_exec`'s context handling.

Three asks on 616, twelve seconds apart, all three identical: «محتاج أشوف المصدر، مش هخمّن. لازم
أشوف مصدر حديث للسؤال ده قبل ما أجاوب.» That is prompt rule 5د word for word, plus one sentence the
rule forbids. The model was following a rule about undated sources, not leaking through a queue.

`_price_answer("سعر كرسي المريخ كام؟")` returns `''` on 616's tree, and so does the ticket
phrasing. No deterministic answer existed, so the model decided.

The hole was in the exit guard: `_own_price_ask_mine` (api.py:39887) ends with "an unclear price
ask («السعر كام؟») is answered from our list too", so it read the Mars chair as a question about
our own price list and stood the whole guard down. That is why no fixed line reached the page, and
it is why the ticket question had nine model-voice wordings: the guard exempted both.

3.5.617 puts one rule above that exemption: a turn whose question is a price question and whose
answer carries no figure and no source is replaced with `_NO_PRICE_ROW_LINE` (api.py:23063), the
approved line «مش لاقي مصدر واضح عن السعر النهاردة، فمش هخمّن. جرّب تسأل تاني بعد شوية.» The same
constant now backs `_price_guard`'s no-relevant-source branch, so there is one string, not two.
An answer carrying a figure or a date still falls through to the old rules, which is how the
owner's dated last-price line survives.

Measured on 617 after deploy: the Mars chair 3 of 3 exact (6.28s, 7.16s, 3.82s), the ticket 3 of 3
the same line (6.72s, 6.63s, 3.99s), and the furniture question still returns its dated row with
one card (12.09s).

**The strings a price question can reach on 617**, because a future gate will score against one of
them and must pick the live one:

| line | text | produced by |
|---|---|---|
| `_NO_PRICE_ROW_LINE` 23063 | «مش لاقي مصدر واضح عن السعر النهاردة، فمش هخمّن. جرّب تسأل تاني بعد شوية.» | any price question whose answer arrives with no figure and no source |
| `_NO_ROW_PRICE_LINE` 47294 | «السعر بيتحدد بعد ما نفهم الشغل.» | one of our own services named, no table row (PR002) |
| `_IMAGE_GEN_LINE` 15387 | «توليد الصور جوه الخطط، مش خدمة بسعر منفصل.» | the same branch, when the ask is about images |
| stated number 47824 | «الـ15 مش رقم في قايمة الأسعار عندي.» + «أنهي خدمة تقصد؟» | a bare number with no service |
| `_NO_SOURCE_LINE` 44673 | «مش لاقي مصدر لحظي دلوقتي.» | a figure with no card; rebuilt by `_dead_end` before display, so rarely read literally |
| `_PRICE_UNKNOWN` 50689 | «مش معايا أسعار الخدمات دي من قايمة الشغل. قولي محتاج إيه بالظبط؟» | a web-sourced price claim - **shadowed by the first line since 617** |

The last one matters: the style trainer's guard arm scores against `_PRICE_UNKNOWN`, which a
customer can no longer see on a price question. That arm should score against `_NO_PRICE_ROW_LINE`
before its next score is read as a live number.

### The dollar: reachability, not wording

`_fx_answer` already answers «سعر الدولار بكام النهاردة؟» with today's rate when the feed answers:
locally it returns «الدولار النهاردة حوالي 54.14 جنيه، سعر مرجعي حسب open.er-api.com، آخر تحديث
2026-12-19.» Live, the same question answers with the CBE row dated 17 December in about two
seconds. The feed is not reachable from the product's box and fails fast. The fix is a reachability
proof published beside `fx_probe`, not a sentence.

### The news leg: still open

Rows resolved to facebook.com, aawsat.com and 365scores.com, not articles; 612 drops any host not
on `_NEWS_HOST_ALLOW`. One real publisher date was read end to end:
`https://www.almasryalyoum.com/album/4425922` → `article:published_time 2026-12-01 18:36:14`.
Sitemap rejections, with reasons: shorouk 500 locations and no `lastmod`; youm7 sitemap 404, robots
disallows non-Googlebot, empty RSS channel; masrawy sitemap 404 and `/rss` serves HTML;
elwatannews and dostor 403 our egress. The three-step leg (whitelist → sitemap for URLs → article
page for `datePublished`) is tomorrow's item two.

### Turn time leads, the loop explains it

616 is the best build of the night on loop blocking (`blocked60` 3.466 against 11-20 earlier) and
the worst on every column of turn time (median 6.95, worst 24.90, total 113.8 against 81-96). A
loop gate alone would have called that progress. From here the headline number is turn wall time,
median and worst; the loop number is the second line, because it explains why *other* people were
hurt, not what the person asking experiences.

The furniture turn is the case to open: 21.7s on a cold ask against 8-10s on repeats, same
question, same answer. Something the first ask waits for, a repeat does not. On 616, alone, the
same question took 11.84s and returned its dated row; under the burst it took 24.9s. The stage
table around it: `early_done` 725-732ms constant (the `_in_exec` hop), `pre` 1283-3000ms, `core`
1315-4679ms, `final_clean` 533-557ms. The seconds are after the hop, inside `pre` and `core`.

### The deploy key

The key at `/tmp/dk/omega_deploy` cannot be deleted from this box: the GitHub token held here is
Contents + Actions only, and `GET /repos/.../keys` returns 403 `Resource not accessible by personal
access token`. It is verified alive. One action for Omar: widen that token's Administration scope,
or delete the key on the repo's Deploy keys page.

### Tomorrow, in order

1. The furniture turn's cold path: find what the first ask waits for that a repeat does not.
2. The news source: whitelist, sitemap for URLs, article page for `datePublished`, rejections with
   reasons. almasryalyoum is the one that works today.
3. Agent Studio: execute an approved step. The gate is a real click on the live page.
4. The queue probe: a timed no-op `_in_exec` call, to prove or kill the 600ms dispatch wait.
5. The dollar reachability: whether the product's box can reach er-api at all.

---

## 22:36 — the block is named: the price fetch, not the news leg

Added after the record above, because it changes the first item of tomorrow.

Two probes on the aged 3.5.617 process (started 19:37:02Z, up 58 minutes), each with a `/health`
read before and after and the ring compared by timestamp:

- **News.** «أخبار مصر النهاردة» → 3.05s, the honest date refusal, ring count +2 and **no new block
  entry**. `blocked60` 0.515 → 0.849. The stage table accounts for about 2s of it. Tonight the news
  leg does not search: it returns the refusal early, which is why it is fast and why it does not
  block.
- **Price.** «سعر كنبة 3 مقعد كام؟» → **15.70s**, the correct dated row, and a new ring entry:
  `lag 7.241`, `age_ms 7339`, route `concurrent(4)`, `n_flight 4`. `blocked60` 0.334 → **8.644**.

So the blocking path is the price fetch, which fits the seven single-route blocks from 22:10-22:16
better than a leak does: the price fetch is the one path that goes out to the web, and it blocks
when it runs.

**And the marks only cover 6.3 of the 15.70 seconds.** `early_done` 733 + `pre` 3001 + `plan` 139 +
`core` 2320 + `final_clean` 78. About 9.4s sits outside every stage - before `enter` or after
`impl_done`, and the table cannot say which. Every wrong attribution tonight came from measuring
inside a window that covers forty percent of the turn.

**Therefore tomorrow's first build is the outer marks and nothing else**: one at the very start of
the request and one at the very end, outside the turn, so the unaccounted time has a home. The
furniture warm path and the news source come after it.

One caveat kept as written: `n_flight 4` on a probe that sent one request is either the price turn
opening three more tasks of its own or the style trainer's run in flight at the same moment. It is
not read as contention. If the price turn does open three tasks of its own, the outer marks will
show it.
