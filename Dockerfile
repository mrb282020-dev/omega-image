# version 3.5.494
# The truncation defect, found by reading the event trace instead of the code: the answer to
# «يا عم أنا تايه في الدنيا دي، عايز أشتغل أونلاين في البيت، أعمل إيه؟» came back as
# «حدد مهارة مطلوبة زي الجرافيك ديزاين، البر» - 42 characters, ending inside «البرمجة».
# The path is _knowledge_answer, and its acceptance test was a length floor:
#     _bad = (not out) or len(out) < 40 or bool(_NOSOURCE_RE.search(out))
# A torn 42-character body passes it, which is why every cut landed just over forty characters.
#   1. _ends_whole: wholeness is a terminal mark, not a character count. A known refusal is
#      whole by definition; a body of fewer than three words is not judged.
#   2. _knowledge_answer accepts a body only when it is whole, and retries when it is not.
#   3. _torn_boundary, called from the boundary stage, replaces a short multi-word torn body
#      from any leg with the honest busy line, so a fragment cannot reach a client.
FROM ghcr.io/mrb282020-dev/omega@sha256:0860a8e6727a649dd0ba255ddd3598b9c116b9d131f430b1837cbdfaa87c356e
USER root
COPY p_store494.py test_store494.py /tmp/omega-494/
RUN set -eux; cd /tmp/omega-494; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-494/test_store494.py omega/api.py --baseline; python /tmp/omega-494/p_store494.py omega/api.py; python /tmp/omega-494/test_store494.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.494"' omega/api.py; python /tmp/omega-494/ci_guard.py /app /tmp/omega-494/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
