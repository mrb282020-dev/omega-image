# version 3.5.487
# The Italy case, one path over from the headline guard: «مين رئيس وزراء إيطاليا دلوقتي» was
# answered with «رئيس - ويكيبيديا — الرئيس هو لقب يستخدم ليدل على منصب القيادة...», a definition
# of the word. A who-question row is now rejected when its title is the bare post word or its
# text defines the post («لقب», «منصب», «يستخدم»), so a dictionary entry is not mistaken for a
# holder. The five rows that do name a holder, and the control question, are untouched.
# Built on the live 3.5.486 bytes; p_office487.py refuses any other base.
FROM ghcr.io/mrb282020-dev/omega@sha256:84254c42df2b189e14d1b5ad767496b794e09608bbedb2e14f4dd1a9ef3d567f
USER root
COPY p_office487.py test_office487.py /tmp/omega-487/
RUN set -eux; cd /tmp/omega-487; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/06e3ab5717084b896d591c56495983180745f3f3/$f"; done
RUN set -eux; cd /app; python /tmp/omega-487/test_office487.py omega/api.py --baseline; python /tmp/omega-487/p_office487.py omega/api.py; python /tmp/omega-487/test_office487.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.487"' omega/api.py; python /tmp/omega-487/ci_guard.py /app /tmp/omega-487/ci_baseline.json
USER 10001
