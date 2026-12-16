# version 3.5.486
# An office question - «مين رئيس وزراء إيطاليا دلوقتي» - was answered with a news headline that
# named nobody. A who-question about a post is now answered from a row only when the row puts a
# name where the post goes. The name slot ends at a comma, «من», «منذ» or the end of the sentence,
# so a date that follows the name is not read as part of it; the digit check stays, but only on
# what remains of the name. This replaces the first cut of the rule, which rejected four correct
# rows out of five because their dates sat in the slot.
# Built on the live 3.5.484 bytes; p_office486.py refuses any other base.
FROM ghcr.io/mrb282020-dev/omega@sha256:22ea0c2f509b626cbb390dc3336a8cb446d2c17a981b1dd60ccbc5f76b1d7ef1
USER root
COPY p_office486.py test_office486.py /tmp/omega-486/
RUN set -eux; cd /tmp/omega-486; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cfd48d74249ae1b5323a9ac78ffcfbefa2a7caff/$f"; done
RUN set -eux; cd /app; python /tmp/omega-486/test_office486.py omega/api.py --baseline; python /tmp/omega-486/p_office486.py omega/api.py; python /tmp/omega-486/test_office486.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.486"' omega/api.py; python /tmp/omega-486/ci_guard.py /app /tmp/omega-486/ci_baseline.json
USER 10001
