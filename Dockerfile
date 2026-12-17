# version 3.5.532
# Main 17 Dec 13:19. FROM the 3.5.531 image. The brief becomes a gate, and the approval diff works.
#
# Four changes, in Main's order:
# 1. A section with a heading and nothing under it is no longer rendered. The menu block let a
#    title through with no items - `if not title and not items` - which is the empty heading the
#    10:47 run produced.
# 2. A build whose verdict is missing anything the brief named returns a question in the client's
#    own words and publishes nothing: no URL, no saved page. The verdict was a report card; it is
#    now a gate.
# 3. A client page never carries our contact details. If the spec has no phone and the brief has
#    none, the button is not rendered and the verdict asks. Omar's numbers on a restaurant's order
#    button would send that restaurant's customers to a stranger.
# 4. `from pathlib import Path`. It was used in list_approvals and never imported, so the approval
#    diff raised NameError, its own except caught it, and every proposal showed an empty diff.
#
# Proved by walking the build: a brief naming prices with a content model that returns none comes
# back brief_incomplete with a question and no URL and nothing saved; the same brief with prices
# builds and gets its URL; our own number never appears on a rendered page; and a diff against a
# real file really builds.
FROM ghcr.io/mrb282020-dev/omega@sha256:872a70efc8b7f9f2186ef553eef471926922d8e92032cdffd78fc6cc300303ee
USER root
COPY api_532_brief.py astcheck.py /tmp/omega-532/
RUN set -eux; cd /tmp/omega-532; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-532; ! grep -q 'brief_incomplete' /app/omega/api.py; cp api_532_brief.py /app/omega/api.py; grep -c 'VERSION = "3.5.532"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def studio_run_page' /app/omega/api.py)" = "1"; test "$(grep -c 'from pathlib import Path' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_question_for' /app/omega/api.py)" = "1"; test "$(grep -c 'brief_incomplete' /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-532/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('path', m.Path.__name__); print('brief gate', hasattr(m, '_cl_question_for'), hasattr(m, '_cl_is_our_number'))"
USER 10001
