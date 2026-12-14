# Build lessons, OMEGA

What this file is: the mistakes that cost a patch, a deploy or a false report, each with the
evidence that caught it. Written for whoever builds the next one, including me.

## 1. An anchor is a promise about text you do not own

A patch that anchors on a whole line breaks the moment any other patch touches that line, and it
breaks silently if the failure is a no-op rather than a crash.

- 3.5.408 refused to apply to the live build: it anchored on
  `_facts0 = _mem_load(_me_sub) if _me_sub else []` and the deployed line reads
  `... if (_me_sub and _hist_sid) else []`. Written against a tree older than the build.
- The fix is a stable prefix plus an insertion point, never the full line: anchor on
  `        _facts0 = _mem_load(_me_sub) if `, find the end of that line, insert after it, and die
  if the prefix is not found exactly once.

## 2. Idempotence is a marker for the change, never a version string

A patch gated on `VERSION < 3.5.4xx` reports success and does nothing when the deploy owner
numbers the build differently, or when a rebuild runs it twice. Gate on a marker the patch itself
writes (`_MEM_CARRY`), and read the number from `OMEGA_PATCH_VERSION`.

## 3. The artefact is the only honest evidence

The deploy owner's first attempt at 407 shipped green and changed nothing: it extracted only RUN
lines from the Dockerfile and both steps are multi-line RUNs with continuations, so the image ran
the curl and never ran the python. `/health` caught it. A green build status proves the pipeline
ran, not that the change landed.

## 4. Read the code, not the marker names

`_stage("core")` sits before the model call and `_stage("polish")` before `_egy_polish`, a
deterministic ~4ms string pass. Cutting polish would have saved four milliseconds and thrown away
a working guard. The 5.45s gap was the model call, and it took reading the code to see it.

## 5. Measure the premise before building on it

Refuted by measurement tonight: the retry chain, the cost of polish, an 80/50 price claim, a
"five round trips" DDL that was one, and a streaming story that was theatre played after the
answer was already complete. Each would have been a patch fixing something that was not wrong.

## 6. A probe that reports what you hoped is worse than no probe

My own leak test said "A remembers own date: yes" on 3.5.407. It was the model quoting the
earlier message out of history. `_MEM_PATTERNS` has five patterns and not one of them matches a
date, so a date cannot be in memory at all. Before believing a pass, ask which code path could
have produced it.

## 7. Extraction is not storage, and storage is not recall

Three different things, three different failures, and the answer to "it forgot my name" depends
on which one broke:

- extraction: `_mem_extract` turns a sentence into facts. Measured: «اسمي كريم، وامتحان الكيمياء
  يوم 27 ديسمبر» gives `{'name': 'كريم'}`, and there is no pattern for the exam or its date.
- storage: `_mem_save` runs inside `if _turn.get("sub")`. The memory identity at 34450 is read
  from the visitor cookie only, so a first-ever message - the one where a person says their name -
  is saved under no key at all.
- recall: `_mem_load` reads `client_id`, so anything saved under a different key is invisible.

A character that says "I don't have that" is disappointing. A character that invents your exam
date is one you cannot trust with anything. When a recall guard matches, quote the stored sentence
back; never let the model speak a fact that came from the store.

## 8. Two lists that describe the same thing will drift

The origin gate's path list missed `/api/tools/{tid}`, which spends a model turn, while
`_EMAIL_METERED_PREFIX` from 3.5.000 already lists it. One definition of the metered surface,
read by both gates, and they cannot disagree again.

## 9. A rule that refuses a foreign Origin must still let your own probes in

After 402, every non-browser caller needs an Origin header. My leak test got 403 until it sent
one. Anything that talks to the product over HTTP from outside a browser has to fake it, and a
monitor that stops working should say so loudly rather than silently test nothing.

## 10. Never mass-edit the gates at midnight

Twenty raw-Arabic gates compare unnormalised text where `_rel_norm` exists. Two are fixed and
eighteen are named in the patch docstring. Eighteen routers rewritten in one pass with no test
each is how a working product goes dark at 2am. Batches of four, a test per gate, the old
behaviour pinned.
