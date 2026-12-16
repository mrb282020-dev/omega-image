# version 3.5.465
# 3.5.465: the local sandbox jail is gone. A snippet runs in the separate sandbox service or it
# does not run at all: any failure there is a refusal that names the sandbox, never a quiet
# subprocess inside this container as root (whose scrubbed env did not stop a child reading
# /proc/<api pid>/environ and every service secret with it). The result carries
# sandbox="remote"|"refused" and one log line per call.
FROM ghcr.io/mrb282020-dev/omega@sha256:a97160f8767875f9526bdc7add84ef4eb45d9ea0fca05a477f2b21dba83ea8c8
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/sbx465.py" -o /tmp/sbx465.py && cd /app && python /tmp/sbx465.py && cd /app/omega && grep -c 'path=remote' sandbox.py && grep -c 'The sandbox is unavailable right now' sandbox.py && grep -c 'subprocess' sandbox.py || true
RUN cd /app/omega && grep -c 'VERSION = "3.5.465"' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','sandbox.py')];print('two files parse 3.5.465')" && ! grep -q subprocess sandbox.py && echo 'local jail gone'
