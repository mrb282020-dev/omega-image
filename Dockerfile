# version 3.5.492
# One change: the store's kept-alive connection is held for the whole request-and-read cycle.
#
# 3.5.489 shared one HTTPSConnection per host, but _NEON_LOCK only covered choosing the
# connection. Two statements could interleave on one socket and the second met http.client's
# ResponseNotReady('Idle') - a healthy store reported as unreachable, which is what /ready
# showed as 503 "store unreachable: ResponseNotReady('Idle')". _NEON_CYCLE now covers request,
# response and read, the body is drained inside the lock, and the single retry (drop the
# connection, open a fresh one) is unchanged so a stale socket costs one round trip.
#
# The test that ships with it runs 16 threads x 8 statements against a fake connection whose
# response call raises ResponseNotReady when two statements overlap: on 3.5.491 it reproduces
# (peak 16 cycles at once, the same error /ready reported); on these bytes it sees peak 1 and
# zero dead-store reports. A serial loop would have passed against the bug.
FROM ghcr.io/mrb282020-dev/omega@sha256:4720a3ab297cdf8fdf6467a1b314e9eb35a33750fc1504a77808ee8c763fe416
USER root
COPY p_store492.py test_store492.py /tmp/omega-492/
RUN set -eux; cd /tmp/omega-492; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-492/test_store492.py omega/api.py --baseline; python /tmp/omega-492/p_store492.py omega/api.py; python /tmp/omega-492/test_store492.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.492"' omega/api.py; python /tmp/omega-492/ci_guard.py /app /tmp/omega-492/ci_baseline.json
# The import check stays: a module-level statement using a name defined further down the file
# fails here and nowhere else, which is what killed 3.5.490 while every text-level check passed.
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
