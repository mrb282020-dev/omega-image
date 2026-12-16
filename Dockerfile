# version 3.5.477
# 3.5.477: the three product cards are added where /services actually reads them.
# 3.5.476 put them in _services_html(), but the served page is built at import from
# _services_cards_html(); the build gate counted the strings in api.py and went green while the live
# page showed nothing. Caught by grepping the deployed /services for business/guard and getting 0.
# Same three cards, same card language, correct function.
FROM ghcr.io/mrb282020-dev/omega@sha256:50295fa57d2f891d905e43354e362da4dd4e1dbe8864a6cacf15ec1134fc7fdd
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a477.py" -o /tmp/p3a477.py && cd /app && python /tmp/p3a477.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'business/guard' api.py && grep -c 'VERSION = "3.5.477"' api.py && python -c "import sys;s=open('api.py',encoding='utf-8').read();i=s.index('def _services_cards_html()');j=s.index('_WEB_SYSTEM_TPL =');ns={'SERVICE_CATALOG':[]};exec(s[i:j],ns);h=ns['_services_cards_html']();sys.exit(0 if 'business/guard' in h else 1)" && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.477')"
USER 10001
