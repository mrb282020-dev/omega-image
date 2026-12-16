# version 3.5.499
# The style build, plus the code guard that makes it hold (Main 14:24, 14:32).
# The prompt rules: no torn ending (with short refusals explicitly told to stay short), no
# bracketed numbers in prose, and the no-source sentence banned on advice questions in every
# position - opening, inside a list, closing - with the four phrasings named.
# Measured on 3.5.498, the rule alone does not hold: the advice question still came back
# «معلش، مش لاقي مصادر لحظية دلوقتي. جرب تختار مهارة بتحبها...». So _strip_advice_hedge also runs
# in _final_clean: on a question that never needed a live source it removes the no-source
# sentence and keeps the advice; a live-only question and a whole refusal are left untouched, and
# a guard never empties an answer.
# The dialect rules are deliberately absent: the register is already Egyptian in 7 of 8 rows.
FROM ghcr.io/mrb282020-dev/omega@sha256:9a38aab0f75cf8951595c223b201e3a67d91bd54e40bf655e0d3900ad39ba5ed
USER root
COPY p_store499.py test_store499.py /tmp/omega-499/
RUN set -eux; cd /tmp/omega-499; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-499/test_store499.py omega/api.py --baseline; python /tmp/omega-499/p_store499.py omega/api.py; python /tmp/omega-499/test_store499.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.499"' omega/api.py; python /tmp/omega-499/ci_guard.py /app /tmp/omega-499/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
