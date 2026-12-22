# read:1116 — the 3-5s freeze on every answer (started 22 Dec 09:08 EET)

## What it is
`/health` `loop_parked.stacks` shows the event loop parked in
`ssl.py:1116:read <- ... <- urlopen` on **MainThread** during `/api/webchat`, with
`loop_lag.worst` up to 5.5s and `blocked_requests` counting `/ready` at the same moment.
So the answer path does synchronous HTTPS on the event loop: one slow host freezes every
other request, `/ready` included.

## Where to look
- `_guarded_open` (api.py ~49571) already notices it: `if threading.current_thread() is
  threading.main_thread(): _loop_open_note(...)`. The note is the alarm, not the fix.
- `/health` reports `conn_on_loop: N` and `conn_loop_slow[]` with the caller stack
  (`_conn_caller()`), which names the exact function doing it.
- The store calls are already off the loop via `_in_exec` (3.5.538). The network reads in the
  answer path are not.

## Fix shape (to measure first)
1. Read `conn_loop_slow` from live `/health` after one webchat turn: it lists the top hosts
   and callers. Fix the worst one first, not all of them.
2. Offload that call with `await _in_exec(...)` (already the house pattern) or a thread pool,
   keeping the same function and return value.
3. Gate: `/health` `loop_lag.worst` under ~0.5s during a webchat turn, `conn_on_loop` -> 0,
   the ten still 10/10, and a new live test asserting `loop_lag.worst < 1.0` right after a
   question.

## Do not
- Do not make every urlopen async in one build. One caller at a time, measured.
- Do not touch the rate limiter or the answer guards while doing this.

## Seen again on 3.5.718, 08:10 EET (Main's reading)
Main read `/health` on the same build this document measured:
`loop_worst = 2.992`, `stage: boundary`, `route: /api/webchat`, `park: read:1116`,
**`park_ms: 2750.1`**, `thread: MainThread`, `is_loop: true`.

So it is **intermittent, not gone**: it did not reproduce in three turns at 09:08 on the same
version, and it did happen at 08:10. Do not write "not present" and do not write "fixed" -
the true state is "intermittent, needs to be caught in the act".

## The instrument (3.5.721)
`_park_slow_public()` now carries the frame chain for every slow park, joined back from the
sampler's ring by signature, and a park past one second logs the chain once at WARNING. That
is the capture Main asked for: the number without the stack says nothing.

Next step: read `/health` -> `park_slow[0].stack` after a slow turn, fix the caller it names,
one at a time.
