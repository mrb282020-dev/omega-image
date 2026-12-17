# version 3.5.523
# The January layer (Main 17 Dec 09:37). It starts from the 3.5.522 image, which exists and whose
# api.py was read back out of GHCR (md5 1f4255fd0496cc1234c645ffa9bc32e6, VERSION 3.5.522, the
# prompt-leak guard present in that file), and applies one patch: p_523.
#
# 523 (Main 17 Dec 09:13, items 1, 2 and 410/411): the memory report's closing line is no longer
# swallowed by the last row (renderer: a line joins the item above it only when that item ends
# mid-sentence); a row carries its number and no dash; /personality and /api/style-pref open to a
# guest under the visitor id the chat already mints, same row store and same validation.
FROM ghcr.io/mrb282020-dev/omega@sha256:3d98090b44e1e67096af9c3c9a2788f094eef31e333b7e68032bcdc68e11539a
USER root
COPY p_523.py test_523.py /tmp/omega-523/
RUN set -eux; cd /tmp/omega-523; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; export OMEGA_APP_DIR=/app; cd /tmp/omega-523; ! python test_523.py /app/omega/api.py; python p_523.py /app/omega/api.py; python test_523.py /app/omega/api.py; python -m py_compile /app/omega/api.py; grep -c 'VERSION = "3.5.523"' /app/omega/api.py; python ci_guard.py /app /tmp/omega-523/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
