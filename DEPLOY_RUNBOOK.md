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
| Live tag today | `3.5.498` (deploy `dep-dch8bgbl550s739d806g`) | `sha-8477c829acccd35c077b63378c1736c8d73b1a3c` |
| Target tag | `3.5.511` | `sha-6ecb71ed9947d5accb467e4d4e695268a45c7247` |
| Health path | `/health`, `/ready` | `/health`, `/ready` |
| Auto-deploy on push | off (image-sourced, tag change only) | off |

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

Expected: omega `/health` says `3.5.511` and `"status":"ok"`; `/ready` says `true`. LIFE `/health` says `"status":"ok"`; `/ready` runs `SELECT 1` against Neon and says `true`. A `/ready` that is false with `/health` ok means the database, not the code.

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

**5.5 The sources rule: two specimens**

Ask the assistant two questions and check that each answer says where it got the answer:

- one answerable only from the user's own memory (something they told the assistant before);
- one answerable only from the web (something current, such as today's price or a schedule).

Expected: the first names the memory it used, the second names its web source. An answer that states facts with no provenance fails the check even if the fact is right.

**5.6 Site still works after the LIFE deploy**

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://omega-ai-z5fx.onrender.com/
```

Expected `200`. The site should not notice the LIFE deploy; this confirms it.

## 6. Pipeline minutes: where the number is and what to do

- Read it at Render, **Workspace, Billing, Pipeline minutes**. It shows used and included for the month.
- Free plan includes 500 pipeline minutes a month. Render's docs: pipeline minutes are consumed by build and pre-deploy commands ("Render's build pipeline is responsible for building your project before it's deployed. This includes running each service's build and pre-deploy commands." - https://render.com/docs/faq).
- An image pull is not a build command. Pulling an already-built image should not consume pipeline minutes; that is docs-supported but **unproven on this account** until the first deploy after the reset. Treat it as a prediction and check the counter immediately before and after the first deploy.
- The counter was at 500/500 in December 2026, and the dashboard says purchased minutes expire at the end of each month. Expect the allowance to reset around the 1st of January (inference from that wording, not a quoted policy).
- If the number has moved when you look: stop, do not retry a build, and report the number and the delta. Retrying a build is how a 500-minute workspace becomes a 700-minute bill.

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
3. **A pack must be runnable.** The LIFE image build runs `python /tmp/pack.py /app`, so the pack file must end with a `main(target)` that unpacks the tarball and a `if __name__ == "__main__"` guard. A pack with only the data blob builds nothing and fails the image with `test -f /app/app/main.py`. This is exactly what broke the build for commit 41a4211.
