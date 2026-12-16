# version 3.5.483
# The webchat search fallback read a request clock, _req_t0, that is not in its scope: the
# room guard raised NameError, the search branch's broad except swallowed it, and the turn
# fell through to a model with no time left, so a dead search ended on the give-up line.
# 3.5.483 passes the request start in as an argument, runs the room guard outside the search
# except, and narrows that except so a NameError cannot be swallowed again.
# Built from the live 3.5.482 registry bytes. p_search483.py refuses any other base, and
# test_search483.py must fail on those bytes (--baseline) and pass after the patch.
FROM ghcr.io/mrb282020-dev/omega@sha256:e421450148642309b2ebaf2cd0f9de1d43f0fc8790676ea1f56ab3ff84630835
USER root
COPY p_search483.py test_search483.py /tmp/omega-483/
RUN set -eux; cd /tmp/omega-483; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/0164f79312651d8ac22390ee1efac4c0c29b9479/$f"; done
RUN set -eux; cd /app; python /tmp/omega-483/test_search483.py omega/api.py --baseline; python /tmp/omega-483/p_search483.py omega/api.py; python /tmp/omega-483/test_search483.py omega/api.py; python -m py_compile omega/api.py; python /tmp/omega-483/ci_guard.py /app /tmp/omega-483/ci_baseline.json
USER 10001
