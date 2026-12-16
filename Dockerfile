# version 3.5.462
# 3.5.462: Phase 1 first landing, with the two defects 3.5.461 shipped fixed.
# 3.5.461 was live for about ninety seconds and was rolled back: HEAD / was refused as an
# undeclared route (Starlette answers HEAD on a GET route), and /health and /ready returned 429
# after about fifteen cookie-less requests from one address because the address ceiling and the
# identity-mint cap were applied before the limit==0 exemption. Both are fixed here: an exempt
# route returns before anything is counted, HEAD resolves to the GET declaration, OPTIONS is
# allowed on any served path, and the mint cap is 60 new identities per address per minute.
# Every route declares its access and its per-identity limit; a path nobody declared is refused
# with 404. A refusal is logged once per route per reason, naming identity, address or mint.
FROM ghcr.io/mrb282020-dev/omega@sha256:a97160f8767875f9526bdc7add84ef4eb45d9ea0fca05a477f2b21dba83ea8c8
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p1a462.py" -o /tmp/p1a462.py && cd /app && python /tmp/p1a462.py && cd /app/omega && grep -c '_ROUTE_DECL' api.py && grep -c 'route undeclared, refused' api.py && grep -c '_ROUTE_ID_MAX = 60' api.py && grep -c 'route refused: %s reason=%s' api.py && grep -c 'VERSION = "3.5.462"' api.py && python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api.py parses 3.5.462')"
