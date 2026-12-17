# version 3.5.534
# Main 17 Dec 13:37 and 13:44. FROM the 3.5.533 image. The interactive preview loop.
#
# 533 made the brief gap a question. This layer makes the page editable in the client's own words:
# the sentence goes into the brief's fields, never into HTML; the edit re-renders through the same
# function the first build uses, so the preview cannot differ from what publishes; the edit and the
# publish both go through the studio gate; and each edit stores the version it replaced, so undo is
# a stored page rather than a rebuild that may render differently.
#
# The fifth route, POST /api/studio/step, is the only place a run's action executes. Creating a run
# executes nothing: a POST that creates and executes can run twice from a retry. A step that already
# ran is a no-op, not a failed run.
FROM ghcr.io/mrb282020-dev/omega@sha256:e9f79914f01c84991eb102af84fdb71241ed00aad720abee3aa3309b387709a5
USER root
COPY api_534_preview_loop.py astcheck.py /tmp/omega-534/
RUN set -eux; cd /tmp/omega-534; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-534; ! grep -q "def _cl_edit_apply" /app/omega/api.py; cp api_534_preview_loop.py /app/omega/api.py; grep -c 'VERSION = "3.5.534"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def studio_run_page' /app/omega/api.py)" = "1"; test "$(grep -c 'from pathlib import Path' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_question_for' /app/omega/api.py)" = "1"; test "$(grep -c "st==='needs_input'" /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_edit_apply' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_page_record' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_revert' /app/omega/api.py)" = "1"; test "$(grep -c 'def _studio_runner' /app/omega/api.py)" = "1"; test "$(grep -c 'api/studio/step' /app/omega/api.py)" = "2"; test "$(grep -c '"edit_page": ("path", "change")' /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-534/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('edit loop', hasattr(m, '_cl_edit_apply'), hasattr(m, '_studio_runner'))"
USER 10001
