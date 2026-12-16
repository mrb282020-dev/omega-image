# version 3.5.518
# The model probe is paid by the first real request, not by every boot (Main 20:00), on top of
# 3.5.517. omega/llm.py's warmup() makes a real completion call per candidate until one answers
# (llm.py:189) and api.py started it from the startup hook, so every wake-up of a sleeping free
# instance spent at least one provider call on a reply nobody reads. The request chain already
# falls through on a dead model, so the probe never bought availability, only a head start. It is
# now started by the first real request, in a thread that request never waits for, once per
# process, cached whether it worked or not. /health also gains started_at, the process start time.
FROM ghcr.io/mrb282020-dev/omega@sha256:9f6f798faa3835c8e869bd5dbd47e646b5ebc02aa2355ca61df0f95e430197ce
USER root
COPY p_probe518.py test_probe518.py /tmp/omega-518/
RUN set -eux; cd /tmp/omega-518; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-518/test_probe518.py omega/api.py; python /tmp/omega-518/p_probe518.py omega/api.py; python /tmp/omega-518/test_probe518.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.518"' omega/api.py; python /tmp/omega-518/ci_guard.py /app /tmp/omega-518/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
