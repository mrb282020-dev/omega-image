# version 3.5.509
# Two numbers, two jobs (Main 17:33), on top of 3.5.508. 508 collapsed them into one: Omar's
# wallet 01023861841 takes payments, his WhatsApp 01032861841 is the contact number on /contact
# and the header link. Payment paths keep the wallet number; contact paths go back.
FROM ghcr.io/mrb282020-dev/omega@sha256:7d78e78bc1ca0763e47f9bbef408f627020620058b5c99ab288035984f072f4a
USER root
COPY p_num509.py test_num509.py /tmp/omega-509/
RUN set -eux; cd /tmp/omega-509; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/2180654/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-509/test_num509.py omega/api.py; python /tmp/omega-509/p_num509.py omega/api.py; python /tmp/omega-509/test_num509.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.509"' omega/api.py; python /tmp/omega-509/ci_guard.py /app /tmp/omega-509/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
