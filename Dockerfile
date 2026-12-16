# version 3.5.503
# The brief is never printed as customer copy (Main 15:28), on top of 3.5.502.
# A build spec carries no _prompt, and the 3.4.641 guard blanks a brief-derived tagline only by
# comparing it with _prompt - so on page 0906ed77270cb035 the instruction became the description
# and the line under the h1: «اعمل مطعم، وتوصيل داخل الحي، المنتجات والأسعار زي ما هي بالظبط...».
# The same guard now also judges the tagline on its own words when there is no prompt, and the
# spec's own desc wins outright. No second guard is added beside it.
FROM ghcr.io/mrb282020-dev/omega@sha256:1e68bcc71385c4c5c9085b2d6f04a41f301f266d063c010f463674f228d378af
USER root
COPY p_brief503.py test_brief503.py /tmp/omega-503/
RUN set -eux; cd /tmp/omega-503; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-503/test_brief503.py omega/api.py; python /tmp/omega-503/p_brief503.py omega/api.py; python /tmp/omega-503/test_brief503.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.503"' omega/api.py; python /tmp/omega-503/ci_guard.py /app /tmp/omega-503/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
