# version 3.5.489
# Two latency fixes that share an area but are measured separately:
#   1. the store had no connection reuse at all - every statement opened a new TLS connection to
#      a cross-region Neon endpoint through urllib - so one kept-alive connection per host now
#      serves every read, rebuilt only when a call actually fails;
#   2. /health rebuilt the provider chain and the pool capacity on every request (3 to 7 seconds
#      on a fresh container, while /ready answered in 0.04s from a cached verdict), so the state
#      is memoised for five seconds. The version string does not come from that cache.
# Built on the live 3.5.488 bytes; p_store489.py refuses any other base.
FROM ghcr.io/mrb282020-dev/omega@sha256:95b59dc9d8e606814dfd06e79fdd4b207750124d8ff051334828b6801ea1539a
USER root
COPY p_store489.py test_store489.py /tmp/omega-489/
RUN set -eux; cd /tmp/omega-489; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/dbdcf3e2c31a0c0174a07e3a76ce475c02c493b3/$f"; done
RUN set -eux; cd /app; python /tmp/omega-489/test_store489.py omega/api.py --baseline; python /tmp/omega-489/p_store489.py omega/api.py; python /tmp/omega-489/test_store489.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.489"' omega/api.py; python /tmp/omega-489/ci_guard.py /app /tmp/omega-489/ci_baseline.json
USER 10001
