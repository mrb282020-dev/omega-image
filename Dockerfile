# version 3.5.511
# A built page always has a description, once, and it is never the brief (Main 17:04), on top of
# 3.5.510. 3.5.503 blanked a tagline that was the brief; the head only wrote description,
# og:description and twitter:description when a tagline existed, so those pages had none.
FROM ghcr.io/mrb282020-dev/omega@sha256:19d60e256bb2e17cc12a49dae77c516fe3ef878800e4a0d65e7811cd4bc307db
USER root
COPY p_seo511.py test_seo511.py /tmp/omega-511/
RUN set -eux; cd /tmp/omega-511; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/683c843/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-511/test_seo511.py omega/api.py; python /tmp/omega-511/p_seo511.py omega/api.py; python /tmp/omega-511/test_seo511.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.511"' omega/api.py; python /tmp/omega-511/ci_guard.py /app /tmp/omega-511/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
