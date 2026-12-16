# version 3.5.502
# The client's own name reaches the page (Main 15:28), on top of 3.5.501.
# The build spec for «مطعم فول وطعمية النيل» carried the name in its own name field, and the page
# still shipped titled «صفحتك»: _cl_name_guarded only accepted a name that also appeared in
# _prompt, and a build spec has no _prompt at all. A spec that carries a name keeps it; the
# category test stays, because it exists to reject a brief's clause mistaken for a name.
# The test embeds the real stored spec (KV clspec-2a79cf679555585a.txt), so it fails on the
# 3.5.501 bytes and passes on these.
FROM ghcr.io/mrb282020-dev/omega@sha256:ffa810fdbbc3b78382b6ef89bad008c13edf9790c26d43d313c9f2804cf46540
USER root
COPY p_name502.py test_name502.py /tmp/omega-502/
RUN set -eux; cd /tmp/omega-502; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-502/test_name502.py omega/api.py; python /tmp/omega-502/p_name502.py omega/api.py; python /tmp/omega-502/test_name502.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.502"' omega/api.py; python /tmp/omega-502/ci_guard.py /app /tmp/omega-502/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
