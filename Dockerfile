# version 3.5.507
# The pool fallback spends the caller's clock, not the walk's six-second floor (Main 15:27),
# on top of 3.5.506. A caller that gave the fallback three seconds got six: the walk plans
# max(min(timeout*1.5, 10), 6), so the pool was the leg that hung 19.30s on a 3s timeout.
FROM ghcr.io/mrb282020-dev/omega@sha256:2817e3bdc3f0b9c50341dad7452daa248af1106d2a1ab1557a7c1c9574a953d7
USER root
COPY p_pool507.py test_pool507.py /tmp/omega-507/
RUN set -eux; cd /tmp/omega-507; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/7e6d559/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-507/test_pool507.py omega/api.py; python /tmp/omega-507/p_pool507.py omega/api.py; python /tmp/omega-507/test_pool507.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.507"' omega/api.py; python /tmp/omega-507/ci_guard.py /app /tmp/omega-507/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
