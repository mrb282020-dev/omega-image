# version 3.5.521
# A reply cannot carry the visitor's words out in an image or a link, and saved notes stop being
# trusted text (Main 21:59, fixes 2 and 3). The chat drew a markdown image from any host and a
# link to any address, so a page that steered the model could make a reply load an image whose
# address held the visitor's own words. _final_clean now keeps an image only if it is ours
# (/img/...), and a link only if it is ours, one of our two contact channels, or on a host that was
# one of this answer's sources (and, off a source host, without a query string). The renderer draws
# only our own images. In agent.py the saved notes sit inside <untrusted>, which the prompt already
# calls data, and cannot close it: since 3.5.519 a note survives a restart.
FROM ghcr.io/mrb282020-dev/omega@sha256:3a666964a005948c9a8fa2dbb31b23baaf1397f836e62229bb49716010265271
USER root
COPY p_links521.py p_notes521.py block521.py test_links521.py /tmp/omega-521/
RUN set -eux; cd /tmp/omega-521; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; export OMEGA_APP_DIR=/app; cd /tmp/omega-521; ! python test_links521.py /app/omega/api.py; python p_links521.py /app/omega/api.py; python p_notes521.py /app/omega/agent.py; python test_links521.py /app/omega/api.py; python -m py_compile /app/omega/api.py /app/omega/agent.py; grep -c 'VERSION = "3.5.521"' /app/omega/api.py; python ci_guard.py /app /tmp/omega-521/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
