# version 3.5.482
# 415: timing only, off by default; preserves the live memory and preamble changes.
# Build from the previous image's registry bytes. Test against those bytes, not a separately
# composed tree. Roll back to 3.5.481 only if checks require it, and turn OMEGA_TIMING off.
FROM ghcr.io/mrb282020-dev/omega@sha256:d4dd05c905538f9f5f1fe666eda648205fca85b6bc958614721d1dc4b9846376
USER root
COPY p_timing415.py p_release482.py /tmp/omega-482/
RUN set -eux; cd /tmp/omega-482; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/2106880a35f56c958d5ed80a2b973e4c2f3b85b6/$f"; done
RUN set -eux; cd /app; echo '9b7297b40c789b3b57de7ecd7bc3f151  omega/api.py' | md5sum -c -; python /tmp/omega-482/p_timing415.py --test --apply omega/api.py; python /tmp/omega-482/p_timing415.py --apply omega/api.py; python /tmp/omega-482/p_release482.py omega/api.py; python -m py_compile omega/api.py; python /tmp/omega-482/ci_guard.py /app /tmp/omega-482/ci_baseline.json; rm omega/api.py.pre-3.5.415
USER 10001
