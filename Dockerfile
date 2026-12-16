# version 3.5.508
# One transfer number (Main 17:23), on top of 3.5.507. Two numbers existed: the pages carry
# 01023861841 and the chat quoted 01032861841 from the system prompt and _TRANSFER_NUM, so a
# customer told one number on the page and another in the chat could transfer to a number nobody
# watches. /contact served the old number live, verified signed out.
FROM ghcr.io/mrb282020-dev/omega@sha256:e043f97747c2085f9b46d14dd1bfff21bc7f2e8de71268af4cdc2e2024ef9d39
USER root
COPY p_num508.py test_num508.py /tmp/omega-508/
RUN set -eux; cd /tmp/omega-508; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/473989e/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-508/test_num508.py omega/api.py; python /tmp/omega-508/p_num508.py omega/api.py; python /tmp/omega-508/test_num508.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.508"' omega/api.py; python /tmp/omega-508/ci_guard.py /app /tmp/omega-508/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
