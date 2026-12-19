# version 3.5.549
# Main 19 Dec 08:22. The separating test: w3-07 (the tree that failed twice as 3.5.547) on the
# flat base that started first time as 3.5.548.
#
# One variable changes from 3.5.548. The base stays python:3.12-slim with the runtime copied out
# of an image that has started; the only new thing is the app file itself. If this starts, the
# fault in 547 was in the ancestry we removed. If it does not, the fault is in the w3-07 tree and
# we bisect the tree, not the platform.
#
# Unlike 3.5.548, VERSION moves with the tag: the app must be able to say which build it is.
FROM ghcr.io/mrb282020-dev/omega@sha256:b73096f0a61979b8b99f922c5be7231da34d443ddeed653aa04ec056a856383e AS app

FROM python:3.12-slim

ENV LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=10000 \
    HOME=/home/omega \
    PYTHONDONTWRITEBYTECODE=1

COPY --from=app /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=app /usr/local/bin /usr/local/bin
COPY --from=app /app /app

# The one change. The copied tree brings 546's api.py; this replaces it with w3-07's, and the
# stale bytecode beside it goes too so nothing can quietly import the old file.
COPY api_3.5.549.py /app/omega/api.py

RUN set -eux; rm -rf /app/omega/__pycache__/api.*; mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "16c3c8dc0bb561c55da5d5f8634c5abd"; \
    grep -c 'VERSION = "3.5.549"' /app/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
