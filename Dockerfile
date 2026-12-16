# version 3.5.469
# 3.5.469: the OCR pass nobody asked for, and a decode cap.
# media_probe ran both the English and the Arabic tesseract pass on every image, though the
# 3.4.970 comment says the Arabic pass is for the case where English found nothing. Measured on
# 3.5.468: 8.3-8.9 s of OCR on every image, 94-99% of the whole request. The Arabic pass now runs
# only when the English pass came back empty. A 12 MP photo also cost +103 MB of RSS to decode for
# nothing, because OCR resizes to 480 px wide first, so the image is downscaled to at most 4 MP
# before analysis and the downscale is written into the warnings (log and technical note).
FROM ghcr.io/mrb282020-dev/omega@sha256:d310a4f63102cc660866956ac7e6b647b1ddf4bf20ab5dd06180c069309d203c
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a469.py" -o /tmp/p3a469.py && cd /app && python /tmp/p3a469.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c 'MAX_DECODE_PIXELS' media_probe.py && grep -c 'VERSION = "3.5.469"' api.py && grep -c -- '-protocol_whitelist' api.py && grep -c '_ROUTE_DECL' api.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.469')"
USER 10001
