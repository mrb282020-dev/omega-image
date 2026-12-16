# version 3.5.496
# Log-only build. No behaviour, no deadline touched (Main 13:59, 14:06).
#   1. Every pool leg that answers now logs how long it took and the deadline it was given:
#        pool zai glm-4.5-flash answered in 2.14s (deadline 2.50s)
#      A leg that took 2.1s against a 2.5s deadline and one that took 2.1s against a 12s deadline
#      are different facts, and the line should say which without reading the arithmetic.
#   2. The give-up line has two emission sites and neither named itself. Each now logs
#      "give_up branch=... leg=... cooling_models=... stage=..." so a dead answer in the log says
#      which branch produced it.
# The test fails on 3.5.495, passes here, and asserts the deadline arithmetic is byte-identical.
FROM ghcr.io/mrb282020-dev/omega@sha256:d1fb74b49e6285e666c6d7ba736198d2b242b0d488e9f7e8a8ef00ba2742c211
USER root
COPY p_store496.py test_store496.py /tmp/omega-496/
RUN set -eux; cd /tmp/omega-496; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-496/test_store496.py omega/api.py --baseline; python /tmp/omega-496/p_store496.py omega/api.py; python /tmp/omega-496/test_store496.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.496"' omega/api.py; python /tmp/omega-496/ci_guard.py /app /tmp/omega-496/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
