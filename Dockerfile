# version 3.5.475
# 3.5.475: the payment destination, from Omar through Main at 09:00, printed on all three product
# pages as plain text - no link, no tel:/wa.me wrapper, one channel only:
#   محفظة الموبايل: 01023861841
# with one flow sentence under it:
#   حوّل على الرقم ده، وبعدها ابعت الطلب ومعاه رقم العملية أو صورة التحويل. بعد التأكيد بنفعّل الخدمة.
# It lives in the same two constants, so the destination is still one place to change.
FROM ghcr.io/mrb282020-dev/omega@sha256:fd644d8250607cb032a2a9e9e658fcca92c43454489135fe6b497629076bde92
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a475.py" -o /tmp/p3a475.py && cd /app && python /tmp/p3a475.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c '01023861841' api.py && grep -c '_PRODUCT_PAY_FLOW' api.py && grep -c 'مثال توضيحي' api.py && grep -c 'والملف نفسه مش بيتخزن' api.py && grep -c 'VERSION = "3.5.475"' api.py && grep -c '/business/guard' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.475')"
USER 10001
