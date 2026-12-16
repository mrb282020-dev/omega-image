# version 3.5.479
# 3.5.479: 414 - the preamble's two reads become one round trip. Cut against the exact 3.5.477
# bytes (md5 9191b5d7d35e47eb97a94a1ead9ccc66); p3a479.py refuses any other output (3,564,156 b
# md5 33666c48d3b309a6d25080648f7841d4), gives 414's one new swallowed exception a log line so
# the CI guard stays at 441, stamps VERSION, and gates _pre_count's fallback by running it on four
# cases (same key, other key, absent, unreadable).
FROM ghcr.io/mrb282020-dev/omega@sha256:2231c1ac74e109db3b960a92c33802d925e7599cf994857e47845533027926aa
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /tmp; for f in p_414.py p3a479.py; do curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/$f" -o "/tmp/$f"; done
RUN set -eux; cd /app; python /tmp/p_414.py --apply omega/api.py; python /tmp/p3a479.py omega/api.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'VERSION = "3.5.479"' api.py && grep -c 'def _preamble_read' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.479')"
USER 10001
