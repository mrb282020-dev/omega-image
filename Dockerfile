# version 3.5.488
# «ايه اللي حصل في مصر النهاردة» was answered with the filmography of طلعت زكريا, because a film
# is called «إيه اللي حصل في شهر العسل» and the row carried the question's words. Two conditions:
# a question about today or yesterday may only be answered by a row that carries a date, and a
# question with no usable tokens no longer skips the relevance test - no tokens is the absence of
# a floor, not a licence to accept. Built on the live 3.5.487 bytes; p_dated488.py refuses any
# other base and asserts both anchors.
FROM ghcr.io/mrb282020-dev/omega@sha256:95b4b26e6654d8f189e120bf824fd60132dcf5de34c35412dd4622021fc5e2f6
USER root
COPY p_dated488.py test_dated488.py /tmp/omega-488/
RUN set -eux; cd /tmp/omega-488; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/2b0d1be90a33542f2ab762f3767e3b43847bb78c/$f"; done
RUN set -eux; cd /app; python /tmp/omega-488/test_dated488.py omega/api.py --baseline; python /tmp/omega-488/p_dated488.py omega/api.py; python /tmp/omega-488/test_dated488.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.488"' omega/api.py; python /tmp/omega-488/ci_guard.py /app /tmp/omega-488/ci_baseline.json
USER 10001
