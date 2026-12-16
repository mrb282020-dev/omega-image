# version 3.5.517
# A cheap boot warm-up (Main 19:54 spec), on top of 3.5.516. On free compute the instance sleeps
# and the first request after a sleep pays process start plus everything the first real request
# would have paid. The waking request cannot be helped; the ones after it can. Three steps, each
# the code path a real request takes: the database proven with SELECT 1, the price catalogue built
# as a price answer builds it, one product page rendered into a discarded string. No provider call,
# no tool, no search - a warm-up that spends credits to save a second is worse than the cold start.
# It runs in a thread from the startup hook so it can never delay the port binding, is bounded by an
# 8s budget, runs once, and logs every failure instead of swallowing it.
FROM ghcr.io/mrb282020-dev/omega@sha256:5d7f157efe51ecb0485cc5ee3e542a773b9682f4f7c9d10bd117b154dc1dff78
USER root
COPY p_warm517.py test_warm517.py /tmp/omega-517/
RUN set -eux; cd /tmp/omega-517; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/92c20769/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-517/test_warm517.py omega/api.py; python /tmp/omega-517/p_warm517.py omega/api.py; python /tmp/omega-517/test_warm517.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.517"' omega/api.py; python /tmp/omega-517/ci_guard.py /app /tmp/omega-517/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
