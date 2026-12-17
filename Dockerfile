# version 3.5.533
# Main 17 Dec 13:27. FROM the 3.5.532 image. A question reads as a question.
#
# 532 made the brief a gate: a build missing something the brief named returns brief_incomplete and
# publishes nothing. That answer reached the client as a failed build - status "error" in the job,
# and the client's own page printed the generic busy line. A client who answers honestly and gets
# something that looks like an error learns not to bother, and this is the exact moment the product
# is asking for the one thing it cannot invent.
#
# So: the job carries `needs_input` as its own state, with the question, and the client page shows
# the question in the server's words with one line inviting the answer. Nothing is published either
# way; this layer changes how the ask is read, not what it does.
FROM ghcr.io/mrb282020-dev/omega@sha256:5f00b485c578bbfc14065ce68398647c394eaaff1cbb6edca75b3d1ca57ff848
USER root
COPY api_533_brief_question.py astcheck.py /tmp/omega-533/
RUN set -eux; cd /tmp/omega-533; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-533; ! grep -q "st==='needs_input'" /app/omega/api.py; cp api_533_brief_question.py /app/omega/api.py; grep -c 'VERSION = "3.5.533"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def studio_run_page' /app/omega/api.py)" = "1"; test "$(grep -c 'from pathlib import Path' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_question_for' /app/omega/api.py)" = "1"; test "$(grep -c "st==='needs_input'" /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-533/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('question path', hasattr(m, '_cl_question_for'))"
USER 10001
