# version 3.5.493
# Three fixes, one shape: a streamed leg returned whatever text arrived, so a stream cut by the
# token cap or by the deadline became the customer's answer, mid-word. Reproduced live on
# 3.5.492 with «يا عم أنا تايه في الدنيا دي، عايز أشتغل أونلاين في البيت، أعمل إيه؟» - both runs
# ended inside a word.
#   1. _stream_body gates all three streamed legs: a body that did not end on a terminal finish
#      goes through _clean_cut, and an empty result falls through to the whole-answer chain
#      instead of sending a prefix. The log names the provider and whether the cap or the
#      missing finish cut it.
#   2. The page repaints from a "replace" event carrying the final answer, so cleaning the
#      stored body does not leave half a sentence on screen.
#   3. The stream's first event carries the build and the instance, so a measurement can say
#      which container answered instead of inferring it from two /health reads.
FROM ghcr.io/mrb282020-dev/omega@sha256:sha256:d7bdfb3de1ff678c2508a76b32f1155b4d055ad466026182bc4e60523e0debfa
USER root
COPY p_store493.py test_store493.py /tmp/omega-493/
RUN set -eux; cd /tmp/omega-493; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-493/test_store493.py omega/api.py --baseline; python /tmp/omega-493/p_store493.py omega/api.py; python /tmp/omega-493/test_store493.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.493"' omega/api.py; python /tmp/omega-493/ci_guard.py /app /tmp/omega-493/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
