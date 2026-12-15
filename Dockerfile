# version 3.5.430
# Base is the LIVE image pinned by digest; every gate is computed from the bytes we serve.
# 3.5.418 base db355206 -> 424 -> 425 -> 426 -> stamp 3.5.426 = 06fa97d9 (the deployed 426 bytes,
# reproduced exactly) -> 427 -> 429 -> stamp 3.5.429 = dc803760 (the deployed 429 bytes, reproduced
# exactly) -> 430 leg order -> 430 gave-up log -> stamp 3.5.430 = the file that ships.
FROM ghcr.io/mrb282020-dev/omega@sha256:f512392686b8d4789655e3113cba0e9dcc35a182f3eae77453b9041edd0a7239
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends patch ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /app/omega; \
    fetch() { python -c "import urllib.request,sys;u='https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/'+sys.argv[1]+'?v=430a';open('/tmp/'+sys.argv[1],'wb').write(urllib.request.urlopen(u,timeout=60).read())" "$1"; python -c "import hashlib,sys;h=hashlib.md5(open('/tmp/'+sys.argv[1],'rb').read()).hexdigest();print('patch',sys.argv[1],h);sys.exit(0 if h==sys.argv[2] else 1)" "$1" "$2"; }; \
    tree() { python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('tree',h);sys.exit(0 if h==sys.argv[1] else 1)" "$1"; }; \
    python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('base 418 md5',h);sys.exit(0 if h=='db3552064c55784a1d3fe2ed9498d151' else 1)"; \
    fetch api-3.5.424-ctx-split.patch cd735d1d6c40b5cbfffb356a9cb89272; patch -p1 --dry-run < /tmp/api-3.5.424-ctx-split.patch; patch -p1 < /tmp/api-3.5.424-ctx-split.patch; tree 8f52f62ca261934dd79ee32e3029dc11; \
    fetch api-3.5.425-guards.patch f184151214b8f0b67087c3ad91f59ccd; patch -p1 --dry-run < /tmp/api-3.5.425-guards.patch; patch -p1 < /tmp/api-3.5.425-guards.patch; tree 9e371e31f0f07cfcc2b79587dfe3f024; \
    fetch api-3.5.426-content-guards.patch 4979778ce78d5095206340a8ef31cdb3; patch -p1 --dry-run < /tmp/api-3.5.426-content-guards.patch; patch -p1 < /tmp/api-3.5.426-content-guards.patch; tree 87bb515a2d80832ce347ceb5e2ce7356; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.426"/' api.py; tree 06fa97d99851cda0485e509a59bc1fc8; \
    fetch api-3.5.427-instrumented-live.patch 4f533d45e6fd4561a838b79984df10bf; patch -p1 --dry-run < /tmp/api-3.5.427-instrumented-live.patch; patch -p1 < /tmp/api-3.5.427-instrumented-live.patch; tree 861de2d9cdfc9a47bed6d025a9092504; \
    fetch api-3.5.429-numbers-intent.patch 8e852a010a8ab01aba75e9482569e9b9; patch -p1 --dry-run < /tmp/api-3.5.429-numbers-intent.patch; patch -p1 < /tmp/api-3.5.429-numbers-intent.patch; tree d22a0487a502d07669d7154ec2c4e388; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.429"/' api.py; tree dc80376067bfd54e5045b0aa8097f159; \
    fetch api-3.5.430-leg-order.patch b193105a60b9294c53c8b49e61e3ea58; patch -p1 --dry-run < /tmp/api-3.5.430-leg-order.patch; patch -p1 < /tmp/api-3.5.430-leg-order.patch; tree 24c0a18ef0049f856bc62d4803e69bbf; \
    fetch api-3.5.430-gave-up-log.patch 4f09680a740017969037ec8078d2e608; patch -p1 --dry-run < /tmp/api-3.5.430-gave-up-log.patch; patch -p1 < /tmp/api-3.5.430-gave-up-log.patch; tree 3afd560bbbfb479c892813497eb10898; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.430"/' api.py; \
    grep -c 'VERSION = "3.5.430"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.430')"; \
    tree 79b440e2b9b90912d1df03a813ceddf4
