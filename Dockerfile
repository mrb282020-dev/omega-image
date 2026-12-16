# version 3.5.491
# Re-cut of 3.5.490, which died at import: `_PROC_T0 = _time.time()` sat above the line that
# defines `_time`, so the container exited with a NameError before serving anything. Render kept
# 3.5.489 serving, so nothing broke for a customer, but the deploy reported success and the build
# was dead. The boot time is now filled lazily on the first slow request, and the import check
# below makes that class of bug impossible to ship again.
# Contents, unchanged from 490: per-statement store timing (one line per statement of 200ms or
# more, or any failure, plus a running total in the store diag), and the container identity in
# the slow-request line (HOSTNAME, pid, process start time).
# Built on the live 3.5.489 bytes; p_store491.py refuses any other base.
FROM ghcr.io/mrb282020-dev/omega@sha256:d180784cc037ee727677cb7911686549ccab3c2205ef7d4cb8287086116e757a
USER root
COPY p_store491.py test_store490.py /tmp/omega-491/
RUN set -eux; cd /tmp/omega-491; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-491/test_store490.py omega/api.py --baseline; python /tmp/omega-491/p_store491.py omega/api.py; python /tmp/omega-491/test_store490.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.491"' omega/api.py; python /tmp/omega-491/ci_guard.py /app /tmp/omega-491/ci_baseline.json
# Main 12:39: import the module that will ship, before the image exists. A module-level statement
# that uses a name defined further down the file fails here and nowhere else - which is exactly
# what killed 3.5.490 while every text-level check passed.
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
