# version 3.5.455
# Base is the LIVE image pinned by digest; every gate is computed from the bytes we serve.
# 3.5.418 db355206 -> 424 -> 425 -> 426 -> stamp 3.5.426 = 06fa97d9 (deployed 426 bytes)
# -> 427 -> 429 -> stamp 3.5.429 = dc803760 (deployed 429 bytes) -> 430 = 24c0a18e
# -> [reference check: 431 on the 430-only tree = 47be2293, Main's own number]
# -> gave-up log = 3afd560b -> 431 = 58505d92 -> 432 = aebd083d -> 433 = b5bbb978 -> 434 = e9d353b3 -> 435 = dea184e19559014d456a3472cd8aa6f6 -> stamp 3.5.435 = d00e8c7d64fbc7d5800752427b4612b7, the file that ships.
# 431's reference differs from ours only because our tree also carries the gave-up line, which
# the patch agent did not have when it generated 431. The reference check above proves the 431
# patch content is byte-identical to that reference on the tree it was built against.
FROM ghcr.io/mrb282020-dev/omega@sha256:f512392686b8d4789655e3113cba0e9dcc35a182f3eae77453b9041edd0a7239
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends patch ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /app/omega; \
    fetch() { python -c "import urllib.request,sys;u='https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/'+sys.argv[1]+'?v=449a';open('/tmp/'+sys.argv[1],'wb').write(urllib.request.urlopen(u,timeout=60).read())" "$1"; python -c "import hashlib,sys;h=hashlib.md5(open('/tmp/'+sys.argv[1],'rb').read()).hexdigest();print('patch',sys.argv[1],h);sys.exit(0 if h==sys.argv[2] else 1)" "$1" "$2"; }; \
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
    fetch api-3.5.431-groq-keys.patch 5109e31fbb3039033c9a4ce7e1767aae; \
    cp api.py /tmp/ref430.py; cd /tmp; patch -p1 -d /tmp --dry-run < /tmp/api-3.5.431-groq-keys.patch >/dev/null 2>&1 || true; mkdir -p /tmp/refdir; cp /tmp/ref430.py /tmp/refdir/api.py; cd /tmp/refdir; patch -p1 < /tmp/api-3.5.431-groq-keys.patch; python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('431 reference on the 430-only tree',h);sys.exit(0 if h=='47be2293cdf60f4e903946f9dc77a8dd' else 1)"; \
    fetch api-3.5.432-stages.patch c8d5ae44204d9444786e828459d5acad; patch -p1 < /tmp/api-3.5.432-stages.patch; python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('432 reference on the 431-only tree',h);sys.exit(0 if h=='bd759cebbb9c29999784602c01307eec' else 1)"; \
    fetch api-3.5.433-flatten.patch c6f1da0b1574d65795bd95fc79eff9f3; patch -p1 < /tmp/api-3.5.433-flatten.patch; python -c "import hashlib,sys;h=hashlib.md5(open('api.py','rb').read()).hexdigest();print('433 reference on the 432-only tree',h);sys.exit(0 if h=='23092393bda8ecea0d848ac793a7ce5f' else 1)"; cd /app/omega; \
    fetch api-3.5.430-gave-up-log.patch 4f09680a740017969037ec8078d2e608; patch -p1 --dry-run < /tmp/api-3.5.430-gave-up-log.patch; patch -p1 < /tmp/api-3.5.430-gave-up-log.patch; tree 3afd560bbbfb479c892813497eb10898; \
    patch -p1 --dry-run < /tmp/api-3.5.431-groq-keys.patch; patch -p1 < /tmp/api-3.5.431-groq-keys.patch; tree 58505d9267874e3e7c8d3c5a0006e774; \
    patch -p1 --dry-run < /tmp/api-3.5.432-stages.patch; patch -p1 < /tmp/api-3.5.432-stages.patch; tree aebd083d3b9e3e7362b41a0adddce4a9; \
    patch -p1 --dry-run < /tmp/api-3.5.433-flatten.patch; patch -p1 < /tmp/api-3.5.433-flatten.patch; tree b5bbb9787e293a8e40364c5ad4da7bf8; \
    fetch api-3.5.434-search-and-gaveup.patch e43c8ad2cc21b94bcc0b6a355fc3e89d; patch -p1 --dry-run < /tmp/api-3.5.434-search-and-gaveup.patch; patch -p1 < /tmp/api-3.5.434-search-and-gaveup.patch; tree e9d353b3c7708b9086eae0c0f4b44230; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.434"/' api.py; tree 575c1a6151f819581a625c528e198c20; \
    fetch api-3.5.435-hedge-434base.patch f52671c3058c3f76a6ce7def858c58f2; patch -p1 --dry-run < /tmp/api-3.5.435-hedge-434base.patch; patch -p1 < /tmp/api-3.5.435-hedge-434base.patch; tree 541a0c86a388a0e68e35ed898371c8b9; \
    fetch api-3.5.435b-gaveup-counter.patch 28606de247177d4f605aba0849a98b9d; patch -p1 --dry-run < /tmp/api-3.5.435b-gaveup-counter.patch; patch -p1 < /tmp/api-3.5.435b-gaveup-counter.patch; tree ee2ab4f6e2f3cc056f68a9de5dea218b; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.436"/' api.py; tree d1c04f2fbe82053232156afc8281ac6b; \
    fetch P4-437-cookie-sign.diff 87fe0acebed612ccb2c05237e2b8cbfe; cd /app; patch -p1 --dry-run < /tmp/P4-437-cookie-sign.diff; patch -p1 < /tmp/P4-437-cookie-sign.diff; cd /app/omega; tree 0580210a320b15490e6a90912eaf54b8; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.437"/' api.py; \
    grep -c 'VERSION = "3.5.437"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.437')"; \
    tree c010d2bf9298aa5c73a3ae2e4ffcf193; \
    fetch api-3.5.438-memory-identity.patch cd270785d999608e0983aed8d2e22ff1; patch -p1 --dry-run < /tmp/api-3.5.438-memory-identity.patch; patch -p1 < /tmp/api-3.5.438-memory-identity.patch; tree be23a4c04ddffa0bfaa2b8c2f591f927; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.438"/' api.py; \
    grep -c 'VERSION = "3.5.438"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.438')"; \
    tree 86cd8df48631a2ec01e9e9ddf7349520; \
    fetch api-3.5.439-memory-recall.patch 6cf594417a11d3bcdc62572c79a170a0; patch -p1 --dry-run < /tmp/api-3.5.439-memory-recall.patch; patch -p1 < /tmp/api-3.5.439-memory-recall.patch; tree 9bc015ba57d2414fad76b68400cb600a; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.439"/' api.py; \
    grep -c 'VERSION = "3.5.439"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.439')"; \
    tree 2aaae2790e6d491d7eb75daaf277dcb4; \
    fetch api-3.5.440-plan-cap.patch 0bba650c8979735f516349f372a595e2; patch -p1 --dry-run < /tmp/api-3.5.440-plan-cap.patch; patch -p1 < /tmp/api-3.5.440-plan-cap.patch; tree 7d36013034be2d1bcb11ec52f305baf3; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.440"/' api.py; \
    grep -c 'VERSION = "3.5.440"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.440')"; \
    tree 5e29f4a9f98192168719790ed4cadd0d; \
    fetch READY-process-441.diff 53bdfeedd7613558fa921d840b0d66fe; cd /app; patch -p1 --dry-run < /tmp/READY-process-441.diff; patch -p1 < /tmp/READY-process-441.diff; cd /app/omega; tree b12cbb68f81daf4bf03550e9de0efb23; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.441"/' api.py; \
    grep -c 'VERSION = "3.5.441"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.441')"; \
    tree 0a709f8383ed93ef02b8f438daf3c78e; \
    fetch match-guard-442.diff 1390bb4a64929a5f98cf815b2ef18f96; cd /app; patch -p1 --dry-run < /tmp/match-guard-442.diff; patch -p1 < /tmp/match-guard-442.diff; cd /app/omega; tree dd190ec0e8bb6d268dfb21403bd125f7; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.442"/' api.py; \
    grep -c 'VERSION = "3.5.442"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.442')"; \
    tree 3e9cd2c44742b40e0bf87500d3dde1f2; \
    cd /app; fetch READY-v2-on-442-p1.diff 9f7fc5d25ec08dd3ba4b7770a8e5c1b4; patch -p1 --dry-run < /tmp/READY-v2-on-442-p1.diff; patch -p1 < /tmp/READY-v2-on-442-p1.diff; cd /app/omega; tree badfa1705d4a6b2a0e4005543b0a73cd; \
    cd /app; fetch 447-price-guard-on-v2.diff d11145533f7896665308564c862f737b; patch -p1 --dry-run < /tmp/447-price-guard-on-v2.diff; patch -p1 < /tmp/447-price-guard-on-v2.diff; cd /app/omega; tree bcd32b026f57200c2a10b26be750d216; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.447"/' api.py; \
    grep -c 'VERSION = "3.5.447"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.447')"; \
    tree cbc4f02642165a2cd655d268810ed02a; \
    cd /app; fetch 448-fx-name-guard.diff e3d78fa36d31e2b16cc56281147c071c; patch -p1 --dry-run < /tmp/448-fx-name-guard.diff; patch -p1 < /tmp/448-fx-name-guard.diff; cd /app/omega; tree 13b1042e62bb2b0eeb5d455b77ea5ae9; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.448"/' api.py; \
    grep -c 'VERSION = "3.5.448"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.448')"; \
    tree de5f93b11e101bf60d92b1747e56a124; \
    cd /app; fetch image-input-3.5.449.diff 28ce68b0b2a77cdc688b6dacdfdb1767; patch -p1 --dry-run < /tmp/image-input-3.5.449.diff; patch -p1 < /tmp/image-input-3.5.449.diff; cd /app/omega; tree 862ea0f8b3cda23c22fbea9e74fe3d71; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.449"/' api.py; \
    grep -c 'VERSION = "3.5.449"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.449')"; \
    tree d2367a88ead875af87c86497e8a668b1; \
    cd /app; fetch 37-small-type.py 855992dc3029410c34a0990f44e107d0; cd /app/omega; python /tmp/37-small-type.py api.py; tree e63154adbd503e2b3b411a943946c50c; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.450"/' api.py; \
    grep -c 'VERSION = "3.5.450"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.450')"; \
    tree b9899fcef187fa1b44c96cfcfd4f85be; \
    cd /app; fetch 38-gate-full-bleed.py e52339fd93007bd3c340b8da09be4031; cd /app/omega; python /tmp/38-gate-full-bleed.py api.py; tree 218ef61dd71e76619515dd2bb203ac63; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.451"/' api.py; \
    grep -c 'VERSION = "3.5.451"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.451')"; \
    tree 21a8e012d1267c1b20ca88de2a9b9f2e; \
    cd /app; fetch tools_387_standalone.py 6c7ff871c258e3bca363ea7b8c95e68d; fetch tools_cap_389.py 533fb6a7ec8d6d5634e64dfb050de2fe; python /tmp/tools_387_standalone.py; python /tmp/tools_cap_389.py; cd /app/omega; tree 20ab884ca1f654b6c9d529da3073251d; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.452"/' api.py; \
    grep -c 'VERSION = "3.5.452"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.452')"; \
    tree 1db07074ea1c3754677670d3002b1b3f; \
    cd /app; fetch 449-hunk-news.diff 11097976b5eb606e53e5c2a748c079ea; patch -p1 --dry-run < /tmp/449-hunk-news.diff; patch -p1 < /tmp/449-hunk-news.diff; cd /app/omega; tree 8d787304618459761b5344e4acbc52cf; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.453"/' api.py; \
    grep -c 'VERSION = "3.5.453"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.453')"; \
    tree 76f3ddcdc08cf98f0ff8188148d31d5c; \
    cd /app; fetch 449-hunk-sm004.diff ecbbfb8aec83aec01ed555a2b7389ee8; patch -p1 --dry-run < /tmp/449-hunk-sm004.diff; patch -p1 < /tmp/449-hunk-sm004.diff; cd /app/omega; tree 6722ace61a368b4e216fafbf10280f91; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.454"/' api.py; \
    grep -c 'VERSION = "3.5.454"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.454')"; \
    tree 33d5a74ae0d4991e11d5895cd64ec1d1; \
    cd /app; fetch 449-hunk-petrol.diff d7f3d697b593c688d39d3b904eee183a; patch -p1 --dry-run < /tmp/449-hunk-petrol.diff; patch -p1 < /tmp/449-hunk-petrol.diff; cd /app/omega; tree 51803201295d51ce0e11af9f6ea9faa0; \
    sed -i -E 's/^VERSION = "3\.5\.[0-9]+"/VERSION = "3.5.455"/' api.py; \
    grep -c 'VERSION = "3.5.455"' api.py; \
    python -c "import ast;ast.parse(open('api.py',encoding='utf-8').read());print('api parses 3.5.455')"; \
    tree d4d86c1aab1540fc767042a9d85de2c4
