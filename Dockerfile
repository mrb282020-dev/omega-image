# version 3.5.480
# 3.5.480: the memory bundle, smaller stack - 412 + 413 + 416, in that order, on the exact
# 3.5.477 bytes. 416 moves the two memory hooks above the reminder-first block that was eating
# «افتكرني إيه؟» (3.5.478 shipped with the hooks below it and the live page answered with the
# reminder counter-question; rolled back). The three patches land as 3,572,699 b md5
# 961c079c1fc5b7e5fd6b237abe9cfbf0 and p3a480.py refuses anything else.
# p3a480.py gives 413's two order-cache swallows a log line each so the CI guard stays at 441,
# stamps VERSION, and gates _mem_show by running it on six phrasings (four memory questions true,
# «افتكر إن بحب القهوة» and «فكرني بعد ساعة أروح الجيم» false).
FROM ghcr.io/mrb282020-dev/omega@sha256:4ab3413be7bc58c7f52bdad37964a7df0a1be372fa0f73b4986a3dcb97c822b4
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN set -eux; cd /tmp; for f in p_mem412.py p_mem413.py p_mem416.py p3a480.py; do curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/$f" -o "/tmp/$f"; done
RUN set -eux; cd /app; python /tmp/p_mem412.py --apply omega/api.py; python /tmp/p_mem413.py --apply omega/api.py; python /tmp/p_mem416.py --apply omega/api.py; python /tmp/p3a480.py omega/api.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'VERSION = "3.5.480"' api.py && grep -c 'def _mem_delete_answer' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.480')"
USER 10001
