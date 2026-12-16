# version 3.5.471
# 3.5.471: ask tesseract which script it is looking at before choosing the OCR pass order.
# A correctly rendered Arabic invoice came back through /api/file as "145 | alll | 1250 | 2026 16"
# because the English pass read «الله» as "alll", the garbage passed the confidence filters, and
# the "Arabic only if English found nothing" rule therefore never fired. OSD now runs once per
# request; Arabic script means ara+eng goes first. An OSD failure keeps the old order and is
# logged. Also: when the first pass caps, the second is skipped, so a dense page answers in ~8 s.
FROM ghcr.io/mrb282020-dev/omega@sha256:d77cc8317bb054b8ad620b9974b4614e30c2ed5323aa80531a41e3f1a6fe1d1e
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN python -c "import pytesseract,sys;l=set(pytesseract.get_languages(config=''));need={'osd','ara','eng'};print('tessdata',sorted(l));sys.exit(0 if need<=l else 1)"
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a471.py" -o /tmp/p3a471.py && cd /app && python /tmp/p3a471.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'image_to_osd' media_probe.py && grep -c 'ocr script=' media_probe.py && grep -c 'OCR_FIRST_S' media_probe.py && grep -c 'MAX_DECODE_PIXELS' media_probe.py && grep -c 'VERSION = "3.5.471"' api.py && grep -c '_ROUTE_DECL' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.471')"
USER 10001
