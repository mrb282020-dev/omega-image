"""w3-01 (Main 17 Dec 16:52): /diagnostics is the owner's, and this asserts it.

Runs inside the image against the real app, then is deleted in the same RUN, so no test ships.
Each case is an assertion: a wrong answer exits 1 and names the case that failed.

The property:
  * signed out               -> 302 to the login door, same as before the change
  * free signed-in account   -> refused, and no payload in the body
  * an admin rank            -> still refused, so the gate is ownership and not rank
  * the owner                -> 200 with the payload
  * a probe key, no session  -> 200 with the payload, because monitoring reads this route
"""
import json
import os
import sys

sys.path.insert(0, "/app")
if os.getcwd() not in sys.path:
    sys.path.insert(0, os.getcwd())

import omega.api as A
from starlette.testclient import TestClient

PROBE = "w3-01-build-probe"
FAILED = []


def check(name, got, want):
    ok = got == want
    print(("PASS " if ok else "FAIL ") + name + ": got " + repr(got) + ", want " + repr(want))
    if not ok:
        FAILED.append(name)


def main() -> int:
    os.environ[A._PROBE_ENV] = PROBE
    A._auth_cfg = lambda: True
    A._sess_revoked = lambda s: False
    A._mfa_required = lambda s: False
    A._mfa_stale = lambda s: False
    A._route_limit_ok = lambda *a, **k: ""
    A._audit = lambda *a, **k: None
    sess = {}
    A._read_session = lambda req: dict(sess)
    client = TestClient(A.app, raise_server_exceptions=False)

    def hit(session, headers=None):
        sess.clear()
        sess.update(session or {})
        r = client.get("/diagnostics", headers=headers or {}, follow_redirects=False)
        body = r.text or ""
        payload = ('"model_setting"' in body) or ('"kb_status"' in body) or ('"shed"' in body)
        return r.status_code, r.headers.get("location", ""), payload

    owner = {"sub": "owner-sub", "email": "mrb282020@gmail.com", "kind": "google"}
    free = {"sub": "free-sub", "email": "free@example.com", "kind": "google"}
    admin_claim = {"sub": "adm-sub", "email": "admin@example.com", "kind": "google",
                   "role": "admin"}

    check("declaration is owner", A._ROUTE_DECL.get(("GET", "/diagnostics")), ("owner", 120))

    st, loc, payload = hit(None)
    check("signed out status", st, 302)
    check("signed out goes to login", loc.split("?")[0], "/login")

    st, _loc, payload = hit(free)
    check("free account status", st, 403)
    check("free account body has no payload", payload, False)

    st, _loc, payload = hit(admin_claim)
    check("session claiming admin status", st, 403)
    check("session claiming admin body has no payload", payload, False)

    real_role = A._api_role_of
    A._api_role_of = lambda s: "admin"
    try:
        st, _loc, payload = hit(admin_claim)
    finally:
        A._api_role_of = real_role
    check("genuine admin rank status", st, 403)
    check("genuine admin rank body has no payload", payload, False)

    st, _loc, payload = hit(owner)
    check("owner status", st, 200)
    check("owner gets the payload", payload, True)

    st, _loc, payload = hit(None, headers={"authorization": "Bearer " + PROBE})
    check("probe key with no session status", st, 200)
    check("probe key gets the payload", payload, True)

    if FAILED:
        print("FAILED: " + ", ".join(FAILED))
        return 1
    print("PASSED - /diagnostics is the owner's and the probe key still reads it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
