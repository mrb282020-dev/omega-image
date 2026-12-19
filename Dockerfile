# version 3.5.553
# Main 19 Dec 08:50. The job record keeps its owner across the build.
#
# _cl_build_worker built a fresh record and replaced the one the request wrote, so "own" - who
# may read the job - vanished the moment the build finished. _cl_job_readable then answered 404
# to the visitor who asked for the page: measured live, 200 building, 200 building, 404 six
# seconds later, with the visitor's own cookie on their own job. The chat's «ببني الموقع» link
# worked for four seconds and then said not found, which is worse than a refusal because it
# looks like success. The worker now starts from the stored record and merges into it.
#
# Same flat base as 3.5.549 to 3.5.551, stale api copies stripped, nothing else changes.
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

COPY api_3.5.553.py /app/omega/api.py

RUN set -eux; \
    rm -rf /app/omega/__pycache__/api.*; \
    rm -f /app/omega/api.py.orig /app/omega/api.py.pre-3.5.*; \
    rm -rf /app/build/lib/omega; \
    mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "e98c0159123edbf6db01be49bb53c088"; \
    grep -c 'VERSION = "3.5.553"' /app/omega/api.py; \
    test ! -e /app/omega/api.py.orig; test ! -e /app/build/lib/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
