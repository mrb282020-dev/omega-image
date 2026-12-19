# Known limits at 3.5.528

Recorded so a deletion request or an audit question does not turn them into an argument later.

## Account deletion

- A deleted account leaves its animation mp4 in the object store. The row that names the file
  goes with the account, so the file becomes unreachable, but this process cannot delete the
  object itself.
- There is no billing integration in this code. A plan is a `tier:` row the owner sets, and
  deleting the account removes it, so access ends there. If a person pays any other way -
  a transfer, or a card held outside the site - that arrangement lives outside this code, and
  the delete pages and the privacy page send them to /contact to cancel it. No page may imply
  the site can cancel a payment it never took.
- Order and payment records, site analytics and `omega_auth_throttle` survive a deletion on
  purpose. Both delete pages and the privacy page say so.
- Anything created before a person signed up lives under their old anonymous id and is not
  linked to the account, so it is not removed with it. The privacy page says that too.
- Sessions are covered without touching the delete code: the purge calls `delete_user` last, and
  that store method already removes `omega_auth_sessions` rows for the uid. Do not add a second
  delete for them; one delete, one owner.

## Audit log (3.5.528)

- **The chain head is per process.** Two instances of the app would each keep their own head and
  would report false breaks against each other. That is fine while there is exactly one Frankfurt
  instance and Oregon is stopped, but the 24-hour rollback window is precisely the moment someone
  might run both. Do not run two instances against one audit table for longer than it takes to
  prove the new one, and if both must run, say in the report that the audit view is not
  trustworthy for that window.
- **Queued audit rows are lost if the process dies.** Rows are batched before the write. A lost
  audit row is not a crash; it is a gap in a record we are claiming is complete, and it must be
  described that way rather than as a dropped request. If completeness ever has to be guaranteed,
  the fix is to write the row before the action it records, not after.

## MFA, from 3.5.529 (Main 17 Dec 12:42)

- With a factor on, every page except the challenge redirects to `/mfa`, and every `/api/`
  route answers 403 until the factor is satisfied. A script, monitor or smoke test that signs in
  as an MFA account will therefore fail in a way that looks exactly like an outage. The seven
  post-deploy checks are unaffected because they are guest or owner-manual, but read this line
  before debugging one of them as a dead service.
- The TOTP secret is sealed with `OMEGA_MFA_KEY` when set and `SESSION_SECRET` otherwise. Rotating
  `SESSION_SECRET` while accounts have a factor on makes every sealed secret unreadable, and those
  accounts are left with the recovery email as their only way in. Set `OMEGA_MFA_KEY` explicitly
  before the first enrolment and rotate the two separately. The recovery route `/api/mfa/recover`
  clears the factor from the account's own inbox, so a rotation before that key exists is
  recoverable, not fatal.

## The brief gate is as complete as its list (3.5.532)

The verdict measures thirteen requirements - menu, prices, hours, WhatsApp, phone, address, map,
contact form, social links, images, reviews, FAQ, delivery. A brief that names something outside
that list gets no question for it, because nothing measures it: the gate is exactly as complete as
the list. Adding a requirement means adding it to _CL_BRIEF_REQS and, for the question, to
_cl_question_for.

## The publish path is proven locally, not on production

The end-to-end walk - a real build, a person approving, the publish, a fetch signed out with no
cookie and no session, and a canonical matching the address the page is served from - ran against
a local instance on the 3.5.533 tree. Its first proof on the live service is the first deploy after
January. Until then no client URL has been served by production, and a reader must not take that
walk as evidence that one was.

The edit loop in 3.5.534 is the same: proven at the engine level, never run on production.

## Five replaced pages per publish record

A publish record keeps the five pages it replaced. A sixth publish pushes the oldest one out: after
that the first replaced page is gone and undo reaches back five publishes, not further. Five covers
a bad edit or two; it is not a version history.

## /business/guard sells a service that does not exist

**Closed in 3.5.564** — the page now sells the daily page check at 299 EGP/month and says nothing
about hourly monitoring or a weekly report (D-021). The delivery gap that remains is K-023: the
watch is created on the owner's account and relayed by hand. The text below is the state before
564, kept as the record of what was wrong.

The page promised, at 499 EGP a month: «موقعك تحت عين طول اليوم»، «مراقبة كل ساعة وتنبيه واتساب
وتقرير أسبوعي»، and a bullet «كل أسبوع تقرير بالعربي». What the code has:

- Monitoring: the jobs manager starts at boot and supports one kind, page_change, and the only
  interval anything creates is 24 hours. Hourly is a promise about someone else's infrastructure;
  the honest fix is likely to make the page say daily rather than to make the check hourly.
- The weekly report: nothing exists. No digest is built from the jobs runs, no weekly schedule
  exists, and no sender delivers one to a customer's WhatsApp.
- The purchase-to-activation path: nothing turns a confirmed payment into a watch. The only creator
  of a page_change job is the chat tool, when a visitor asks in conversation to watch a URL.

So a customer who transfers 499 today receives nothing. Severity note: a page that takes money for
an unbuilt service outranks a page with a wrong number, because the wrong number costs a transfer
and the unbuilt service costs trust after the customer has paid.

## A price question hands out the transfer number before agreement

Specimen, on the thirteen-hunk build, over HTTP: «بكام خطة برو؟» answered in 0.03s with
«برو 299 جنيه في الشهر، وبيفتحلك كل الأدوات… الدفع تحويل على ٠١٠٣٢٨٦١٨٤١، وابعت صورة التحويل هنا.»
No guard acted: the turn carries WC012 and WC034, not WC022 or WC025.

Two reasons this is a defect rather than a style note:

- The system template says the transfer number is said only after the client agrees to the price,
  and never in the first message. The code contradicts its own template, so one of the two is
  wrong and it needs deciding rather than drifting.
- It reads as asking for money before there is an agreement, the same family as the guard page
  selling an unbuilt service. A stranger who asked a question and got a bank instruction in reply
  is less likely to come back.

Intended shape, pending a copy decision: the price, then «تحب أفعّلهولك؟», then the number. No hunk
until the copy is decided. The January post-deploy check is one request: a price question must not
return the transfer number before agreement.
