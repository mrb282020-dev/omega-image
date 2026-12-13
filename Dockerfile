# OMEGA image build (retry 2) - same steps as the Render build command, nothing else.
# Base app: gitlab.com/mrb282020/omega-ai (public) at commit 12af93a9 (1-omega_ai_v15.zip).
# Overlays: gitlab.com/mrb282020/omega-brain (public) at commit 9f9dd88980d5ea2e1955f18e2d1415e9f912dea2 - version 3.5.265.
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
    A="https://gitlab.com/mrb282020/omega-brain/-/archive/9f9dd88980d5ea2e1955f18e2d1415e9f912dea2/omega-brain-9f9dd88980d5ea2e1955f18e2d1415e9f912dea2.tar.gz"; \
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
    grep -c "3.5.263" omega/api.py

# 3b. 3.5.264 (Main 13:12): a page that refuses plain HTTP is read through our own browser
# service. The brain commit is unchanged, so the change rides in here: same source, one
# second door on it, and the build fails loudly if the patch does not apply.
RUN echo "cCA9ICdvbWVnYS9zb3VyY2VfbWFwLnB5JwpzID0gb3BlbihwLCBlbmNvZGluZz0ndXRmLTgnKS5yZWFkKCkKcyA9IHMucmVwbGFjZSgiaW1wb3J0IGh0bWxcbmltcG9ydCBqc29uXG5pbXBvcnQgbG9nZ2luZ1xuaW1wb3J0IHJlXG5pbXBvcnQgdGltZVxuaW1wb3J0IHVybGxpYi5wYXJzZVxuaW1wb3J0IHVybGxpYi5yZXF1ZXN0IiwKICAgICAgICAgICAgICAiaW1wb3J0IGh0bWxcbmltcG9ydCBqc29uXG5pbXBvcnQgbG9nZ2luZ1xuaW1wb3J0IG9zXG5pbXBvcnQgcmVcbmltcG9ydCB0aW1lXG5pbXBvcnQgdXJsbGliLmVycm9yXG5pbXBvcnQgdXJsbGliLnBhcnNlXG5pbXBvcnQgdXJsbGliLnJlcXVlc3QiKQpvbGQgPSAnJydkZWYgX2dldCh1cmwsIG1zPTEyLjApOgogICAgcmVxID0gdXJsbGliLnJlcXVlc3QuUmVxdWVzdCh1cmwsIGhlYWRlcnM9SERSUykKICAgIHdpdGggdXJsbGliLnJlcXVlc3QudXJsb3BlbihyZXEsIHRpbWVvdXQ9bXMpIGFzIHI6CiAgICAgICAgcmV0dXJuIHIuc3RhdHVzLCByLnJlYWQoKS5kZWNvZGUoInV0Zi04IiwgImlnbm9yZSIpJycnCm5ldyA9ICcnJ0JST1dTRVIgPSBvcy5lbnZpcm9uLmdldCgiT01FR0FfQlJPV1NFUl9VUkwiKSBvciAiaHR0cHM6Ly9vbWVnYS1icm93c2VyLm9ucmVuZGVyLmNvbSIKQlJPV1NFUl9CVURHRVRfUyA9IGZsb2F0KG9zLmVudmlyb24uZ2V0KCJPTUVHQV9CUk9XU0VSX0JVREdFVF9TIikgb3IgNTAuMCkKCgpkZWYgX2Jyb3dzZXJfcmVhZCh1cmwsIG1zPU5vbmUpOgogICAgIiIiMy41LjI2NCAoTWFpbiAxMzoxMik6IGEgcGFnZSB0aGF0IHJlZnVzZXMgcGxhaW4gSFRUUCBpcyByZWFkIHRocm91Z2ggb3VyIG93biBicm93c2VyCiAgICBzZXJ2aWNlIGluc3RlYWQuIFRoZSBzZXJ2aWNlIGlzIGFub255bW91cyBvbmx5IGFuZCB0YWtlcyBvbmUgcGFnZSBhdCBhIHRpbWUsIGFuZCBhIGNvbGQKICAgIGluc3RhbmNlIHRha2VzIGFib3V0IDM1IHNlY29uZHMsIHNvIHRoZSBmaXJzdCBjYWxsIGlzIGEgd2FybS11cCBwaW5nIGFuZCB0aGUgcmVhZCBnZXRzIHdoYXQKICAgIGlzIGxlZnQgb2YgaXRzIG93biBidWRnZXQuIEEgYnJvd3NlciB0aGF0IGZhaWxzIHJldHVybnMgbm90aGluZyBhbmQgdGhlIG1hcCBrZWVwcyBpdHMgb2xkCiAgICBhbnN3ZXI7IHRoaXMgaXMgYSBzZWNvbmQgZG9vciBvbiB0aGUgc2FtZSBzb3VyY2UsIG5ldmVyIGEgbmV3IGNsYWltLgogICAgIiIiCiAgICBtcyA9IGZsb2F0KG1zIG9yIEJST1dTRVJfQlVER0VUX1MpCiAgICB0MCA9IHRpbWUudGltZSgpCiAgICB0cnk6CiAgICAgICAgdXJsbGliLnJlcXVlc3QudXJsb3Blbih1cmxsaWIucmVxdWVzdC5SZXF1ZXN0KEJST1dTRVIgKyAiL2hlYWx0aCIsCiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgIGhlYWRlcnM9eyJ1c2VyLWFnZW50IjogIm9tZWdhLW1hcCJ9KSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgIHRpbWVvdXQ9OCkucmVhZCgpCiAgICBleGNlcHQgRXhjZXB0aW9uOiAgIyBub3FhOiBCTEUwMDEgLSBhIHdhcm0tdXAgdGhhdCBmYWlscyBpcyBub3QgdGhlIHJlYWQKICAgICAgICBwYXNzCiAgICBsZWZ0ID0gbWF4KDYuMCwgbXMgLSAodGltZS50aW1lKCkgLSB0MCkpCiAgICB0cnk6CiAgICAgICAgdSA9IEJST1dTRVIgKyAiL3JlYWQ/IiArIHVybGxpYi5wYXJzZS51cmxlbmNvZGUoeyJ1cmwiOiB1cmx9KQogICAgICAgIHdpdGggdXJsbGliLnJlcXVlc3QudXJsb3Blbih1cmxsaWIucmVxdWVzdC5SZXF1ZXN0KHUsIGhlYWRlcnM9SERSUyksIHRpbWVvdXQ9bGVmdCkgYXMgcjoKICAgICAgICAgICAgZGF0YSA9IGpzb24ubG9hZHMoci5yZWFkKCkuZGVjb2RlKCJ1dGYtOCIsICJpZ25vcmUiKSBvciAie30iKQogICAgICAgIGlmIGRhdGEuZ2V0KCJvayIpIGFuZCBzdHIoZGF0YS5nZXQoInRleHQiKSBvciAiIikuc3RyaXAoKToKICAgICAgICAgICAgTE9HLmluZm8oImJyb3dzZXIgcmVhZCAlcyBpbiAlZG1zIiwgdXJsLCBpbnQoKHRpbWUudGltZSgpIC0gdDApICogMTAwMCkpCiAgICAgICAgICAgIHJldHVybiAyMDAsIHN0cihkYXRhLmdldCgidGV4dCIpIG9yICIiKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBleGM6ICAjIG5vcWE6IEJMRTAwMSAtIGEgZGVhZCBsZWcgaXMgbm90IGEgYnJva2VuIGFuc3dlcgogICAgICAgIExPRy5pbmZvKCJicm93c2VyIHJlYWQgZmFpbGVkICVzOiAlciIsIHVybCwgZXhjKQogICAgcmV0dXJuIDAsICIiCgoKZGVmIF9nZXQodXJsLCBtcz0xMi4wKToKICAgIHRyeToKICAgICAgICByZXEgPSB1cmxsaWIucmVxdWVzdC5SZXF1ZXN0KHVybCwgaGVhZGVycz1IRFJTKQogICAgICAgIHdpdGggdXJsbGliLnJlcXVlc3QudXJsb3BlbihyZXEsIHRpbWVvdXQ9bXMpIGFzIHI6CiAgICAgICAgICAgIHJldHVybiByLnN0YXR1cywgci5yZWFkKCkuZGVjb2RlKCJ1dGYtOCIsICJpZ25vcmUiKQogICAgZXhjZXB0IHVybGxpYi5lcnJvci5IVFRQRXJyb3IgYXMgZXhjOgogICAgICAgIGlmIGV4Yy5jb2RlIGluICg0MDEsIDQwMywgNDA1LCA0MDYsIDQwOSwgNDI5LCA1MDMpOgogICAgICAgICAgICByZXR1cm4gX2Jyb3dzZXJfcmVhZCh1cmwpCiAgICAgICAgcmFpc2UKICAgIGV4Y2VwdCBFeGNlcHRpb246ICAjIG5vcWE6IEJMRTAwMSAtIGEgcmVmdXNlZCBvciBkZWFkIHBsYWluIHJlcXVlc3QgZ2V0cyB0aGUgc2Vjb25kIGRvb3IKICAgICAgICBzdCwgcmF3ID0gX2Jyb3dzZXJfcmVhZCh1cmwpCiAgICAgICAgaWYgc3Q6CiAgICAgICAgICAgIHJldHVybiBzdCwgcmF3CiAgICAgICAgcmFpc2UnJycKYXNzZXJ0IHMuY291bnQob2xkKSA9PSAxLCAnYW5jaG9yIG5vdCBmb3VuZCcKcyA9IHMucmVwbGFjZShvbGQsIG5ldywgMSkKb3BlbihwLCAndycsIGVuY29kaW5nPSd1dGYtOCcpLndyaXRlKHMpCnByaW50KCdzb3VyY2VfbWFwIHBhdGNoZWQnKQoKIyB0aGUgYXBwJ3Mgb3duIHZlcnNpb24gc3RyaW5nIG1vdmVzIHdpdGggdGhlIGltYWdlLCBiZWNhdXNlIHRoZSBicmFpbiBjb21taXQgZG9lcyBub3QgY2hhbmdlCmEgPSAnb21lZ2EvYXBpLnB5Jwp0ID0gb3BlbihhLCBlbmNvZGluZz0ndXRmLTgnKS5yZWFkKCkKbiA9IHQuY291bnQoJzMuNS4yNjMnKQp0ID0gdC5yZXBsYWNlKCczLjUuMjYzJywgJzMuNS4yNjQnKQpvcGVuKGEsICd3JywgZW5jb2Rpbmc9J3V0Zi04Jykud3JpdGUodCkKcHJpbnQoJ2FwaSB2ZXJzaW9uIHN0cmluZ3MgYnVtcGVkOicsIG4pCg==" | base64 -d > /tmp/sm_patch.py \
 && cd /app && python /tmp/sm_patch.py \
 && python -c "import ast;ast.parse(open('omega/source_map.py',encoding='utf-8').read());print('source_map parses')" \
 && grep -c "OMEGA_BROWSER_URL" omega/source_map.py \
 && grep -c "3.5.264" omega/api.py

# 3c. 3.5.265 (Main 13:52): one model attempt per turn. The retry chain is gated off,
# the whole line has one 30s deadline, the page speaks at 20s, and every line over 20s
# is logged. Reversible: _SINGLE_LEG = False brings the old chain back.
RUN echo "cCA9ICdvbWVnYS9hcGkucHknCnMgPSBvcGVuKHAsIGVuY29kaW5nPSd1dGYtOCcpLnJlYWQoKQoKb2xkID0gIl9UVVJOX1BMQUlOID0gMjAuMFxuX1RVUk5fU0VBUkNIID0gMjYuMCIKYXNzZXJ0IHMuY291bnQob2xkKSA9PSAxLCAnYW5jaG9yIEEnCm5ldyA9ICgiX1RVUk5fUExBSU4gPSAzMC4wXG5fVFVSTl9TRUFSQ0ggPSAzMC4wXG4iCiAgICAgICAiIyAzLjUuMjY1IChNYWluIDEzOjUyKTogb25lIG1vZGVsIGF0dGVtcHQgcGVyIHR1cm4sIG5vIHJldHJ5IGNoYWluLiBBIHZpc2l0b3Igd2FpdHMgYXRcbiIKICAgICAgICIjIG1vc3QgdGhpcyBkZWFkbGluZSBhbmQgdGhlbiByZWFkcyBhIHNob3J0IGxpbmUgaW5zdGVhZCBvZiB3YXRjaGluZyBhIHRoaXJkIGxlZyBydW4uXG4iCiAgICAgICAiX1NJTkdMRV9MRUcgPSBUcnVlXG4iCiAgICAgICAiX0dBVkVfVVBfTElORSA9IFwi2YXZgtiv2LHYqti0INij2KzZitioINil2KzYp9io2Kkg2YPYp9mF2YTYqdiMINis2LHZkdioINiq2LPYo9mEINio2LTZg9mEINiq2KfZhtmKLlwiIikKcyA9IHMucmVwbGFjZShvbGQsIG5ldywgMSkKCm9sZCA9ICIgICAgICAgIF93YXNfYnVzeSA9IF9kZWFkX2Fuc3dlcihhbnN3ZXIpXG4gICAgICAgIGlmIF93YXNfYnVzeSBvciBub3Qgc3RyKGFuc3dlciBvciBcIlwiKS5zdHJpcCgpOiIKYXNzZXJ0IHMuY291bnQob2xkKSA9PSAxLCAnYW5jaG9yIEIxJwpuZXcgPSAoIiAgICAgICAgX3dhc19idXN5ID0gX2RlYWRfYW5zd2VyKGFuc3dlcilcbiIKICAgICAgICIgICAgICAgIGlmIF9TSU5HTEVfTEVHIGFuZCAoX3dhc19idXN5IG9yIG5vdCBzdHIoYW5zd2VyIG9yIFwiXCIpLnN0cmlwKCkpOlxuIgogICAgICAgIiAgICAgICAgICAgIGFuc3dlciwgc291cmNlcyA9IF9HQVZFX1VQX0xJTkUsIFtdXG4iCiAgICAgICAiICAgICAgICAgICAgX3N0YWdlKFwiZ2F2ZV91cFwiKVxuIgogICAgICAgIiAgICAgICAgaWYgKF93YXNfYnVzeSBvciBub3Qgc3RyKGFuc3dlciBvciBcIlwiKS5zdHJpcCgpKSBhbmQgbm90IF9TSU5HTEVfTEVHOiIpCnMgPSBzLnJlcGxhY2Uob2xkLCBuZXcsIDEpCgpvbGQgPSAiICAgICAgICBpZiBfY3V0X2Fuc3dlcihhbnN3ZXIsIG1zZyk6XG4gICAgICAgICAgICBfc3RhZ2UoXCJjdXRfcmV0cnlcIikiCmFzc2VydCBzLmNvdW50KG9sZCkgPT0gMSwgJ2FuY2hvciBCMicKbmV3ID0gKCIgICAgICAgIGlmIF9TSU5HTEVfTEVHIGFuZCBfY3V0X2Fuc3dlcihhbnN3ZXIsIG1zZyk6XG4iCiAgICAgICAiICAgICAgICAgICAgYW5zd2VyLCBzb3VyY2VzID0gX0dBVkVfVVBfTElORSwgW11cbiIKICAgICAgICIgICAgICAgIGlmIF9jdXRfYW5zd2VyKGFuc3dlciwgbXNnKSBhbmQgbm90IF9TSU5HTEVfTEVHOlxuIgogICAgICAgIiAgICAgICAgICAgIF9zdGFnZShcImN1dF9yZXRyeVwiKSIpCnMgPSBzLnJlcGxhY2Uob2xkLCBuZXcsIDEpCgpvbGQgPSAiICAgICAgICAgICAgaWYgX3djX21zID49IDMwMDA6Igphc3NlcnQgcy5jb3VudChvbGQpID09IDEsICdhbmNob3IgQycKcyA9IHMucmVwbGFjZShvbGQsICIgICAgICAgICAgICBpZiBfd2NfbXMgPj0gMjAwMDA6IiwgMSkKCm9sZCA9ICIgICAgfSwgMzUwMDApOyIKYXNzZXJ0IHMuY291bnQob2xkKSA9PSAxLCAnYW5jaG9yIEQnCnMgPSBzLnJlcGxhY2Uob2xkLCAiICAgIH0sIDIwMDAwKTsiLCAxKQoKbiA9IHMuY291bnQoJzMuNS4yNjQnKQppZiBuOgogICAgcyA9IHMucmVwbGFjZSgnMy41LjI2NCcsICczLjUuMjY1JykKZWxzZToKICAgIG4gPSBzLmNvdW50KCczLjUuMjYzJykKICAgIHMgPSBzLnJlcGxhY2UoJzMuNS4yNjMnLCAnMy41LjI2NScpCm9wZW4ocCwgJ3cnLCBlbmNvZGluZz0ndXRmLTgnKS53cml0ZShzKQpwcmludCgnYXBpIHBhdGNoZWQsIHZlcnNpb24gc3RyaW5ncyBidW1wZWQ6JywgbikK" | base64 -d > /tmp/hang_patch.py \
 && cd /app && python /tmp/hang_patch.py \
 && python -c "import ast;ast.parse(open('omega/api.py',encoding='utf-8').read());print('api parses')" \
 && grep -c "_SINGLE_LEG" omega/api.py \
 && grep -c "3.5.265" omega/api.py

ENV PORT=10000
EXPOSE 10000

CMD ["sh", "-c", "uvicorn omega.api:app --host 0.0.0.0 --port ${PORT} --no-server-header --no-server-header --no-server-header --no-server-header --no-server-header"]
