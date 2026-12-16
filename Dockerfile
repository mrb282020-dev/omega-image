# version 3.5.470
# 3.5.470: a capped OCR pass must never read as "no text".
# Measured on 3.5.469: one line of 90 px text answered in 2.0-2.4 s and read 5/5; a page of 32
# small lines cost 8.7-8.8 s and returned "no text" 5/5. OCR_PER_FRAME_S was 4.0 s, the timeout
# exception was swallowed, and a killed pass looked exactly like an empty page. Now the English
# pass gets 8 s, the Arabic pass runs only when the first found nothing and gets 12 s, every capped
# pass is logged with its name and cap, and the answer says the page is dense instead of claiming
# there is no text. If both passes cap, that is its own log line.
FROM ghcr.io/mrb282020-dev/omega@sha256:a731e913150388945873e4a17e785c2a43d8fed51878247fb47f7bfff3d99914
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a470.py" -o /tmp/p3a470.py && cd /app && python /tmp/p3a470.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'OCR_FIRST_S' media_probe.py && grep -c 'OCR_SECOND_S' media_probe.py && grep -c 'ocr pass capped' media_probe.py && grep -c 'VERSION = "3.5.470"' api.py && grep -c '_ROUTE_DECL' api.py && grep -c 'MAX_DECODE_PIXELS' media_probe.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.470')"
USER 10001
