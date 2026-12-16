# version 3.5.467
# 3.5.467: the children get a clean environment and the API container stops running as root.
# Measured on 3.5.466: media_probe._run (ffmpeg/ffprobe/tesseract) and lw/leakwatch's git calls
# ran subprocess with no env= at all, so every child inherited the whole service environment -
# the same secret exposure the sandbox jail had, from three other doors - and the image ran as
# root, so any child could read /proc/<api>/environ regardless. Now each child gets a small fixed
# environment, and the process runs as uid 10001 with HOME and the state paths writable.
FROM ghcr.io/mrb282020-dev/omega@sha256:03a7f90d199e14128cd06aba97d36b888d4ba12423165d9f4ebbb4bc64fdb450
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p2a467.py" -o /tmp/p2a467.py && cd /app && python /tmp/p2a467.py
RUN cd /app/omega && grep -c 'env=_SAFE_ENV' media_probe.py && grep -c 'env=_SAFE_ENV' lw/leakwatch.py && grep -c 'VERSION = "3.5.467"' api.py && grep -c '_ROUTE_DECL' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.467')"
RUN set -eux; groupadd -g 10001 omega; useradd -u 10001 -g 10001 -m -d /home/omega -s /usr/sbin/nologin omega; mkdir -p /tmp/omega /app/data; chown -R 10001:10001 /app /tmp/omega /home/omega
ENV HOME=/home/omega PYTHONDONTWRITEBYTECODE=1
USER 10001
