# version 3.5.535
# Main 17 Dec 14:11. FROM the 3.5.534 image. The first module out of _EMBED_SRC.
#
# omega_browser_worker leaves the base64+exec loader and becomes omega_browser_worker.py in the
# tree. The entry leaves _EMBED_SRC in the same change, because the loader puts its names into
# sys.modules before anything else runs: a real file behind an already-claimed name is two copies
# of a module where the embedded one still wins.
#
# The module's own suite drives a real browser and a child process, and this image has no Chrome,
# so the acceptance test here is the part that does not need one: the module that runs is a file in
# the tree, the loader no longer owns the name, and the signature, spec and SSRF behaviour is
# unchanged. It is copied in, run, and deleted in the same RUN, so no test ships.
FROM ghcr.io/mrb282020-dev/omega@sha256:e29db77d281d6aedc650f0757b30c7d3ad90d37953313af1d0463c84d3805c1e
USER root
COPY api_535_worker_extracted.py omega_browser_worker_v535.py test_omega_browser_worker_extract.py astcheck.py /tmp/omega-535/
RUN set -eux; cd /tmp/omega-535; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-535; ! grep -q 'def _studio_runner' /app/omega/api.py; cp api_535_worker_extracted.py /app/omega/api.py; cp omega_browser_worker_v535.py /app/omega_browser_worker.py; grep -c 'VERSION = "3.5.535"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py /app/omega_browser_worker.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_auth_sessions' /app/omega/api.py)" = "11"; test "$(grep -c '_audit_verify' /app/omega/api.py)" = "2"; test "$(grep -c '_MFA_HTML' /app/omega/api.py)" = "2"; test "$(grep -c 'def _studio_step' /app/omega/api.py)" = "1"; test "$(grep -c 'def studio_run_page' /app/omega/api.py)" = "1"; test "$(grep -c 'from pathlib import Path' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_question_for' /app/omega/api.py)" = "1"; test "$(grep -c "st==='needs_input'" /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_edit_apply' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_page_record' /app/omega/api.py)" = "1"; test "$(grep -c 'def _cl_revert' /app/omega/api.py)" = "1"; test "$(grep -c 'def _studio_runner' /app/omega/api.py)" = "1"; test "$(grep -c 'api/studio/step' /app/omega/api.py)" = "2"; test "$(grep -c '"edit_page": ("path", "change")' /app/omega/api.py)" = "1"; test "$(grep -c 'omega_browser_worker' /app/omega/api.py)" = "3"; python ci_guard.py /app /tmp/omega-535/ci_baseline.json
RUN set -eux; cd /app; cp /tmp/omega-535/test_omega_browser_worker_extract.py ./test_omega_browser_worker_extract.py; python test_omega_browser_worker_extract.py; rm -f /app/test_omega_browser_worker_extract.py; test ! -e /app/test_omega_browser_worker_extract.py; find /app -name 'test_omega_browser_worker_extract*' -o -name '__pycache__' -prune -false | head -5; ! find /app -name 'test_omega_browser_worker_extract*' | grep -q .
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('edit loop', hasattr(m, '_cl_edit_apply'), hasattr(m, '_studio_runner')); import omega_browser_worker as w; print('worker file', w.__file__); print('worker not embedded', 'omega_browser_worker' not in [n for n, _b in m._EMBED_SRC])"
USER 10001
