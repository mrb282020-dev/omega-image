# version 3.5.461
# 3.5.461: Phase 1, first landing. Every route declares its access and its per-address limit in
# one table generated from the decorators; a path nobody declared is refused with 404 instead of
# served, and the login gate now reads the declaration rather than the path list. Access is taken
# from today's gate, so nothing a visitor sees changes here; the spend doors (webchat, chat/image,
# security/scan, shop/order, store/upload) get their real per-route budgets instead of the global
# wall. The build fails if any route is undeclared, if any declaration has no route, or if a public
# route declares no limit outside the asset/harness exemption list.
FROM ghcr.io/mrb282020-dev/omega@sha256:a97160f8767875f9526bdc7add84ef4eb45d9ea0fca05a477f2b21dba83ea8c8
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p1a461.py" -o /tmp/p1a461.py && cd /app && python /tmp/p1a461.py && cd /app/omega && grep -c '_ROUTE_DECL' api.py && grep -c 'route undeclared, refused' api.py && grep -c 'VERSION = "3.5.461"' api.py && python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api.py parses 3.5.461')"
