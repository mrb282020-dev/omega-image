# version 3.5.490
# Two fields of measurement, no behaviour change:
#   1. every store statement is timed - one log line per statement of 200ms or more, or any
#      failure, plus a running total in the store diag - so a turn's store time is a sum
#      instead of an inference from a model-shaped turn number;
#   2. the slow-request line carries the container that served it (Render's HOSTNAME, the pid
#      and the process start time), so a lingering old instance after a deploy can be told
#      apart from the new one.
# Built on the live 3.5.489 bytes; p_store490.py refuses any other base.
FROM ghcr.io/mrb282020-dev/omega@sha256:d180784cc037ee727677cb7911686549ccab3c2205ef7d4cb8287086116e757a
USER root
COPY p_store490.py test_store490.py /tmp/omega-490/
RUN set -eux; cd /tmp/omega-490; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-490/test_store490.py omega/api.py --baseline; python /tmp/omega-490/p_store490.py omega/api.py; python /tmp/omega-490/test_store490.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.490"' omega/api.py; python /tmp/omega-490/ci_guard.py /app /tmp/omega-490/ci_baseline.json
USER 10001
