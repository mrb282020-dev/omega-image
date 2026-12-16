# version 3.5.481
# 3.5.481: 414 + the memory bundle (412, 413, 416) on the exact 3.5.477 base, composed once.
# The FROM image already carries 414 (3.5.479 = 477 + 414), so p_414 is NOT re-applied - a patch
# refuses a second apply with exit 4, which is what killed the first two 481 attempts. 414 is live; dropping it to match a number is not an option, so the stack is
# 477 + 414 + 412 + 413 + 416. The three patches each print a note that the tree is not the one
# they were anchored against and then apply, because anchors decide; every one returns rc=0.
# Composed output: 3,575,702 b md5 cc6796a2c5b7164d39e2dd352ab36285, and p3a481.py refuses anything
# else. p3a481.py gives the three swallowed exceptions (413's two order-cache stashes and 414's
# _pre_count stash) a log line each, count-checked back to the guard's 441, stamps VERSION, and
# gates _mem_show by running it on six phrasings.
FROM ghcr.io/mrb282020-dev/omega@sha256:50ee1ff37c608cfb92a6a4dc0a1cf22b82b6a080f51dbee1c84788b375db82b6
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /tmp; for f in p_mem412.py p_mem413.py p_mem416.py p3a481.py; do curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/$f" -o "/tmp/$f"; done
RUN set -eux; cd /app; python /tmp/p_mem412.py --apply omega/api.py; python /tmp/p_mem413.py --apply omega/api.py; python /tmp/p_mem416.py --apply omega/api.py; python /tmp/p3a481.py omega/api.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'VERSION = "3.5.481"' api.py && grep -c 'def _mem_delete_answer' api.py && grep -c 'def _preamble_read' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.481')"
USER 10001
