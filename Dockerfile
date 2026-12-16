# version 3.5.500
# The give-up fix (Main 15:05-15:09), on top of the 3.5.499 style build.
# One real provider failure at 12:58:57 set a 120-second dry gate, and _pool_dry() trusted the
# gate without looking at the providers again - so the next three plain questions at 13:00:47,
# 13:00:52 and 13:00:56 were answered with the gave-up line in 1.77-2.21s with leg=/ and
# cooling_models=0. _pool_dry now re-checks the state the gate stands for, clears the gate when
# that state has recovered, and WC040 carries dry_gate_s so the two numbers can never disagree.
# The same fix closes the second door: _empty_retry() calls _pool_dry() and returned an empty
# answer that the caller turned into the same gave-up line.
# No capacity change in this build; the 120 -> 30 second gate is a separate commit.
FROM ghcr.io/mrb282020-dev/omega@sha256:4925400e0d9a6bad249cdb5e3de832679186e2fa131b3fa80f46e159b1422e80
USER root
COPY p_dry500.py test_dry500.py /tmp/omega-500/
RUN set -eux; cd /tmp/omega-500; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-500/test_dry500.py omega/api.py; python /tmp/omega-500/p_dry500.py omega/api.py; python /tmp/omega-500/test_dry500.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.500"' omega/api.py; python /tmp/omega-500/ci_guard.py /app /tmp/omega-500/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
