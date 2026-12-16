# version 3.5.468
# 3.5.468: the last bare spawn site is closed and the build now carries a rule set.
# _media_has_video ran ffprobe with no env= (the whole service environment) and no protocol
# whitelist, so a video upload handed ffprobe every secret and let it open more than the file it
# was given. Both fixed. And the build now fails on: a function defined twice, a new raw urlopen,
# a new `except Exception: pass` - with the file and line of each, against a recorded baseline.
FROM ghcr.io/mrb282020-dev/omega@sha256:a86db03e88b24ae4d7ce37fb202ead8e0e116d2ef783ecdc4f70ba92adfdd82b
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a468.py" -o /tmp/p3a468.py && cd /app && python /tmp/p3a468.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c '_protocol_whitelist' api.py && grep -c 'env=_CHILD_ENV' api.py && grep -c 'VERSION = "3.5.468"' api.py && grep -c '_ROUTE_DECL' api.py && grep -c 'env=_SAFE_ENV' media_probe.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.468')"
USER 10001
# (rebuild: the first attempt raced the raw.githubusercontent cache for ci_guard.py)
