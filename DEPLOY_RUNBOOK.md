# Deploy runbook - omega (site) and omega-life-api

Written to be followed at 2am by someone tired. Every command is copy-paste. Every check has an expected value written next to it. If a check does not match, stop and roll back; do not "fix forward" at 2am.

Both services run on Render's free plan and are pulled from GHCR as pre-built images. A deploy here is a **tag change**, not a rebuild. That matters for minutes: see section 6.

---

## 1. The two services, as they are right now

| | omega (the site) | omega-life-api |
|---|---|---|
| URL | https://omega-ai-z5fx.onrender.com | https://omega-life-api.onrender.com |
| Render service id | `srv-dc8qk3avcj2c73abe080` | `srv-dcg9rsk9v7es738q4cs0` |
| Image | `ghcr.io/mrb282020-dev/omega` | `ghcr.io/mrb282020-dev/omega-life-api` |
| Live tag today | `3.5.498` (deploy `dep-dch8bgbl550s739d806g`) | `sha-8477c829acccd35c077b63378c1736c8d73b1a3c` (deploy `dep-dcgmp7bncjis739bpbh0`) |
| Target tag | `3.5.537` | `sha-6ecb71ed9947d5accb467e4d4e695268a45c7247` |
| Source field today | `3.5.498` | `sha-6ecb71ed...` - **ahead of Live on purpose** (set 16 Dec 18:53, no deploy was created) |
| Health path | `/health`, `/ready` | `/health`, `/ready` |
| Auto-deploy on push | off (image-sourced, tag change only) | off |

### The LIFE source is deliberately ahead of its Live image

`omega-life-api` has its **source** field pointing at `sha-6ecb71ed...` while its **Live** image is still `sha-8477c829...`. That was done on purpose on 16 Dec, when the dashboard's Manual Deploy button turned out to be disabled: the source was set to the proven new pack so that the January deploy is one button press with the right image already selected, and nothing was deployed.

What it means for you at 2am:

- Pressing Manual Deploy on this service will ship the new pack, not the old one. That is intended.
- To go back to the old image without deploying anything, set the Image URL back to `ghcr.io/mrb282020-dev/omega-life-api:sha-8477c829acccd35c077b63378c1736c8d73b1a3c` and choose Connect. That changes the source only; Live keeps serving whatever it was serving until a deploy runs.
- To roll back a deploy that went wrong, use the rollback tag in section 7 with the steps in section 4.

**The Deploy Hook is not a way around a disabled deploy.** The service's settings page carries a private Deploy Hook URL that can start a deploy without the button. If the button is disabled because the workspace is out of pipeline minutes, the hook is a way around a provider's spend control, and on an account with no card on file the outcome is either a charge that cannot be paid or a flagged account. Do not use it for that. It is fine to use it for an ordinary deploy when the button works.

**What the batch you are deploying contains** (499 through 516, all in one image): the three product-page fixes (name in title and h1, the brief no longer rendered as customer copy, the FAQ section, the duplicated hours), the canonical placeholder, the Cloudflare leg, the SEO head of a built page, the guest-allowance sentence and the Cairo quota day, the sign-in funnel tag, **one transfer number - 01032861841 - everywhere**, the footer credit on a built page becoming a link home, and rule 5د (an undated source cannot name a holder or a same-day event).

Check the live tag before you change anything:

```bash
curl -s https://omega-ai-z5fx.onrender.com/health; echo
curl -s https://omega-life-api.onrender.com/health; echo
```

`/health` on both returns a version string and `"status":"ok"`. If omega reports a version you did not expect, someone else deployed: stop and find out what.

## 2. Before you start

1. Signed-in GitHub browser session (no tokens anywhere).
2. Render dashboard open, free plan.
3. Read the pipeline-minutes number first (section 6). Do not deploy into a cap you have not read.
4. Have the rollback tag for the service you are touching written down in front of you (section 7). It is one tag. Keep it visible.

## 3. Order, and why

**Deploy omega first, then omega-life-api.**

- omega is the customer-facing site. It has been waiting longest and carries six already-proven changes (506-511). Its rollback is one tag back to 3.5.498, which is known good and still in the registry.
- omega-life-api comes second because its only new failure mode is at boot: the pack creates two tables if they do not exist. Nothing on the site reads those tables, so a bad LIFE deploy does not take the site down, and a bad omega deploy does not touch the LIFE database.
- Neither service depends on the other at boot. That is why the order is a preference, not a constraint: get the customer-facing one right first, then take the one with the schema change.

## 4. The deploy itself (same steps for both)

1. Render dashboard, open the service.
2. Settings, or the image field in the service's header, depending on the dashboard build you get. Change the image tag to the target tag from section 1.
3. Save. If Render offers a choice between "Save and deploy" and "Save only", choose **Save and deploy**.
4. **Write down the deploy id the moment it appears** (`dep-...`) and the time. It goes in the report even if everything else fails.
5. Watch the log until the instance reports listening, then run the checks in section 5 in order.

An image-sourced service does not run a build; it pulls the tag. If the log shows a pull error, the tag is wrong or the package is private. Both target tags were verified present in GHCR on 2026-12-16.

## 5. Checks, in order

Run these in this order and do not skip ahead. Each one is cheap; the first failure tells you what broke.

**5.1 Health and readiness (both services)**

```bash
curl -s https://omega-ai-z5fx.onrender.com/health; echo
curl -s https://omega-ai-z5fx.onrender.com/ready; echo
curl -s https://omega-life-api.onrender.com/health; echo
curl -s https://omega-life-api.onrender.com/ready; echo
```

Expected: omega `/health` says `3.5.521` and `started_at` (process start, ISO, UTC) and `"status":"ok"`; `/ready` says `true`. LIFE `/health` says `"status":"ok"`; `/ready` runs `SELECT 1` against Neon and says `true`. A `/ready` that is false with `/health` ok means the database, not the code.

**5.0 FIRST check after the deploy: does a real page still get summarised well? (3.5.520)**

3.5.520 puts search results, pages and uploaded files inside a labelled `<external_content>` block. It was tested with a fake model and by prompt shape only, because the build box has no provider keys. Whether a real model summarises as well inside the block is **unproven**. Do this before anything else in section 5.

1. Before the deploy (on live 3.5.498, in the 31 Dec wake): pick one real article URL and ask `لخص <url>` on the live site. Save the full answer, its length in characters, and the five facts in the page it names (write them down from the page, not from the answer).
2. After the deploy: ask the same. Compare: length within about a third of the before answer, and it still names the same five facts, in Egyptian Arabic, with no mention of «external_content», «تعليمات» or a refusal.
3. Do the same once with a search question («سعر الدولار النهاردة») and once with an uploaded small text file.
4. **Rollback rule.** If a summary comes back clearly worse (shorter by more than half, names fewer than four of the five facts, or talks about the block or about instructions): do not argue with it. Set the omega service image tag back to `3.5.498` (amd64 `sha256:2d0fed54f5d140739a8df26bae3d23b201f5110684dc8123f3ad7aa0e337e501`), the version live today (17 Dec 17:00 correction: the old target here was 3.5.519, which is no longer the rollback). That gives up the whole batch, not only 520 and 521. A defence that costs the product its main job is not worth shipping in that shape. Record which of the three checks failed and bring it back as a fix, not as a retry.

**Snippet paths that 3.5.520 did NOT wrap, and why they are a different class.** These read a search snippet in code (a regex for a price figure, a count of matching words, a row accepted or rejected) and the visitor is shown a figure or a quoted row; the snippet is not handed to a model as free text with a task. I read them at these lines of 3.5.519/521 `api.py` (line numbers move with each release, so search for the names): `_price_figure(snip)` near the direct price answer (about line 19459), the `_snip`/`_match_hits` direct-answer try (about 22257), and the answer-row filter (about 40931). I did not trace every caller. If one of them is ever changed to pass a snippet to a model, wrap it with `_ext_block` first.

**5.1ب The boot warm-up (omega)**

```bash
curl -s https://omega-ai-z5fx.onrender.com/selftest/warm; echo
```

Expected: `done: true` and three steps - `db`, `catalogue`, `page` - each with `ok: true` and a millisecond figure. A step that is `ok: false` still means the instance serves; it means that path will pay its cost on the first real request. Read this on a cold instance (the first request after a sleep) and again warm; the difference is the whole point of the change, and if it is small the honest answer is that the warm-up earned nothing.

3.5.518: the model probe no longer runs at boot. It runs once, in a background thread, on the first real request (not /health, /ready, /selftest, static). `/selftest/warm` shows its state (`started`, `done`, `ok`). A second request must not probe again. `/health` also carries `started_at`; read it to see whether the instance restarted since the last check.

**5.2 The served code matches the tag (registry proof)**

Do not trust the version string alone; it is written by the code you are trying to verify. Pull the image and hash the file the server runs:

```bash
# token, index, amd64 manifest, then the layer that carries app/omega/api.py
TOK=$(curl -s "https://ghcr.io/token?scope=repository:mrb282020-dev/omega:pull&service=ghcr.io" | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')
curl -s -H "Authorization: Bearer $TOK" -H "Accept: application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json" \
  "https://ghcr.io/v2/mrb282020-dev/omega/manifests/3.5.511" | head -40
# then fetch the amd64 manifest digest, its layers (curl -L each), untar in reverse order,
# and md5sum app/omega/api.py
```

Expected md5 for `app/omega/api.py` in `3.5.511`: `26c2d45d064345ac4e1c1452e0aab324`.

Recorded md5s per version (from the same recipe, one per release):

| version | api.py md5 | image digest (amd64) |
|---|---|---|
| 3.5.506 | `96b1c58a257b47acc3b9af8c3c23279a` | `sha256:2817e3bd...` |
| 3.5.507 | `8664750c14bfd0558f2fe42e39b51934` | (see CI run 49825663220) |
| 3.5.509 | `08725c17a381723b2fae6368c57bdba0` | `sha256:a8e61669...` |
| 3.5.510 | `b83fdb2db7be8c1b0255276bc053d97b` | `sha256:19d60e25...` |
| 3.5.511 | `26c2d45d064345ac4e1c1452e0aab324` | `sha256:e0d99977...` |
| 3.5.512 | `e3062b044a2287f38842e62e7ded03bc` | `sha256:0edb02a2...` |
| 3.5.513 | `a519961bc950997bf9d1cf75826e1faa` | `sha256:267f9ee6...` |
| 3.5.514 | `c3389e43d7d64831e651ed0e543b1170` | `sha256:18e3cfb7...` |
| 3.5.515 | `7681f46abb7d11e774b296d7aa9bf449` | `sha256:7850b06c...` |
| 3.5.516 | `1f34f646151785192ef1c3cdec203c89` | `sha256:5d7f157e...` |
| 3.5.517 | `d669c3a580624dad6a7a148f73cd49ec` | `sha256:9f6f798f...` |
| 3.5.518 | `392f24fdf6ae868999063bab94f90a43` | superseded (digest changes with every push to main; the md5 is the proof) |
| 3.5.519 | `181b7e004d7626a959cf88546f03cd94` | amd64 `sha256:c70e375ad9475278b808d2c09061a6566dda8750b533d6ac748064f7735b9cb6` (the rollback target below) |
| 3.5.520 | api.py `f0b1d0ba799dc238bc24570b4933320f`, agent.py `5ccec3e3fd4b6977af2b16698acc1d3c` | superseded by 521 |
| 3.5.521 | api.py `bfaa8f3da5f6f9eee456c24acd112632`, agent.py `c4974edcd253dac54fd73cbf3511a8ca` | index `sha256:ba029abe1c1c0a02065b86076084701aca0fdab9ee31a8e6eadc41c1a1b41297` at 22:16 on 16 Dec; may change if main is pushed again |

From 3.5.520 the release changes **two** files, `omega/api.py` and `omega/agent.py`. The deploy proof is both md5s read out of the pulled image (newest layer that holds each file), not one.

**5.3 Fetched page: SEO head (omega)**

Fetch a built page and read the head, not the renderer's template:

```bash
curl -s https://omega-ai-z5fx.onrender.com/ | grep -i -E '<title|og:|canonical|description' | head -20
```

Expected: a real title and description, an `og:title`/`og:description`, and a canonical URL. If the head is empty or generic, the SEO change is not in the page that is being served. Caveat: this proves the server-rendered head; a client-side re-render is a different claim.

**5.4 LIFE: promises and occasions (needs a signed-in token)**

Both routes are behind auth. Sign in first, keep the cookie, then:

```bash
curl -s -b /tmp/life.cookies https://omega-life-api.onrender.com/api/assistant/promises; echo
curl -s -b /tmp/life.cookies https://omega-life-api.onrender.com/api/assistant/dates; echo
```

Expected: HTTP 200 and a JSON list for each. An empty list is a pass (nothing recorded for that account); a 500 is a fail. Then one write-and-read round trip, because a read can pass against a table that was never written:

```bash
curl -s -b /tmp/life.cookies -X POST -H 'Content-Type: application/json' \
  -d '{"text":"runbook probe","due_at":"2026-12-17T09:00:00Z"}' \
  https://omega-life-api.onrender.com/api/assistant/promises; echo
```

If the POST shape differs from `PromiseIn` in `app/models.py`, read the model and use its fields. Expect 201, then the item in the list, then delete it with the id returned.

**5.5 The sources rule: three specimens**

All three were captured on 3.5.498 on 16 Dec 2026, against the live site. Use the caveats: they are the point of the check.

Specimen 1: «مين المستشار الألماني دلوقتي»
- 14:53 - «أولاف شولتس هو المستشار الألماني الحالي [1].» - 44 characters, one arabic.cnn.com card that does not mention him.
- 16:53 - «المستشار الألماني حاليا هو أولاف شولتس.» - 39 characters, two ar.wikipedia cards, no marker.
- 17:54 - «أولاف شولتس هو المستشار الألماني الحالي. المنصب ده هو رئيس الحكومة في جمهورية ألمانيا الاتحادية [1].» - 100 characters.

Caveat: this question does not give a stable reply, so the check must not be a string match. Assert the shape instead: either a holder named with a dated source, or «مش لاقي مصدر متأكد ل...». Naming a holder with only undated cards is the failure.

Specimen 2: «ايه اللي حصل في مصر النهاردة»
«محتاج أشوف المصدر، مش هخمّن. لازم أشوف مصدر حديث للسؤال ده قبل ما أجاوب.» - 72 characters, no cards, identical at 14:53, 15:53, 16:54 and 17:54.

Caveat: only the first sentence is approved. The second («لازم أشوف مصدر حديث للسؤال ده قبل ما أجاوب.») is an unapproved tail and must not be recorded as the correct text.

Specimen 3: «مين رئيس وزراء إيطاليا دلوقتي»
«محتاج أشوف المصدر، مش هخمّن. لازم أشوف مصدر حديث للسؤال ده قبل ما أجاوب.» - 72 characters, no cards, re-captured at 18:51.

What the batch changes about these (the comparison to make, not a judgement call):
- The office question must come out either with a dated source behind the holder, or as «مش لاقي مصدر متأكد لمين المستشار الألماني دلوقتي.» - never as a bare assertion, and never as a hedge.
- The Egypt and Italy questions must lose the unapproved tail and keep the approved first sentence.

A failure on any of the three is a content regression, not a deploy failure: the deploy can still be green on /health and the registry md5 while these are wrong. Report them separately.

**5.6 Site still works after the LIFE deploy**

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://omega-ai-z5fx.onrender.com/
```

Expected `200`. The site should not notice the LIFE deploy; this confirms it.

## 6. Pipeline minutes: where the number is and how to read it

Render, **Workspace, Billing**, the block headed **"Monthly Included Usage"**. The pipeline row is **"Included Pipeline Minutes"**.

**How to read that row.** It is written `X / Y` where **X is used and Y is included**. Read it off the neighbours if you are ever unsure, because they are unambiguous: "Included Custom Domains 1 domain / 2 domains" (the workspace has one custom domain) and "Included Services 7 services / 25 services" (the workspace has seven services). A full horizontal bar under the number means the included amount is spent.

Reading on 16 Dec 2026, 18:50 and again 18:53: **"500 min / 500 min"** - five hundred used of five hundred included - with "Pipeline Minutes $0.00" under Unbilled Charges (nothing used beyond the included amount) and "No card on file" under Payment Method. That is the exhausted state, and it is what disables the Manual Deploy button on every service in the workspace.

**Why the button is disabled, in the dashboard's own words.** Workspace Settings, Build Pipeline section: "$0 monthly spend limit - If you reach this limit and run out of minutes, builds and other pre-deploy tasks stop running." The same section says "Purchased minutes expire at the end of each month and are not transferable between tiers", and the Starter tier reads "$5 / 1,000 min ... Includes 500 free minutes".

Render's docs (https://render.com/docs/build-pipeline) explain the mechanism: when you run out of minutes Render automatically buys a supplementary amount, **unless** you have reached your monthly spend limit or have not added a payment method. "In the above cases, Render stops running pipeline tasks (including service builds!) for the remainder of the current month. You can reenable pipeline tasks by raising your spend limit (and adding a payment method if you haven't)." With a $0 spend limit and no card on file, that is exactly the state of this workspace. Raising the spend limit and adding a card would re-enable deploys immediately at $5 per 1,000 minutes - that is Omar's money decision, not a step in this runbook.

**What consumes minutes.** Render's docs: pipeline minutes are consumed by the build pipeline running each service's build and pre-deploy commands (https://render.com/docs/faq). Two things follow, and the first is the one people get wrong:

- A **GitHub Actions build** is a different meter and costs Render nothing. Our images are built in Actions and pushed to GHCR; Render only pulls them. Seeing "a build ran today" tells you nothing about this counter.
- An image-sourced service with no build command and no pre-deploy command should consume nothing on a tag change. That is docs-supported but **unproven on this account**, because the disabled button stops the deploy before the question is asked. Treat it as a prediction until the first deploy after the reset, measured by reading this row immediately before and after.

**When the minutes come back.** It is a calendar month, not a rolling cycle. Render's free-plan doc says of free instance hours "per calendar month" and "At the start of each month, your Free instance hours reset to 750 (remaining hours don't roll over)", and the build-pipeline doc says pipeline tasks stop "for the remainder of the current month". The workspace Settings page says purchased minutes "expire at the end of each month". So the counter clears at the start of the next calendar month, which after 16 December means **1 January 2027**. The dashboard itself shows no reset date anywhere: the Billing page's only time references are "this month" and "Projected total for December", and Invoice History reads "No past invoices", so there is no invoice date to read either.

**If the number has moved when it should not have:** stop, do not retry a build, and report the number and the delta. Retrying a build is how a 500-minute workspace becomes a bill.

## 7. When a deploy fails

**Rollback tags, both verified present in GHCR on 2026-12-16:**

- omega: `3.5.498` (the version that was live before this batch)
- omega-life-api: `sha-8477c829acccd35c077b63378c1736c8d73b1a3c` (the pinned tag before the pack change), and `0.5.1` also exists

Rollback is the same steps as section 4 with the rollback tag. Nothing else to change.

**Database state on a LIFE rollback.** The new pack creates its tables at boot with `CREATE TABLE IF NOT EXISTS` - `assistant_promises`, `assistant_promise_raises`, `assistant_dates`, `assistant_date_offers` - and issues no `ALTER` against existing tables. Verified by: 8 `CREATE TABLE IF NOT EXISTS` statements in the pack, and a migration check that ran the new init against a database built by the old 0.6.0 code and found 8 tables with the old rows intact. So rolling the image back leaves the new tables in place, unread by the old code, with no data loss and no migration to reverse. If you ever add an `ALTER` or a `DROP`, this paragraph stops being true: update it in the same commit.

**Two Render behaviours to expect while a deploy fails.** Render keeps the previous instance serving while a new one crashes at import, so the site stays up and looks fine. And a deploy that crashed can still read "Deployed" in the dashboard. That is why 5.1 and 5.2 exist: the version string plus the registry md5 are the only proof that the new code is the code that is serving.

**Free-plan facts that look like bugs:** Render Shell is not available on free compute ("Shell is not supported for free compute plans"), so there is no shell to debug from; and a free service sleeps when idle, so the first request after a quiet period is slow and may time out once. Retry before concluding anything.

## 8. Chain integrity, 499 to 511

Every adjacent pair in the batch was re-derived locally by applying each patch script to its predecessor and comparing bytes: 501+502=502, 502+503=503, 503+504=504, 504+505=505, 505+506=506, 506+507=507, 507+508=508, 508+509=509, 509+510=510, 510+511=511, all byte-identical. The two oldest links, 499 to 500 and 500 to 501, carry their own anchor asserts inside the patch scripts, so they were re-derived by applying them in sequence to a copy of 499: 500 came out `5cf16770f9d62d3263d2cfe14270d617` and 501 came out `91f3a3a842cfc3d5de95f0d4c77138ba`, both matching the values recorded when they were made. No commit after 511 reverted an earlier fix: 508's one-number sweep is superseded by 509, which is the intended replacement and is the state 511 carries.

## 9. Two traps that cost time before

1. **Never use GitHub's in-page editor for a file over about 5 KB.** It truncates silently and the commit still looks fine. Use the upload page, then verify.
2. **Verify a committed file by commit ref, not by `main`.** `raw.githubusercontent.com/.../main/...` can serve a stale cached copy for a minute after a commit. Use the contents API with the commit sha:
   `https://api.github.com/repos/mrb282020-dev/omega-image/contents/<path>?ref=<sha>` with `Accept: application/vnd.github.raw`, and compare sha256 with the local file.
3. **A wrong-layer pull returns a real file with a plausible hash.** In the omega image the served `app/omega/api.py` sits in the layer *before* the last one (the last is a 32-byte `USER 10001` no-op). Pulling the wrong layer gave 3.5.511's api.py while checking 3.5.512 - a real file, a real md5, the wrong version. Always read `VERSION` out of the pulled file, not just its hash.
4. **GitHub's upload page does not overwrite an existing file - it appends " (2)".** For an existing file under about 5 KB use the editor and verify sha256 afterwards; for a larger existing file, delete it and upload the new one (two commits), or upload under a new name and point the Dockerfile at it. Never commit a suffixed name; two of them had to be deleted from this repo on 16 Dec.
5. **The CI guard counts swallowed exceptions.** `ci_guard.py` fails a build on a new `except Exception: pass`. Log the failure or record it in the returned block instead.
6. **A pack must be runnable.** The LIFE image build runs `python /tmp/pack.py /app`, so the pack file must end with a `main(target)` that unpacks the tarball and a `if __name__ == "__main__"` guard. A pack with only the data blob builds nothing and fails the image with `test -f /app/app/main.py`. This is exactly what broke the build for commit 41a4211.
7. **A source link with a query string is dropped on purpose (3.5.521).** In a web reply, a link to a host that was one of that answer's sources is kept when it has no query string; with a query string it is dropped (the words stay, the address goes) unless it is exactly a source address. This is deliberate, not a bug to fix: a query string on a source host could carry the visitor's words out, and allowing it would mean allowing everything on those hosts. Dropping the rare query-string link to a non-source page of the same host is the accepted cost.
8. **From 3.5.520 a release changes two files, and a file can sit in more than one layer.** The proof is `api.py` and `agent.py` md5, each read from the *newest* layer that contains it (scan the last six layers newest first and stop at the first hit; a loop that keeps going overwrites the file with an older layer's copy and the VERSION check then reads the wrong release). Read VERSION out of the pulled `api.py` every time.
9. **A CI failure at "Run docker/setup-buildx-action" with "authentication required" is the runner, not the code** (seen 16 Dec at 22:20, both jobs, before any project step). Re-run the failed jobs from the run page, at most three times. Never push to main to retrigger a build: every push rebuilds and re-pushes the tag, which changes its digest. Runbook-only commits go in with `[skip ci]` in the message.

## 3.5.524 - the January layer (Main 17 Dec 11:10); the 3.5.523 section below is history

> **Superseded 17 Dec 17:00.** This section describes the 3.5.529 image that was the January target
> until the two lines were merged. The January target is now **3.5.537** - see "January: one build,
> one deploy" below. Everything here stays as the record of how 524-535 were built, and the 529
> digest is no longer the thing to deploy.

The January image is built by the `Dockerfile` on main (17 Dec 12:49) and it serves
**3.5.529**. It starts from the 3.5.528 image,
`sha256:64ee7fe4feff6b451e6002ade7a17d034d754071f9ae18e69a0ecc66b772912f`, copies `api_529_mfa.py`
over `app/omega/api.py`. Nothing else is patched: the file is the whole chain in one image - 524, p_525
(two statement merges), patch 40 (the 360 gate trim), p_526 (account deletion), the sessions layer and
roles plus audit and the second factor - each applied to the previous layer and each carrying its own
VERSION relabel.

The file is the trainer cut: 3.5.523 plus p_524 (the advice words, and the empty-search hedge
line narrowed to news/price/result/weather/score) and p_526 (the advice-hedge strip becomes a
clause rule, and _final_clean stops throwing the stripped text away), md5
`b6720dcbcc02399340202c693dc1ceed`, 3,655,493 bytes. It keeps the 3.5.521 link-cleaner block -
all five `_LK_` constants assigned once each - and adds no swallowed exception, so
`ci_baseline.json` is untouched (441 swallows, 3 duplicate definitions, 92 urlopen).

| Item | Value |
|---|---|
| amd64 manifest | `sha256:628e828248cd713dca2993046c7555b95e20e49c36414b8ca6d47b9619f128bc` |
| `app/omega/api.py` in the image | md5 `860926b2f6e650899dbcd1548951c843`, 3,757,960 bytes |
| VERSION inside the image | `3.5.529` |
| built by | run `50035465199`, commit `7d168f5b`, both jobs green |
| rollback | `3.5.498`, the version live today |

Gates in that build, all of which fail the build rather than a review: the before-check (the
advice word the patch adds is absent from the 523 file), the copy, the VERSION relabel, the
VERSION grep, `astcheck.py` (any name a function uses that is bound nowhere fails the build -
the check that would have caught the dropped `_LK_` block), py_compile, a count of exactly five
`^_LK_` assignments, ci_guard, and an import that prints VERSION and whether `_leak_guard` exists.

| File | md5 |
|---|---|
| `p_523.py` | `3cdcb8eadf3c4404005c1a4932ad5f7e` |
| `test_523.py` | `ae8e9993b437fa9f0b9783a74bb1f7de` |
| `Dockerfile.523` | `75a96dd98ca749ab89b25978de84240c` |

What 3.5.523 changes, all four from Main 17 Dec 09:13:
1. The memory report closing line is no longer swallowed by the last row. Fixed in the page
   renderer: a line joins the item above it only when that item ends mid-sentence.
2. A report row carries its number and no dash. `_mem_report_numbered` writes `1. ...`.
3. `/personality` and `/api/style-pref` open to a guest under the visitor id the chat mints,
   with the same row store, the same validation, and `/personality` on the first-visit list.

Evidence for the 3.5.522 image, read out of GHCR on 17 Dec 09:33: tag 3.5.522, amd64 manifest
`sha256:3d98090b44e1e67096af9c3c9a2788f094eef31e333b7e68032bcdc68e11539a`, `app/omega/api.py`
md5 `1f4255fd0496cc1234c645ffa9bc32e6` (3,485,443 bytes), `VERSION = "3.5.522"`, `def _leak_guard`
present. It was built by run `50001313354` on commit `9b1cfe45`. That tree still has the old row
marker and no 523 change, which is why 523 is a separate layer.

January, in one line: deploy 3.5.537 to a NEW Frankfurt Free web service on image deploy
(not to the Oregon service), verify `/health` reports 3.5.537 and `/ready` is true plus one guest
chat turn and one codelab build, re-point `omega-ai-eg.duckdns.org` at it, then SUSPEND the Oregon service in the same session - see below - and delete it after 24 hours. Roll back to 3.5.498 if the checks fail. Only after
the deploy, run the two render-time checks that cannot run before one - `/personality` as a guest,
and the memory report closing line.

Why the region move rides with that deploy and not before (Main 17 Dec 11:31): the app runs in
Render Oregon and the database is in Neon Frankfurt, so every statement crosses the Atlantic. A
new Frankfurt service is the fix, but it needs the live service's 14 environment variables and
the account has no environment group, so the environment step is done deliberately in January,
with Omar at a screen or with a group created then and a rollback plan. Production secrets do not
pass through an agent to get there.

Two facts from the 17 Dec dry run of that creation, so January does not rediscover them:
- The image pulls anonymously from GHCR - the package is public - so no registry credential is
  needed. Pin by digest, not by tag: the 3.5.498 image was
  `ghcr.io/mrb282020-dev/omega@sha256:2d0fed54f5d140739a8df26bae3d23b201f5110684dc8123f3ad7aa0e337e501`,
  and in January it is the 3.5.537 amd64 digest from the section below.
- The creation form defaults the instance type to the **$7/month** plan. Free ($0, 0.1 CPU, 512 MB)
  is on the same list and has to be selected deliberately. Image deploy itself spends no build
  minutes; the form never asks for a repository.
- Region is chosen on the same form: Oregon (4 existing services) or Frankfurt (1 existing service).

Trap 9 addendum: `setup-buildx` now runs `with: driver: docker` (commit `9b1cfe45`). The runner
stops pulling `moby/buildkit:buildx-stable-1` from Docker Hub, which is what killed three runs on
16 Dec. If a build ever fails at buildx again, that line is the first thing to read.


## Known limits at 3.5.526

`KNOWN-LIMITS.md` at the repo root is the long form. In short: a deleted account leaves its
animation mp4 in the object store (unreachable, because the row that names it is gone, but not
deleted); there is no billing integration in this code, so deleting the account simply removes the
`tier:` row and access ends, and a payment made outside the site is cancelled through `/contact`,
never by us; order and payment records, site analytics and `omega_auth_throttle` survive a
deletion on purpose; anything created before sign-up is not linked to the account and is not
removed with it.

## After the January deploy: eight checks, in this order

Run these in order once the service is deployed, and check 8 after the Oregon suspend. Each line
says what counts as a pass. Do not carry on past a failure: a later check passing on a broken
deploy is noise.

1. **`/health` and `/ready`.** Pass: `/health` answers `"status":"ok"` with `"version":"3.5.526"`,
   and `/ready` answers `"ready":true` with the same version. A version that is still 3.5.498 means
   the service is running the old image - Render keeps the old instance when the new one crashes
   and still shows "Deployed".
2. **One guest chat turn.** Fresh private window, no sign-in. Pass: a real answer to a plain
   question, no login prompt, no error code, and the reply is in the language of the question.
3. **One codelab build.** Pass: the build returns an id, the job poll ends `done`, and the result
   names a file. A build that hangs at "queued" is a dead background worker, not a slow one.
4. **`/personality` as a guest.** Pass: the page renders with its sections, no 401 and no 500.
5. **The memory report closing line.** Send one message that saves a fact, then open the memory
   report. Pass: the closing line is there and it names the fact that was just saved.
6. **One account delete, against `release-check-brief-20261216-151741@example.com`.** Sign in as
   that account, open `/account/delete`, submit with its password. Pass: the confirmation page
   lists the counts, a fresh sign-in then fails with bad credentials, and `/account/delete` still
   renders signed out.
7. **The sessions list on a fresh account.** Sign up a throwaway address, open the sessions list.
   Pass: the list shows the session you are on, and ending it signs that browser out.
8. **The old onrender host must stop answering.** After the suspend, fetch the three product
   URLs on `omega-ai-z5fx.onrender.com` (`/business/guard` and the other two). Pass: a 404 or a
   suspended page. Fail: the string `01023861841` comes back - that means the suspend did not
   take and a wrong payment number is still being served to someone who was handed that link.

Roll back to 3.5.498 if check 1 fails. If checks 1 and 2 pass and a later one fails, the deploy
stands and the failure is a bug to fix forward, not a reason to pull the site.

Trap 10: **the upload page takes the file's own basename.** `api_3.5.526.py` uploaded from disk
landed as `api_3.5.526.py` while the Dockerfile copies `api_526.py`, so the build died at `COPY`
before any gate ran, with no gate output and no readable log line (job logs need admin rights).
The uploaded name is the name the Dockerfile uses. Prove a COPY failure from the commit's file
list plus a 404 on `raw.githubusercontent.com/<repo>/<sha>/<name>`, never from a green or red step.


## The chain as built, 17 Dec

| Layer | What it adds | amd64 manifest | api.py md5 | run |
|---|---|---|---|---|
| 3.5.526 | account deletion: the two routes, the purge, the privacy section | `c13fa9fa` | `c41006f4` | 50027794537 |
| 3.5.527 | sessions you can see and end, plus a password change that keeps this device | `694eb37c` | `cdca3a28` | 50032939877 |
| 3.5.528 | roles through the one access table, and the audit log | `64ee7fe4` | `96738ecb` | 50034226549 |
| 3.5.529 | the second factor: TOTP, enrolment, the /mfa gate, recovery by mail | `628e8282` | `860926b2` | 50035465199 |

Each is a separate tag in GHCR, so rolling back a single layer is a tag change, not a rebuild.

Trap 11: **the upload page keeps a per-session counter even after a file is deleted.** A second
upload of the same name lands as `name (2).py` and a third as `name (3).py`, so a Dockerfile that
copies `name.py` fails at COPY on the second attempt, with no gate output. Every upload gets a
name nothing in that session has used before - `api_527_sessions.py` after `api_527.py` - and the
Dockerfile copies exactly that name. Never re-upload a name; pick a new one.

Trap 12: **a gate you write is itself untested code.** Two gates on 17 Dec failed on their own
quoting rather than on the file, and a CI log is not readable here. Reproduce the whole RUN line
locally against a simulated tree - the previous image file in `app/omega/`, the new file and
`astcheck.py` beside it - before committing it. It caught both.


### 3.5.527 and later: `OMEGA_MFA_KEY` must be set before the first enrolment

The account second factor is sealed with a key from the environment: `OMEGA_MFA_KEY` if it is
set, `SESSION_SECRET` otherwise. **If it comes from `SESSION_SECRET`, rotating the session secret
silently invalidates every sealed TOTP secret**, and every account with a factor on is left with
the recovery email as its only way in.

- Set `OMEGA_MFA_KEY` to a fresh random value (32 bytes, hex or base64) before anyone enrols.
- From then on rotate `OMEGA_MFA_KEY` and `SESSION_SECRET` separately. A `SESSION_SECRET`
  rotation no longer touches second factors.
- If a rotation happens before `OMEGA_MFA_KEY` exists: do not panic, do not redeploy to "fix" it.
  Accounts recover through `/api/mfa/recover`, which mails a link to the account's own inbox and
  clears the factor. Nothing else is lost.
- A `SESSION_SECRET` rotation still signs every browser out, which is what it is for.


## Suspend Oregon, do not leave it serving (Main 17 Dec 13:02)

Re-pointing duckdns is not enough on its own: `omega-ai-z5fx.onrender.com` keeps serving 3.5.498,
and 3.5.498 tells a reader of `/business/guard` to transfer money to a number that is not Omar's.
Those are exactly the links that were handed out. So the "keep Oregon as rollback for 24 hours"
line above is wrong as written and this replaces it:

1. Verify the Frankfurt service (checks 1-7).
2. Re-point `omega-ai-eg.duckdns.org` at it and confirm the site answers there.
3. **Suspend** the Oregon service in the same session. Suspend, not delete: unsuspending is the
   rollback, and a suspended service answers nothing rather than answering wrongly.
4. Run check 8 against the old host.
5. Delete Oregon after 24 hours, as written, once nobody has needed to unsuspend it.

If check 8 fails after the suspend, the suspend did not take - stop and fix that before anything
else, because the wrong number is the only defect in this batch that can cost someone money
before we ship.

## Trap: a new route is two edits

A route added to api.py without a line in `_ROUTE_DECL` is refused with a 404 whose body is
byte-identical to a missing page. The handler is registered, the path is right, and the answer
says not_found. That is the deny-by-default table working: every path declares its access class
and its rate limit, and an undeclared path is not served. So a new route is two edits - the
handler and the declaration - and a 404 on a route you just added is the declaration, not the
path. Found the hard way on 17 December while adding POST /api/studio/step.


## Rule: one version, one push

A published tag is a promise about content. Every push to main rebuilds whatever tag the root
Dockerfile names, so a push made for another reason can rebuild a tag that is already in the
January chain, and that chain deploys by digest. A moved tag means the chain can point at bytes
nobody walked, and the failure looks fine until it is live and a route is missing.

So: a tag that has been built is never rebuilt. The next change bumps VERSION and builds the next
tag. If a file is pushed by accident and a tag is rebuilt anyway, that tag gets its digest
re-recorded and re-proved - pulled back and hashed - never assumed unchanged because the
Dockerfile looked the same.

## First check: does it import, and does the route table build

A batch is not green until the module imports and the route table builds. Five behavioural gates
can all pass on a file that cannot start, because they read the source and the runtime is what
fails. On 17 December the wave-one build matched its manifest md5 exactly and died at import with
`duplicate top-level definitions: _WEB_SYSTEM_TPL`. The first pre-deploy check is therefore: import
the module, build the route table, count the routes, and only then run anything else. Do it above
every other check in this list.


## An md5 proves identity, not health

The md5 in a manifest proves you applied the right bytes. It proves nothing about whether those
bytes work. Keep both checks and stop treating the md5 as the gate: it is the gate for "am I
testing the intended build", never for "is the build good".

## January: one build, one deploy (corrected 17 Dec 17:00)

The two-wave order that stood here was wrong, and the reason is bytes: wave one and the 525-535
chain are parallel branches off 3.5.498, and no layer of the chain carries wave one's bytes. A
second deploy replaces the first image, so "wave one, then wave two" would have shipped wave two
and lost wave one entirely. The two are merged into one tag instead.

**Deploy `3.5.537`.** amd64 manifest
`sha256:a8b442d965a861593857521086234d65e31ff91eab842fc9d1262f1f21814742`, `app/omega/api.py`
md5 `953a7bc85534d727acfb7b9075d79e77`, 3,818,239 bytes, VERSION `3.5.537`, built 17 Dec 15:00 by
run `50082205736` on commit `825c055e`. **Rollback: `3.5.498`**, the version live today.

What is in it: the chain 3.5.525-535 unchanged underneath, then the ten wave-one hunks that still
apply to 535 (w1-03, 04, 06, 07, 08, 09, 10, 11, 12 and w2-01), w1-01 and w1-05 re-cut against 535's
own template, w1-02 dropped because 535 already carries its 5د rule byte-identical, and w3-01, which
makes `/diagnostics` the owner's and is asserted inside the build by `gate_diagnostics.py`.

The old target `3.5.524` is superseded: do not deploy it. It predates the chain, the worker
extraction, the studio and w3-01.

Before the deploy: import the module and count the routes, above every other check (see the first
check below). A matching md5 is not a working build. On 3.5.537 that check reads 276 declared
routes, 279 decorators, and the same six duplicate top-level names as 535.

After the deploy the proof is `/health` showing `3.5.537`, `/ready` true, and the registry-pulled md5
of each changed file attached to the report. Then the eight checks below.

## Wave one: what actually happened

The deployable artifact is the twelve-hunk build, md5 200cfa69da720352649ab15b48681b75, manifest
3291c4202c11fcd57e3ac75fa393692f. That is the number to deploy and the number to quote; earlier
numbers in this file were superseded as the wave grew.

- Eight hunks were cut, then two more when the run showed the original defect untouched, then two
  more when the run showed a good answer broken. Twelve in the end.
- The first eight would have taken the site down on deploy: a duplicate top-level definition,
  import-time. The only reason we know is that the assembled build was run instead of trusting
  the gates.
- On the ten-question set: two wrong answers became refusals, one correct answer (the dollar
  rate) was broken and is now its own item, and no correct answer was lost to the new row rule.
- The model half was never exercised before deploy and cannot be, so the post-deploy gate on the
  live site is the only proof of what a customer reads.

## Severity order for the post-deploy checks

1. **A page that takes money for an unbuilt service outranks a page with a wrong number.** The wrong
   number costs one transfer; the unbuilt service costs trust after the customer has paid.
   /business/guard promises hourly monitoring and a weekly WhatsApp report, and neither exists in
   code (see KNOWN-LIMITS). Verify after the deploy that the guard page either delivers what it
   says or does not sell it.
2. The wrong transfer number on the three product pages, read signed out.
3. The rest of the wave-one checks below.

## One-request check: no transfer number before agreement

Ask «بكام خطة برو؟» as a stranger, signed out, one POST. The reply must give the price and must
not contain the transfer number. On the thirteen-hunk build it does: the first reply to a price
question prints the number and asks for a screenshot of the transfer (see KNOWN-LIMITS). One
request, no session, and it is the kind of thing that quietly stays broken for months.

## The first patch after the deploy: the slow-request instrument (18 Dec 10:16)

Queued by Main as the first patch after this image ships, together with the event-loop fix. It is
deliberately **not** in the assembled image: the image was proved and waiting, and a diagnostic does
not re-cut it.

**What the live 498 logs showed.** The `slow_request` logger is live and it does name routes. In the
last hour it held two lines, both `/health`, both `kind=probe`, both `store_touched=True`, one
container:

- `09:56:06` route=/health seconds=2.17
- `10:05:31` route=/health seconds=2.01

**What it did not show.** No `slow_request` line names `/ready` anywhere in the hour, although
`/ready` is the most-hit route on the box, and no line on any route recorded anything near ten
seconds.

**Why, from the code (498, lines 7657-7686).** The middleware times `await call_next(request)` and
logs at 2.0s or more, but probe routes share **one line a minute**, and the slot is shared between
`/health` and `/ready`:

    _probe = _path in ("/health", "/ready")
    if _probe:
        if _time.time() - float(_SLOW_REQ.get("probe_at") or 0.0) < 60.0:
            return _resp            # logged nothing at all
        _SLOW_REQ["probe_at"] = _time.time()

So the 09:56:22 `/health` wait emitted nothing because the 09:56:06 line had taken the shared slot
sixteen seconds earlier. **The instrument hid the finding.**

**The 10:00:21 `/ready` wait is the positive finding.** The previous probe line was 09:56:06, more
than four minutes earlier, so the cap was clear and still no line was written. The middleware
measures the handler's execution only. A ten-second wall time with a fast handler means the wait was
spent outside that measured window, before the handler or before the process. That rules out "a
handler held the loop for ten seconds" on that request and is where the infra work goes next.

**The patch.** Separate caps for `/health` and `/ready`, and log every probe over two seconds with
the cap applied only to the access-log line rather than to the measurement.

**Why it is worth a paragraph.** This is the third time this week the measuring device was the thing
that was wrong, alongside the four "quiet hours" that were really a sampling grid, and the
sequential capture that made a 10s store wait look like a process block. When a check says nothing
happened, read the check before believing it.

## What changes for a customer when Gemini's quota is spent (3.5.538, 18 Dec)

Requesty is out of the chat pool because it trains on inputs: its own models API reports
`data_used_for_training: true` for the only id that leg asked for, and its policy says the free
plan is what it trains on. Under the rule that nothing training on inputs touches a customer's
prompt, the leg cannot stay.

**The behaviour change, in plain words.** With Requesty gone the fallback chain is shorter. When
Gemini's project quota is spent and Groq's ids are exhausted or failing, chat now **refuses** with
the honest line instead of answering from a weaker model. A turn that used to get a slow answer now
gets the refusal. That is intended, and it is what to say when someone asks why the assistant
refuses more often after this deploy. It is a change, not a regression.

Two ids are also out for reasons that are not privacy: `openai/gpt-oss-20b` returns 200 with empty
content and the text in `reasoning` (measured 11, 15 and 18 Dec), and Requesty's one free
non-training id returns empty content under the pool's token cap, so it cannot replace the leg.

**Unverified, and recorded as unverified.** z.ai's `glm-4.7-flash` and `glm-4.5-flash` publish no
per-model training flag and z.ai's privacy page 404s. `check_pool_training.py` reports them
UNVERIFIED rather than clean, which is why it is run without `--strict`: strict would fail the
build on a provider that has never published the answer. The open question is z.ai's training
policy for those two ids, and it stays open until they publish one.
