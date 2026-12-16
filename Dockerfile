# version 3.5.501
# The dry gate holds for 30 seconds instead of 120 (Main 15:09), on top of 3.5.500.
# 3.5.500 made _pool_dry() re-check the state the gate stands for, so a long window buys
# nothing: if the providers recover the gate clears on the next call anyway, and the only thing
# 120 seconds adds is refusing customers after a recovery the check already noticed. What the
# gate is still for is not hammering a provider that just failed, and that job takes seconds.
# Separate commit from 3.5.500 on purpose, so if anything moves we know which change did it.
FROM ghcr.io/mrb282020-dev/omega@sha256:f46f3283ee851c8684837620b80ba86dfb49140d16b142d189e3d1f362ab4a56
USER root
COPY p_gate30.py test_gate30.py /tmp/omega-501/
RUN set -eux; cd /tmp/omega-501; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-501/test_gate30.py omega/api.py; python /tmp/omega-501/p_gate30.py omega/api.py; python /tmp/omega-501/test_gate30.py omega/api.py; python /tmp/omega-500/test_dry500.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.501"' omega/api.py; python /tmp/omega-501/ci_guard.py /app /tmp/omega-501/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
