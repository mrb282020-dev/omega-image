# version 3.5.463
# 3.5.463: HEAD mirrors GET on the probe routes and a first visit is never refused.
# A monitor that gets 405 on /health decides the site is down, so /, /health and /ready are
# registered for HEAD against the same handlers. And a visitor refused before they get a cookie
# never becomes an identity, so the first-visit routes (the landing pages, the auth pages, the
# assets, robots/sitemap/manifest, /health, /ready) are exempt from the address ceiling and the
# identity-mint cap while keeping their own per-identity limit. Everything else keeps both.
FROM ghcr.io/mrb282020-dev/omega@sha256:a97160f8767875f9526bdc7add84ef4eb45d9ea0fca05a477f2b21dba83ea8c8
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p1a463.py" -o /tmp/p1a463.py && cd /app && python /tmp/p1a463.py && cd /app/omega && grep -c '_ROUTE_DECL' api.py && grep -c '_ROUTE_FIRST_VISIT' api.py && grep -c 'app.add_api_route(_hp, _hfn, methods=\["HEAD"\]' api.py && grep -c 'VERSION = "3.5.463"' api.py && python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api.py parses 3.5.463')"
