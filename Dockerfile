# version 3.5.530
# Main 17 Dec 13:00. FROM the 3.5.529 image and add Agent Studio's gate and declaration.
#
# Not part of the January batch: this goes out in the first deploy after it. It touches no
# existing path - it adds the studio, its four routes and its own state rows.
#
# The gate sits at the top of _studio_step, in this order: run id, then the terminal states,
# then the deadline, then the step index, then the declaration - so a step that cannot say what
# it touches never reaches the question of whether it is allowed. The approval is consumed at
# execution, and a step that already ran refuses a second execution rather than asking again.
#
# 35 behavioural tests pass on this file, including the two Main asked for before tagging: a late
# approve after the deadline is refused and runs nothing, and a second execution of a consumed
# approval is refused with already_ran.
FROM ghcr.io/mrb282020-dev/omega@sha256:628e828248cd713dca2993046c7555b95e20e49c36414b8ca6d47b9619f128bc
USER root
COPY api_530_studio.py astcheck.py /tmp/omega-530/
RUN set -eux; cd /tmp/omega-530; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-530; ! grep -q '_studio_step' /app/omega/api.py; cp api_530_studio.py /app/omega/api.py; grep -c 'VERSION = "3.5.530"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def _studio_declare' /app/omega/api.py)" = "1"; test "$(grep -c '\"/api/studio/decide\"' /app/omega/api.py)" = "2"; python ci_guard.py /app /tmp/omega-530/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('studio', hasattr(m, '_studio_step'), hasattr(m, '_studio_declare'), hasattr(m, '_studio_decide'))"
USER 10001
