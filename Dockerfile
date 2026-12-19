# version 3.5.550
# Main 19 Dec 08:29. The two carried pieces on the base that has now started twice.
#
# 1. p431: the steps rule in the answer prompt, in Omar's own approved wording, with the
#    prohibition as part of the sentence because a rule that only describes the preferred shape
#    was ignored once already. Plus the product-number exception: «سعر ايفون 15 كام؟» was read as
#    a stated price of 15 because 15 is >= 10, the same shape as the karat exception.
# 2. The refusal in front of a bare source line: when the claim was the whole answer and only
#    «المصدر: ويكيداتا — ...» survived, the visitor read a fragment. It now reads as a sentence
#    that refuses and then gives the source.
#
# Same flat base as 3.5.549 (python:3.12-slim, runtime copied out of an image that starts), and
# the stale copies of the app are stripped in the same commit: a second api.py at version 0.6.5
# or a .pre-3.5.412 sitting in the image is something someone reads at 2am and believes.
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

COPY api_3.5.550.py /app/omega/api.py

RUN set -eux; \
    rm -rf /app/omega/__pycache__/api.*; \
    rm -f /app/omega/api.py.orig /app/omega/api.py.pre-3.5.*; \
    rm -rf /app/build/lib/omega; \
    mkdir -p /home/omega; chown 10001:10001 /home/omega; \
    test "$(md5sum /app/omega/api.py | cut -d' ' -f1)" = "006522c6f1de76281748e7567384f23c"; \
    grep -c 'VERSION = "3.5.550"' /app/omega/api.py; \
    test ! -e /app/omega/api.py.orig; test ! -e /app/build/lib/omega/api.py; \
    python -m py_compile /app/omega/api.py; \
    cd /app && python -c "import omega.api as m; print('flat build imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

WORKDIR /app
USER 10001
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
