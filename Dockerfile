# version 3.5.528
# Main 17 Dec 12:39. FROM the 3.5.527 image and replace its api.py with roles and audit.
#
# The file: 3.5.527 plus roles_audit_526.py (Main 17 Dec 12:33 package f984d06b) - the access
# class in _ROUTE_DECL is the role a caller needs, one table; the role grant route; and an audit
# log with a hash chain. The patch applied to the 527 tree without moving an anchor, and its 33
# route tests pass there, as do the 53 sessions tests underneath it.
#
# Two design decisions from the accounts agent, recorded here because they are the reason the
# layer is safe: ownership is never a row, so a compromised database cannot hand out the account
# that spends money; and the audit chain is seeded once under the lock, which is the fork bug it
# found and fixed.
#
# Composition was checked on the base it was cut against before anything was applied here:
# 524 plus sessions reproduces b60a1844, and 524 plus sessions plus this patch reproduces
# b0574e1a byte for byte, exactly as the agent stated.
FROM ghcr.io/mrb282020-dev/omega@sha256:694eb37c0c4a50532dc210d297392a8ac3c1850e84003a42ebb7bb60bd40b11b
USER root
COPY api_528_roles.py astcheck.py /tmp/omega-528/
RUN set -eux; cd /tmp/omega-528; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-528; ! grep -q '_audit_verify' /app/omega/api.py; cp api_528_roles.py /app/omega/api.py; grep -c 'VERSION = "3.5.528"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '"/api/admin/role"' /app/omega/api.py)" = "2"; python ci_guard.py /app /tmp/omega-528/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('sessions', hasattr(m, '_sess_revoked')); print('audit', hasattr(m, '_audit_verify'), hasattr(m, '_audit_flush'))"
USER 10001
