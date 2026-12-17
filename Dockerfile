# version 3.5.529
# Main 17 Dec 12:47. FROM the 3.5.528 image and replace its api.py with the second factor.
#
# The file: 3.5.528 plus mfa_526.py (Main 17 Dec 12:47 package aa4b7e8e, the revised one that
# seals the secret) - TOTP in the standard library, two-step enrolment, the challenge page and
# the /api/mfa routes, a recovery mail that needs no human, and the gate that sends every page to
# /mfa and answers 403 on /api until the factor is satisfied.
#
# Composition checked before anything was applied here: 524 plus sessions plus roles/audit plus
# this patch reproduces 4874d3c1 byte for byte, as the agent stated. On the 528 tree it produces
# feaa464b, and all three suites pass there - 53 sessions, 33 roles/audit, 54 MFA, 140 checks.
#
# The TOTP secret is sealed with OMEGA_MFA_KEY when set and SESSION_SECRET otherwise. Rotating
# SESSION_SECRET while accounts have MFA on makes every sealed secret unreadable. See
# KNOWN-LIMITS.md.
FROM ghcr.io/mrb282020-dev/omega@sha256:64ee7fe4feff6b451e6002ade7a17d034d754071f9ae18e69a0ecc66b772912f
USER root
COPY api_529_mfa.py astcheck.py /tmp/omega-529/
RUN set -eux; cd /tmp/omega-529; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-529; ! grep -q '_MFA_HTML' /app/omega/api.py; cp api_529_mfa.py /app/omega/api.py; grep -c 'VERSION = "3.5.529"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c '"/api/mfa/check"' /app/omega/api.py)" = "2"; test "$(grep -c '_mfa_send_recover' /app/omega/api.py)" = "2"; python ci_guard.py /app /tmp/omega-529/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('sessions', hasattr(m, '_sess_revoked')); print('audit', hasattr(m, '_audit_verify')); print('mfa', hasattr(m, '_MFA_HTML'), hasattr(m, '_mfa_send_recover'))"
USER 10001
