# version 3.5.510
# Cloudflare Workers AI is back in the pool (Main 17:44), on top of 3.5.509. 3.4.295 removed the
# leg for good after a 401 on the model slug; the dashboard shows 0 of 10,000 free neurons a day
# spent, and the playground answered @cf/meta/llama-3.3-70b-instruct-fp8-fast with "okok".
FROM ghcr.io/mrb282020-dev/omega@sha256:a8e6166979383bc2244ecdd2411fb1b0373d951e37114d23f1285043bf9ea99c
USER root
COPY p_cf510.py test_cf510.py /tmp/omega-510/
RUN set -eux; cd /tmp/omega-510; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/423bbde/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-510/test_cf510.py omega/api.py; python /tmp/omega-510/p_cf510.py omega/api.py; python /tmp/omega-510/test_cf510.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.510"' omega/api.py; python /tmp/omega-510/ci_guard.py /app /tmp/omega-510/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
