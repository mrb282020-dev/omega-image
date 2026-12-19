# version 3.5.551
# Main 19 Dec 08:39. A security fix, nothing else.
#
# A single non-ASCII byte in the x-omega-harness header made secrets.compare_digest raise, the
# middleware swallowed it, and the request fell through to eleven /selftest routes with no gate
# of their own: the account table, provider and key state, and the pool were readable by anyone.
# The same key also reached /diagnostics, where gh_publish, gh_write and cf_write create repos,
# write to them and deploy workers. This image closes that and changes nothing else.
#
# Same flat base as 3.5.549 and 3.5.550, with the stale api copies stripped as before.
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

COPY api_3.5.551_sec.py /app/omega/api.py

RUN set -eux; \
    rm -rf /app/omega/__pycache__/api.*; \
    rm -f /app/omega/api.py.orig /app/omega/api.py.pre-3.5.*; \
    rm -rf /app/build/lib/omega; \
    mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "be75079e522655f6c9fe07f01c87b100"; \
    grep -c 'VERSION = "3.5.551"' /app/omega/api.py; \
    test ! -e /app/omega/api.py.orig; test ! -e /app/build/lib/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
