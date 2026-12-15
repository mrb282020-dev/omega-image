# version 3.5.426
# 3.5.426: the base is the LIVE image, pinned by digest, not a 133-step rebuild.
# Measured 15 Dec 06:57: the same Dockerfile produced a different tree on a later run
# (424 tree md5 b43257e4 in the build vs 33b4fc04 locally) because the base is rebuilt from
# fetched scripts every time. The gates below are computed from the bytes the running service
# actually serves: base db3552064c55784a1d3fe2ed9498d151 is /app/omega/api.py inside the
# image Render has live (dep-dcgbqgks728c73cgi9p0, index sha256:f5123926...).
FROM ghcr.io/mrb282020-dev/omega@sha256:f512392686b8d4789655e3113cba0e9dcc35a182f3eae77453b9041edd0a7239
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends patch ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /app/omega; \
    python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('base 418 md5',h);sys.exit(0 if h=='db3552064c55784a1d3fe2ed9498d151' else 1)"; \
    for spec in \
      "api-3.5.424-ctx-split.patch|cd735d1d6c40b5cbfffb356a9cb89272|8f52f62ca261934dd79ee32e3029dc11" \
      "api-3.5.425-guards.patch|f184151214b8f0b67087c3ad91f59ccd|9e371e31f0f07cfcc2b79587dfe3f024" \
      "api-3.5.426-content-guards.patch|4979778ce78d5095206340a8ef31cdb3|87bb515a2d80832ce347ceb5e2ce7356"; do \
      name="${spec%%|*}"; rest="${spec#*|}"; want="${rest%%|*}"; tree="${rest#*|}"; \
      python -c "import urllib.request,sys;u='https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/'+sys.argv[1]+'?v=426live';open('/tmp/'+sys.argv[1],'wb').write(urllib.request.urlopen(u,timeout=60).read())" "$name"; \
      python -c "import hashlib,sys;h=hashlib.md5(open('/tmp/'+sys.argv[1],'rb').read()).hexdigest();print('patch',sys.argv[1],h);sys.exit(0 if h==sys.argv[2] else 1)" "$name" "$want"; \
      patch -p1 --dry-run < "/tmp/$name"; \
      patch -p1 < "/tmp/$name"; \
      python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('tree after',sys.argv[1],h);sys.exit(0 if h==sys.argv[2] else 1)" "$name" "$tree"; \
    done; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.426"/' api.py; \
    grep -c 'VERSION = "3.5.426"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.426')"
