# Known limits at 3.5.526 (account deletion)

Recorded so a deletion request does not turn them into an argument later.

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
