# version 3.5.548
# Main 19 Dec 08:15. The flat build: 3.5.546's exact tree and runtime on a stock Python base.
#
# Every build until now was FROM the previous app image, so the ancestry grew with every deploy,
# the same files were copied over themselves, and any bad layer was inherited silently. This one
# starts from python:3.12-slim and copies the runtime out of the 3.5.546 image, so the new image
# has no app image anywhere in its ancestry.
#
# It carries NO code change on purpose: if it starts, the ancestry is exonerated and every future
# build is independent; if it does not, the fault is in what we copy and this is the clean room to
# bisect it in. The follow-on, once a flat build is proven, is to generate a real requirements.txt
# from this site-packages so the build no longer depends on an artifact for its dependencies.
FROM ghcr.io/mrb282020-dev/omega@sha256:1bcf2306d1ee75505d5d04e2ef66a502de8458256d4e03338ae5cd591a02040c AS app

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

RUN set -eux; mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "ecb780dafb17812dad574489c4af8379"; \
    grep -c 'VERSION = "3.5.546"' /app/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
