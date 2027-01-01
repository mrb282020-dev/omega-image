# version 3.5.755
# The image is built from this repo, not from a previous app image.
#
# What changed and why: until 3.5.549 every build started FROM the previous app image, copied
# the app over itself, and inherited whatever was in that image's layers - including the
# dependencies, which existed only there and nowhere in this repo. Five deploys died on that
# chain for reasons nothing in the repo could explain. This Dockerfile removes the chain: a
# stock python:3.12-slim, the dependencies from requirements.lock, the app from app/.
#
# What it deliberately does not do:
#   - it does not pin an md5 of api.py. A build that only passes when one file's bytes match a
#     constant cannot build the next version without editing the constant, and tells you
#     nothing about whether the image is correct.
#   - it does not install the app as a package. /app/omega is imported from /app, which is
#     also how the site runs today. The old omega-ai==0.2.0 artifact in site-packages is gone
#     with it; it was a second copy of the app at a version nobody was serving.
#
# Version rule: the first line names the version, .github/workflows/build.yml takes the image
# tag from it, and .github/workflows/verify.yml fails if omega.api.VERSION disagrees with it.

FROM python:3.12-slim AS base

ENV LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=10000 \
    HOME=/home/omega \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Dependencies first, so a source change does not re-resolve them.
COPY requirements.lock /tmp/requirements.lock
RUN set -eux; \
    pip install --no-cache-dir -r /tmp/requirements.lock; \
    rm -f /tmp/requirements.lock

# The served tree, and nothing else: no api.py.orig, no api.py.pre-*, no build/lib, no
# egg-info. The source of truth for what runs is this directory.
COPY app/ /app/

RUN set -eux; \
    mkdir -p /home/omega; \
    chown -R 10001:10001 /app /home/omega; \
    python -c "import py_compile; py_compile.compile('/app/omega/api.py', cfile='/tmp/api.pyc', doraise=True)"; \
    rm -f /tmp/api.pyc; \
    cd /app && python -c "import omega.api as m; print('image imports, version', m.VERSION, 'routes', len(m._ROUTE_DECL))"

# Test stage. Not part of the shipped image: `docker build --target test`.
FROM base AS test
USER root
COPY requirements-dev.txt /tmp/requirements-dev.txt
RUN set -eux; pip install --no-cache-dir -r /tmp/requirements-dev.txt; rm -f /tmp/requirements-dev.txt
COPY pytest.ini /app/pytest.ini
COPY tests /app/tests
# 3.5.750: tests/test_browser_gate.py imports browser_app, which sits at the repo root. Without
# it the whole browser gate fails inside the image with ModuleNotFoundError - eleven red tests in
# the only place they run. The file is the browser service's app, a few KB, and shipping it costs
# nothing; a gate that cannot import what it guards is not a gate.
COPY browser_app.py /app/browser_app.py
COPY Dockerfile requirements.lock /app/build-info/
USER 10001
CMD ["python", "-m", "pytest", "-q"]

# The shipped image. Same WORKDIR, USER and CMD as the image that is live, with one
# --no-server-header instead of five copies of it.
FROM base AS app
WORKDIR /app
USER 10001
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import os,sys,urllib.request; port=os.environ.get('PORT','10000'); sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+port+'/health', timeout=4).status == 200 else 1)"
CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header"]
