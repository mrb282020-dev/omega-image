# The loop-stall investigation — 19 December 2026

Written the same evening, from the measurements, so the next session starts from numbers rather
than from the story. Every claim here has the measurement that produced it; anything that was
argued and not measured is marked as such.

## The two families, and their sizes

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
