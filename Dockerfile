# version 3.5.466
# 3.5.466: the same sandbox change as 3.5.465, built on the RIGHT base. 3.5.465 was built FROM the
# 3.5.460 image by mistake, which would have dropped Phase 1 (the route declarations, the default
# deny and the per-identity limits) on deploy. It was never deployed; this one is FROM 3.5.464.
# The local jail is gone: a snippet runs in the separate sandbox service or it does not run at
# all, and any failure there is a refusal that names the sandbox. The result carries
# sandbox="remote"|"refused" and one log line per call.
FROM ghcr.io/mrb282020-dev/omega@sha256:23b49c726fff9c3047de73596ab42f9b27f4aabaf0dce365bfd83a2084e6e4f4
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/sbx465.py" -o /tmp/sbx465.py && cd /app && python /tmp/sbx465.py
RUN cd /app/omega && grep -c 'path=remote' sandbox.py && grep -c 'The sandbox is unavailable right now' sandbox.py && grep -c '_ROUTE_DECL' api.py && grep -c 'VERSION = "3.5.466"' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','sandbox.py')];print('two files parse 3.5.466')" && ! grep -q subprocess sandbox.py && echo 'local jail gone, phase1 intact'
