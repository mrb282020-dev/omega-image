# OMEGA image build (retry 2) - same steps as the Render build command, nothing else.
# Base app: gitlab.com/mrb282020/omega-ai (public) at commit 12af93a9 (1-omega_ai_v15.zip).
# Overlays: gitlab.com/mrb282020/omega-brain (public) at commit 374cc64b11bc08bae6320fb8918e19242213899e - version 3.5.259.
# No secrets: every key is read from Render's environment at runtime.
FROM --platform=linux/amd64 python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates ffmpeg tesseract-ocr tesseract-ocr-ara libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

# 1. the base application
RUN curl -fsSL "https://gitlab.com/mrb282020/omega-ai/-/raw/12af93a9/1-omega_ai_v15.zip" -o /tmp/app.zip \
 && python -m zipfile -e /tmp/app.zip . \
 && rm -f /tmp/app.zip

# 2. dependencies (same set the Render build installs)
RUN python -m pip install --quiet . uharfbuzz fonttools edge-tts

# 2b. the media tool's own dependencies (3.5.010): OpenCV headless, scene cuts, OCR glue
RUN python -m pip install --quiet opencv-python-headless scenedetect pytesseract \
 && python -c "import cv2, scenedetect, pytesseract; print('media deps ok', cv2.__version__)"

# 3. the overlays, one archive request (3.5.241). Eleven separate raw fetches meant eleven
# chances to fail, and gitlab answered 404 to the runner on all of them three times today while
# the same files opened elsewhere. One tarball, retried, is the same dependency with one door.
RUN set -eux; \
    A="https://gitlab.com/mrb282020/omega-brain/-/archive/374cc64b11bc08bae6320fb8918e19242213899e/omega-brain-374cc64b11bc08bae6320fb8918e19242213899e.tar.gz"; \
    curl -fsSL --retry 6 --retry-all-errors --retry-delay 4 "$A" -o /tmp/brain.tgz; \
    mkdir -p /tmp/brain; \
    tar -xzf /tmp/brain.tgz -C /tmp/brain; \
    S="$(ls -d /tmp/brain/*/ | head -1)"; \
    cp "$S/overlay_providers.py" omega/providers.py; \
    cp "$S/overlay_api.py"       omega/api.py; \
    cp "$S/media_probe.py"       omega/media_probe.py; \
    cp "$S/overlay_company.py"   omega/overlay_company.py; \
    cp "$S/source_map.py"        omega/source_map.py; \
    cp "$S/overlay_suite.py"     omega/overlay_suite.py; \
    cp "$S/assets/Cairo-Bold.ttf" omega/Cairo-Bold.ttf; \
    cp "$S/omega_kb.jsonl"       omega_kb.jsonl; \
    mkdir -p omega/lw; \
    cp "$S"/lw/*.py omega/lw/; \
    python -c "import ast; ast.parse(open('omega/overlay_suite.py',encoding='utf-8').read()); print('suite module parses')"; \
    python -c "import ast; ast.parse(open('omega/overlay_company.py',encoding='utf-8').read()); print('company module parses')"; \
    python -c "import ast; ast.parse(open('omega/lw/omega_api.py',encoding='utf-8').read()); print('leakwatch module parses')"; \
    python -c "import ast,sys; ast.parse(open('omega/api.py',encoding='utf-8').read()); print('overlay_api.py parses')"; \
    python -c "import ast; ast.parse(open('omega/media_probe.py',encoding='utf-8').read()); print('media_probe parses')"; \
    grep -c "3.5.259" omega/api.py

ENV PORT=10000
EXPOSE 10000

CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
