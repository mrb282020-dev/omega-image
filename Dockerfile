# version 3.5.474
# 3.5.474: three corrections on the product pages. The books page's example is labelled «مثال توضيحي»
# because the name in it is a test image, not a customer. The check page's storage sentence now says
# exactly what is true on the product path: the file itself is not stored after the check (temp file
# unlinked in the handler, media_probe's work dir removed in a finally block, no attachment record,
# and the log line carries name, mime, kind, timings and sizes only). Prices, pay line and the one
# payment slot are unchanged.
FROM ghcr.io/mrb282020-dev/omega@sha256:449e7ecde93d8b839b1c1316dd815a60766884f02fabf4d8154ce5ace6de8d75
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a474.py" -o /tmp/p3a474.py && cd /app && python /tmp/p3a474.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'مثال توضيحي' api.py && grep -c 'والملف نفسه مش بيتخزن' api.py && grep -c 'VERSION = "3.5.474"' api.py && grep -c '/business/guard' api.py && grep -c '_ROUTE_DECL' api.py && grep -c 'image_to_osd' media_probe.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.474')"
USER 10001
