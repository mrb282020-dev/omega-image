# version 3.5.485
# An office question - «مين رئيس وزراء إيطاليا دلوقتي» - was answered with a news headline that
# named nobody. A who-question about a post is now answered from a row only when the row puts a
# name where the post goes; headlines and post-echoes are rejected and the turn refuses honestly.
# The hunk was cut against the served 3.5.483 bytes and applies to the live 3.5.484 bytes with a
# 16-line offset; p_office485.py refuses any base other than the served 3.5.484 file.
FROM ghcr.io/mrb282020-dev/omega@sha256:22ea0c2f509b626cbb390dc3336a8cb446d2c17a981b1dd60ccbc5f76b1d7ef1
USER root
COPY p_office485.py test_office485.py /tmp/omega-485/
RUN set -eux; cd /tmp/omega-485; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/bdf5af8d79d8061a728d7ff4109174712658983a/$f"; done
RUN set -eux; cd /app; python /tmp/omega-485/test_office485.py omega/api.py --baseline; python /tmp/omega-485/p_office485.py omega/api.py; python /tmp/omega-485/test_office485.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.485"' omega/api.py; python /tmp/omega-485/ci_guard.py /app /tmp/omega-485/ci_baseline.json
USER 10001
