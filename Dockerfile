# version 3.5.554
# Main 19 Dec 08:55. The chat's own link, dead on arrival.
#
# The end-to-end test on 3.5.553 found the second half of the same defect: _chat_build_reply
# stored the job with no owner at all, so _cl_job_readable answered 404 to the visitor on the
# first poll. The chat's «ببني الموقع» link was never readable, not even for the four seconds the
# /api/codelab/build path managed. The bridge now records the signed session, or the signed
# visitor id, exactly as the build route does, and 3.5.553's worker merge keeps it across the
# build.
#
# Same flat base, stale api copies stripped, nothing else changes.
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

COPY api_3.5.554.py /app/omega/api.py

RUN set -eux; \
    rm -rf /app/omega/__pycache__/api.*; \
    rm -f /app/omega/api.py.orig /app/omega/api.py.pre-3.5.*; \
    rm -rf /app/build/lib/omega; \
    mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "42d971a9f4bd63366a27be14d0a688ce"; \
    grep -c 'VERSION = "3.5.554"' /app/omega/api.py; \
    test ! -e /app/omega/api.py.orig; test ! -e /app/build/lib/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
