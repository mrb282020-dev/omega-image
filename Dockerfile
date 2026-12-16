# version 3.5.512
# The guest's own free allowance gets its own sentence and its own day (Main 15:24, copy approved
# 19:05), on top of 3.5.511. A guest who had spent their own allowance was answered with the busy
# line, so the product read as broken to the person who had simply used what we gave them; and the
# quota day was UTC's, so the allowance turned over at 02:00 Cairo and «بترجع بكرة» was wrong for
# two hours a day. The day key is now Cairo's, with a computed fallback when the image ships no
# timezone database.
FROM ghcr.io/mrb282020-dev/omega@sha256:e0d99977eaf1cee80aa4f7c2d4e1559e85ed59dcb2cd05152ef9f886430e1dc0
USER root
COPY p_anon512.py test_anon512.py test_day512.py /tmp/omega-512/
RUN set -eux; cd /tmp/omega-512; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f86cfe1/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-512/test_anon512.py omega/api.py; python /tmp/omega-512/p_anon512.py omega/api.py; python /tmp/omega-512/test_anon512.py omega/api.py; python /tmp/omega-512/test_day512.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.512"' omega/api.py; python /tmp/omega-512/ci_guard.py /app /tmp/omega-512/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
