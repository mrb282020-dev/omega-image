# version 3.5.527
# Main 17 Dec 12:21. FROM the 3.5.526 image and replace its api.py with the sessions layer.
#
# The file: 3.5.526 plus sess_525.py (Main 17 Dec 12:04 package 3986fb44) - one row per sign-in,
# the list on /account with this device marked, end one and end everywhere, a password change
# that keeps this device and revokes the rest, and a new-device tag. The patch applied to 526
# without moving an anchor; its 53 route tests pass on the patched tree.
#
# One deviation from the delivered patch, and only this: the `_sess_touch` call inside
# _sess_revoked swallowed its exception with a bare `pass`, which is the one shape ci_guard
# refuses. It now calls _guard_err("sess_touch") - the same trace every other diagnostic in this
# file leaves, and the failure is still swallowed. Nothing else in the delivered file changed.
# VERSION is not stamped by the patch, so the relabel to 3.5.527 is done here by the file itself.
FROM ghcr.io/mrb282020-dev/omega@sha256:c13fa9fabb71e781497959f3d7d08e6f1596a7e6f27037b045f6541d50bc1f2d
USER root
COPY api_527.py astcheck.py /tmp/omega-527/
RUN set -eux; cd /tmp/omega-527; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-527; ! grep -q 'omega_auth_sessions' /app/omega/api.py; cp api_527.py /app/omega/api.py; grep -c 'VERSION = "3.5.527"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '"/api/auth/sessions"' /app/omega/api.py)" = "2"; test "$(grep -c '_guard_err(\\"sess_touch\\")' /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-527/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('sessions', hasattr(m, '_sess_revoked'), hasattr(m, '_sess_touch'))"
USER 10001
