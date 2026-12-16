# version 3.5.516
# 5د: an undated source cannot name a holder or a same-day event (Main 14:56 spec), on top of
# 3.5.515. On 3.5.498 two of five live runs named a former holder as current against cards with no
# publication date, and three of the five invented a refusal the product does not stand behind,
# including a promise of a follow-up search it never performs. The rule goes in the instruction
# beside 5ج, not in an exit guard: 485 and 487 both failed by enumerating.
FROM ghcr.io/mrb282020-dev/omega@sha256:7850b06c60f1afb74d594f878ecbfe03afef2ca2180dc0bfc3a079bb90135e97
USER root
COPY p_undated516.py test_undated516.py /tmp/omega-516/
RUN set -eux; cd /tmp/omega-516; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/a681fc30/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-516/test_undated516.py omega/api.py; python /tmp/omega-516/p_undated516.py omega/api.py; python /tmp/omega-516/test_undated516.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.516"' omega/api.py; python /tmp/omega-516/ci_guard.py /app /tmp/omega-516/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
