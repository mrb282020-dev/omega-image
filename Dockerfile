# version 3.5.506
# The client's questions render, and the hours print once (Main 15:27), on top of 3.5.505.
# The renderer only accepted faq as a list of {q,a} dicts, and a build spec carries it as the
# client's own text, so the page shipped with no questions section. The hours were printed in the
# hero (or the #hours section) and again in the CTA band directly under it.
FROM ghcr.io/mrb282020-dev/omega@sha256:e919a45b053ee9d22d088724bcb246958c2fe886b5b2580d94465da55e46f690
USER root
COPY p_faq506.py test_faq506.py /tmp/omega-506/
RUN set -eux; cd /tmp/omega-506; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/dd820ac/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-506/test_faq506.py omega/api.py; python /tmp/omega-506/p_faq506.py omega/api.py; python /tmp/omega-506/test_faq506.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.506"' omega/api.py; python /tmp/omega-506/ci_guard.py /app /tmp/omega-506/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
