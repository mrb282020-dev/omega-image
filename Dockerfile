# version 3.5.476
# 3.5.476: the three product pages are linked from /services in that page's own card language (one
# line each, price visible, a link instead of a chat prefill), and the owner panel gets a delete
# beside the close button. The delete is owner-only by the same rule as everything else there: POST
# /owner/support needs the owner session, no API-key shortcut, and it removes the record's key
# instead of marking it done.
FROM ghcr.io/mrb282020-dev/omega@sha256:ce9e2df0f5f6b9028cebda67f8d9f566e4f8c4ecd72c37658ef96de56a03597a
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a476.py" -o /tmp/p3a476.py && cd /app && python /tmp/p3a476.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'business/guard' api.py && grep -c 'value="delete"' api.py && grep -c 'VERSION = "3.5.476"' api.py && grep -c '01023861841' api.py && grep -c '/business/check' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.476')"
USER 10001
