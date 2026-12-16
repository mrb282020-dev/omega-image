# version 3.5.484
# Two customer-facing wrong answers, one build:
#   1. a question about what happened today or yesterday was not a live question, so the model
#      answered it from general knowledge («مفيش أحداث استثنائية مسجلة في مصر»);
#   2. a fuel or utility price question reached the marketplace price row, so «كام سعر البنزين
#      في مصر» came back as a Jumia listing.
# Both hunks were cut against the served 3.5.483 bytes; p_hotfix484.py refuses any other base
# and proves each hunk alone lands on the md5 it was cut to. test_hotfix484.py must fail on the
# base bytes (--baseline) and pass after the patch. Rollback target is 3.5.483.
FROM ghcr.io/mrb282020-dev/omega@sha256:86c070b3d91537254f2edbed18e93d5c22fe54b95ba1c2343149ea4462898326
USER root
COPY p_hotfix484.py test_hotfix484.py /tmp/omega-484/
RUN set -eux; cd /tmp/omega-484; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/45bac262fc21be2d894b369ae9b96641fcbf4ab3/$f"; done
RUN set -eux; cd /app; python /tmp/omega-484/test_hotfix484.py omega/api.py --baseline; python /tmp/omega-484/p_hotfix484.py omega/api.py; python /tmp/omega-484/test_hotfix484.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.484"' omega/api.py; python /tmp/omega-484/ci_guard.py /app /tmp/omega-484/ci_baseline.json
USER 10001
