# SECURITY — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.633, generated on top of commit `6c20558`, 2026-12-20 12:31.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

The posture as it stands at live `3.5.563` (`main` `f3fa770`), what was measured, and what remains
open. Most probes below were taken on 3.5.562 at 11:26 EET; 3.5.563 deployed at 11:29 and changed
two lines of gate logic, not the posture. Measured 19 Dec 2026 11:26 EET from outside the service; code references are to
`app/omega/api.py` unless stated.

## 1. The one gate every request passes

`_security_middleware` (`api.py:1303`) runs in this order:

1. **Two runner callbacks bypass the session gate** — `/api/codelab/actions/callback` and
   `/api/animation/deliver`. They cannot carry a session (they run on a GitHub VM); their authority
   is a per-job HMAC the route checks against the store. This is the only bypass in the chain.
2. **Rate limit** (`_rl_check`) before anything spends money.
3. **Body cap** — declared `Content-Length` and bytes actually read, 2 MB general / 24 MB upload
   (`_BODY_MAX_BYTES` 1168, `_BODY_MAX_UPLOAD` 1169), enforced while reading, so a chunked request
   with no `Content-Length` is caught (3.5.460).
4. **The route table.** `_route_declaration(method, path)` looks the path up in `_ROUTE_DECL`
   (276 rows). **No row → 404.** Templates match segment by segment; HEAD inherits GET; OPTIONS on a
   served path is answered as public with no limit.
5. **Per-route limit**, keyed on the visitor identity (D-003), 429 with `retry-after`.
6. **Login gate** for `session` and `owner` classes: no auth config → **503, never "let everyone
   in"** (3.4.384 changed this from a silent fail-open); no session → 302 to `/login` for pages,
   401 for `/api/`.
7. **Email-verification gate**, only when `OMEGA_AUTH_REQUIRE_VERIFY` is on.
8. **The `/selftest` tree gate** (below).
9. Response headers, `no-store` on HTML carrying a session cookie, a year of immutable caching on
   static assets, and the app's own `server`/`x-powered-by` removed.

A gate that raises is a closed gate: the harness check sits outside the `try` that computes its
answer (3.5.551, 3.5.563).

## 2. Access classes

| class | count | what it means |
|---|---|---|
| `public` | 164 | served to anyone, each with its own limit (204 of 276 routes carry a non-zero limit) |
| `session` | 106 | needs a signed-in session |
| `owner` | 6 | `/owner`, `/owner/sub`, `/owner/support`, `/diagnostics`, `/api/admin/role`, `/api/admin/audit` |

Roles are a separate axis: `user < subscriber < admin < owner` in `omega_roles`, read through a
30-second cache, and a store that cannot answer **denies** (`_RoleUnavailable`).

## 3. The self-test tree — the most sensitive surface

59 routes under `/selftest`, **11 of them non-GET**, behind them a plan onto an account, a file into
the repository, a GitHub token into the store, an uploaded file, a stored photo, a fetched page, a
site link, speech in and out, the test account and the grandfather flag.

| right | credential |
|---|---|
| read (`GET`) | the owner session, **or** the per-boot harness key in `x-omega-harness` |
| write (any non-GET) | the owner session, **or** `Authorization: Bearer $OMEGA_ADMIN_KEY` |
| nothing else | the chat "probe key" opens nothing here since 3.5.561 |

- The harness key is 16 random bytes per boot (`secrets.token_hex(16)`, `api.py:3517`) and is never
  logged — a log stream readable in the Render dashboard would otherwise be the credential.
- Comparison is on bytes with `secrets.compare_digest`; a non-ASCII header returns False instead of
  raising (3.5.551).
- `_admin_ok` (`api.py:3558`) fails closed when `OMEGA_ADMIN_KEY` is unset or empty. The old
  probe-key fallback and the "short key" heuristic are gone.
- The rule is the method, not a path list (D-007), so a route added tomorrow is closed.

**Was a gap, closed:** on 3.5.562 the admin key could not reach a write route at all — the
middleware asked only `_harness_ok` before the write check. 3.5.563 asks `_admin_ok` for a non-GET
first, outside the try, so a raise can only close the gate.

**The proof, run on production 19 Dec 11:22 EET, 3.5.563** — with `OMEGA_ADMIN_KEY` set on the
service, four requests, four values:

| request | answer | what it proves |
|---|---|---|
| `POST /selftest/gh-token` with the admin key | **422** `{"ok":false,"error":"bad_token"}` | the middleware let the request reach the route; the route's own validation refused the payload |
| `POST /selftest/gh-put` with the admin key | **422** `{"ok":false,"error":"bad_path"}` | same, on a second write route |
| either route with no credential, or a wrong bearer | **404** | the gate answers before the route does |
| `GET /selftest/keys` with the admin key | **404** | the key is a write credential, not a read one |

The distinction is the whole point: a 404 is the gate refusing and says nothing about the credential,
while a 422 from the handler is the credential having been accepted and the payload being wrong. A
test that only sees 404 has not tested the key. K-006 is closed on that evidence.

## 4. Secrets

- **In the environment, never in the tree.** `README.md` lists the configuration *names*; no value
  is in the repository. Measured: a pattern scan of `app/` for `sk-…`, `ghp_…`, `AKIA…`, `AIza…`
  and private-key blocks returned **0 files**; the only matches are LeakWatch's own detector
  queries (`app/omega/lw/leakwatch.py:805-806`).
- **Key rotation is a trap if done in the wrong order.** `OMEGA_MFA_KEY` seals TOTP secrets; with it
  unset, `SESSION_SECRET` does. Set `OMEGA_MFA_KEY` before the first enrolment and rotate the two
  separately (K-005).
- **The chat probe key is a shared value.** It authenticates a model call and is treated as such; it
  is not an admin credential and no longer opens the harness tree.
- **The GitHub token path** (`/selftest/gh-token`, `/selftest/gh-put`) exists to put a token into the
  store, and is why write access to this tree was separated from read access in 3.5.561.

## 5. Transport and browser (measured live)

```
content-security-policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'
  https://accounts.google.com https://apis.google.com; style-src 'self' 'unsafe-inline'
  https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:;
  img-src 'self' data: blob: https:; media-src 'self' blob:; connect-src 'self'
  https://accounts.google.com; frame-src https://accounts.google.com; object-src 'none';
  base-uri 'self'; form-action 'self'; frame-ancestors 'self'
strict-transport-security: max-age=31536000; includeSubDomains
x-content-type-options: nosniff        x-frame-options: SAMEORIGIN
referrer-policy: strict-origin-when-cross-origin
permissions-policy: camera=(), geolocation=(), payment=(), microphone=(self)
cross-origin-opener-policy: same-origin-allow-popups
```

Two honest caveats a reader must not skip:

- `script-src` carries `'unsafe-inline'` and `'unsafe-eval'`. That is a real weakening, forced by the
  application's own inline script and the Google sign-in client. It is not equivalent to no CSP
  (`object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'self'` still bind), but an injected
  inline script would run.
- `img-src … https:` allows any HTTPS image host, which is deliberate for model-generated images and
  client photos, and means an image URL is not a restricted channel.

The `server` header the app would volunteer is deleted; `server: cloudflare` and
`x-render-origin-server: Render` are added by the edge and cannot be removed from the app.

## 6. Input handling

- **SSRF guard** (`app/omega/web.py`): only `http`/`https`, the hostname is resolved and every
  resolved address is rejected if private, loopback, link-local, reserved, multicast or unspecified;
  redirects are followed manually, up to four hops, re-checking each target; the body is capped at
  1 MB and `follow_redirects=False` is set so a redirect cannot escape the check.
- **Uploads**: the 24 MB cap on the upload paths, enforced during the read; the store photo path
  carries a per-key credential and answers 403 without it.
- **JSON and form bodies**: bounded by the same cap; handlers validate before use.

## 7. Abuse and cost

- Per-route per-identity limits (204 routes), a coarse per-address ceiling (300/min) and a cap on
  how many identities one address may mint (60/min).
- Per-tool daily caps per identity (`api.py:3599`): jobs 50, agent 10, secret 20, google 60,
  browser 20, code runner 20; a 200/day client ceiling (`api.py:3615`) and a higher owner allowance.
- A per-tool kill switch in the store (`/api/tools/kill`), so abuse can be stopped without a deploy.
- Guest turns are counted per visitor cookie, never per address.

## 8. Money and irreversible actions

- `app/omega/approvals.py` holds the approval gate: `SENSITIVE_ACTIONS` (run_command,
  publish_project, send_external_message, delete_persistent_data, spend_over_budget,
  change_security_policy), decided only by an admin, with a fingerprint that binds the decision to
  the user and the task (3.5.460 — it used to be reusable across users) and a 30-minute TTL.
- There is **no payment integration** in this code. A plan is a `tier:` row the owner sets. A page
  may not imply the site can cancel or refund a payment it never took (`KNOWN-LIMITS.md`).

## 9. Privacy

- Minimum collection: an email, a password hash, a visitor id, message content, and whatever a
  person uploads. Addresses in the audit log are a salted short hash (`_audit_addr_hash`).
- Deletion removes the account and its rows; it does not remove the animation object (K-013), and
  order/payment records, site analytics and the auth-throttle table survive on purpose. The privacy
  page says all of this, in both languages, and is public.
- Anything created before sign-up lives under the old anonymous id and is not linked to the account.

## 10. What has not been done

- **No penetration test**, internal or external, and no bug-bounty run.
- **No dependency CVE scan in CI** (K-019).
- **No cross-account isolation test** in the suite; the store and KB isolation are asserted in
  comments and were checked by hand on 12 December.
- **No WAF rules of our own** beyond Cloudflare's defaults.
- **`/v1/*` has no documented credential** (K-014) — seven routes marked `public` whose
  authentication is not written anywhere.
- **59 routes hang off one gate function** (K-022); it has been bypassed three times, each time by a
  different mistake, and is fail-closed today.

## 11. How to test the gate yourself

From outside, with no credential — all four must refuse:

```sh
curl -s -o /dev/null -w '%{http_code}\n' https://omega-ai-z5fx.onrender.com/selftest/keys      # 404
curl -s -o /dev/null -w '%{http_code}\n' https://omega-ai-z5fx.onrender.com/openapi.json       # 404
curl -s -o /dev/null -w '%{http_code}\n' https://omega-ai-z5fx.onrender.com/vault              # 302
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://omega-ai-z5fx.onrender.com/selftest/tier  # 404
```

Measured today: the first three returned 404 / 404 / 302. The fourth was not sent — a POST that
writes a plan is not something to fire at production to see what happens; it belongs in the
post-deploy checks with the admin key present.

## 12. Security changes, 19 December

| version | change | why it mattered |
|---|---|---|
| 3.5.551 | harness key compared as bytes; the gate moved outside the try; `_admin_ok` for destructive routes; CSP on public pages | a non-ASCII header opened the whole tree with no credential |
| 3.5.561 | the probe key no longer opens `/selftest`; `_admin_ok` fails closed; the rule is the method, not a path list; `verify.yml` refuses a comment under a `tags:` block | one shared chat credential could install a GitHub token |
| 3.5.562 | endpoint proof of the split: no credential → 404, admin key → the route's own 422, GET stays closed, malformed bearer neither raises nor passes | the proof moved from "the function returns False" to "the endpoint refuses" |
| 3.5.563 | the admin key reaches a write route; the OR sits outside the try | closes the gap 562 created |
| 3.5.564 | no security change; `docs/SECURITY.md` records the production 422/422/404/404 proof above | a security claim that only lived in a chat report |

## The deploy key

The only write route to the repository is a deploy key on this machine. A fine-grained token
with Contents read cannot push: over HTTPS it returns `403` / `Permission ... denied`, measured
on 2026-12-20, so the key is not a convenience to be replaced later, it is the deploy path.

What follows, as a rule and not a habit:

- the private key never appears in the repository, a log, a build artifact, or a chat message;
- it is passed to git by path, never on a command line that can be echoed;
- if it ever does appear anywhere, it is rotated the same day and the owner is told in one line.

