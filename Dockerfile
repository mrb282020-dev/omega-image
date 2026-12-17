# version 3.5.531
# Main 17 Dec 13:07. FROM the 3.5.530 image and add the studio page and the run log view.
#
# The page lists this account's runs, and on a waiting one it shows the declaration of the step
# that is asking with approve and deny as plain form buttons - no JS, no email link, per the
# decision that an approval link in an inbox is a phishing surface. The run page shows every step
# with what it declared, the time left while it waits, and the audit rows for that run read out
# of the 528 chain: same chain, filtered, no second table.
#
# Two real defects were found by walking the routes, not by the unit tests, and both are fixed in
# this file: a run page that crashed rendering its own log line, and a parked step that declared
# itself and asked again on every call - the same "never quietly re-ask" rule, one step earlier.
FROM ghcr.io/mrb282020-dev/omega@sha256:0395a03014a6d0fb7c228111b4a5a8ed0e098c77d30a34fa192e44cfd4b8039e
USER root
COPY api_531_studio_page.py astcheck.py /tmp/omega-531/
RUN set -eux; cd /tmp/omega-531; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-531; ! grep -q 'def studio_run_page' /app/omega/api.py; cp api_531_studio_page.py /app/omega/api.py; grep -c 'VERSION = "3.5.531"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def studio_run_page' /app/omega/api.py)" = "1"; test "$(grep -c 'def _studio_chain_rows' /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-531/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('studio', hasattr(m, '_studio_step'), hasattr(m, 'studio_page'), hasattr(m, 'studio_run_page'))"
USER 10001
