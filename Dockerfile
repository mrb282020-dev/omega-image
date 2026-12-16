# version 3.5.504
# A preview page claims its own address (Main 15:28), on top of 3.5.503.
# __OMEGA_CANONICAL__ was filled in only at publish, so a /build/<tok> link a client shared carried
# the literal placeholder in its canonical and og:url - the share card read __OMEGA_CANONICAL__.
# The preview route now substitutes its own URL; the publish path is untouched and still fills it.
FROM ghcr.io/mrb282020-dev/omega@sha256:251f4c50e59d1266e8354209e3a79b97a4c463514a801b8b9c387b0cdcc0d0e9
USER root
COPY p_canon504.py test_canon504.py /tmp/omega-504/
RUN set -eux; cd /tmp/omega-504; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-504/test_canon504.py omega/api.py; python /tmp/omega-504/p_canon504.py omega/api.py; python /tmp/omega-504/test_canon504.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.504"' omega/api.py; python /tmp/omega-504/ci_guard.py /app /tmp/omega-504/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
