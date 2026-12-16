# version 3.5.522
# A reply that repeats a long stretch of our own instructions is not sent (Main 22:17). 12
# consecutive words of the rule text (the public price list and anything the visitor typed are
# left out) in a reply: regenerate once; a second hit becomes the standing refusal line. A reply
# with no such stretch is never touched; no topic or intent is judged. The same check runs in
# _final_clean as a last net for paths that cannot regenerate. Rebinding _core_answer by assignment
# because the build refuses a second `def _core_answer`.
FROM ghcr.io/mrb282020-dev/omega@sha256:cc68da15929b17b960c63e62ab47c98ec8701624f21fa2f7d7d1581bc61325e1
USER root
COPY p_leak522.py block522.py test_leak522.py /tmp/omega-522/
RUN set -eux; cd /tmp/omega-522; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; export OMEGA_APP_DIR=/app; cd /tmp/omega-522; ! python test_leak522.py /app/omega/api.py; python p_leak522.py /app/omega/api.py; python test_leak522.py /app/omega/api.py; python -m py_compile /app/omega/api.py; grep -c 'VERSION = "3.5.522"' /app/omega/api.py; python ci_guard.py /app /tmp/omega-522/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
