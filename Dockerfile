# version 3.5.473
# 3.5.473: three product pages, three prices, one template.
# «حارس الشركات الصغيرة» 499/month, «ادّي الأوراق وأنا أطلّع الحسابات» 1,200/month to 100 papers,
# «فاحص المحتوى» 250 per check or 10 for 2,000. Each page says what it does, what it costs and how
# it is paid; nothing claims capacity, uptime or customers. Payment stays manual: the page says the
# service is activated after the transfer is confirmed and never pretends to have a checkout. The
# payment destination is one line in one place (_PRODUCT_PAY_DETAILS), empty until Main has a number
# to print. The request form posts to the existing /api/support path.
FROM ghcr.io/mrb282020-dev/omega@sha256:3bd854867d63880539b006e750cf006871f9dd3ab0c762c5dc8b2116add047ff
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a473.py" -o /tmp/p3a473.py && cd /app && python /tmp/p3a473.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c '/business/guard' api.py && grep -c '_PRODUCT_PAY_DETAILS' api.py && grep -c 'VERSION = "3.5.473"' api.py && grep -c '_ROUTE_DECL' api.py && grep -c 'image_to_osd' media_probe.py && grep -c '"run_code": 20' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.473')"
USER 10001
