# version 3.5.495
# One hunk: _REFUSAL_STEMS did not contain the words of the product's own approved refusal
# (_LIVE_REFUSAL starts «محتاج أشوف المصدر، مش هخمّن»), so _is_refusal_text said "not a refusal"
# and every guard keyed on it treated a refusal as an answer - including 3.5.051's rule that a
# refusal never carries a source card. On 3.5.494 «كام سعر البنزين في مصر دلوقتي» shipped that
# refusal with two cards under it.
# The test guards both directions: the refusal must be recognised, and three real answers (a
# price, a rate, a result) must not be - a stem that matched answers would strip cards from good
# ones, which a customer would read as "the site stopped showing sources".
FROM ghcr.io/mrb282020-dev/omega@sha256:70cd41c8100374def824945267f579cc3013268f5953d8e68cfcf5b86c551ddc
USER root
COPY p_store495.py test_store495.py /tmp/omega-495/
RUN set -eux; cd /tmp/omega-495; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-495/test_store495.py omega/api.py --baseline; python /tmp/omega-495/p_store495.py omega/api.py; python /tmp/omega-495/test_store495.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.495"' omega/api.py; python /tmp/omega-495/ci_guard.py /app /tmp/omega-495/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
