# version 3.5.458
# 3.5.458: one identity resolver, and no forwarded header is ever an identity. cf-connecting-ip
# is logged, never read as an identity; a peer that is public and not a proxy is the client with
# every header ignored; otherwise the client is the rightmost x-forwarded-for entry that is not
# itself a proxy. Measured on 3.5.457: 46 POSTs from one client with a different first
# x-forwarded-for entry each hit the 40/hour wall at request 35, so the limiter held, while the
# same forged entry returned 64.70.115.200 with _is_probe_ip TRUE through _client_ip.
FROM ghcr.io/mrb282020-dev/omega@sha256:a9aff03d0dd286e72564a6082bc2ea0d5f31197dab66077647103695bd840ec3
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ip_trust_458.py" -o /tmp/ip_trust_458.py && cd /app && python /tmp/ip_trust_458.py && cd /app/omega && grep -c '_ip_in_nets' api.py && grep -c 'VERSION = "3.5.458"' api.py && python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.458')"
