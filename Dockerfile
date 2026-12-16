# version 3.5.478
# 3.5.478: the memory view (412) and the memory delete (413), from Main's reviewed bundle, cut
# against the exact 3.5.477 bytes (md5 9191b5d7d35e47eb97a94a1ead9ccc66). The bundle lands as
# 3,572,540 b md5 c9748566f648610759bd8ddda580d5dc and p3a478.py refuses anything else.
# p3a478.py also gives the bundle's two order-cache `except Exception: pass` a log line each, so
# the CI guard's swallowed-exception count stays at the 3.5.477 value of 441, and it stamps VERSION.
# The gate runs the memory question through _mem_show() and checks its output, not the source text.
FROM ghcr.io/mrb282020-dev/omega@sha256:1f7fcc1f908146f9597bde4ce1f2698436b6b5629125a8e6a2cefb5b11ae9726
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /tmp; for f in p_mem412.py p_mem413.py p3a478.py; do curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/$f" -o "/tmp/$f"; done
RUN set -eux; cd /app; python /tmp/p_mem412.py --apply omega/api.py; python /tmp/p_mem413.py --apply omega/api.py; python /tmp/p3a478.py omega/api.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'VERSION = "3.5.478"' api.py && grep -c 'def _mem_delete_answer' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.478')"
USER 10001
