# version 3.5.464
# 3.5.464: the six POSTs a page calls after it has already minted (/api/support, /api/webchat,
# /api/webchat/stream, /api/chat/image, /api/tts, /api/anim/voice) are no longer first-visit
# routes, so the address ceiling applies to them again. A cookie-less caller on those is a
# script, not a visitor: the page that calls them has minted before it calls. The GET rule,
# /api/auth/*, /api/shop/ask, /api/shop/order, /api/bot/ask and /auth/google/gsi stay exempt.
FROM ghcr.io/mrb282020-dev/omega@sha256:a97160f8767875f9526bdc7add84ef4eb45d9ea0fca05a477f2b21dba83ea8c8
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p1a464.py" -o /tmp/p1a464.py && cd /app && python /tmp/p1a464.py && cd /app/omega && grep -c '_ROUTE_FIRST_VISIT' api.py && grep -c 'VERSION = "3.5.464"' api.py && python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api.py parses 3.5.464')"
