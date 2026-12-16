# version 3.5.520
# Outside text reaches the model as labelled data that cannot close its own block (Main 21:59).
# Search snippets, browsed pages, link summaries and uploaded files sat in the prompt between bare
# "---" lines, and the system prompt's data rule named messages, files and links but not search
# results. They now go inside <external_content> with angle brackets neutralised and a rule after
# the block, and the rule names search results and pages. The legacy agent's <untrusted> wrapper
# had a demonstrated hole (web.fetch unescapes HTML, json.dumps leaves < and >): a page could close
# it from inside. Both are written as JSON escapes now. Nothing is deleted from the text.
FROM ghcr.io/mrb282020-dev/omega@sha256:c70e375ad9475278b808d2c09061a6566dda8750b533d6ac748064f7735b9cb6
USER root
COPY p_ext520.py p_agent520.py block520.py test_ext520.py /tmp/omega-520/
RUN set -eux; cd /tmp/omega-520; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; export OMEGA_APP_DIR=/app; cd /tmp/omega-520; ! python test_ext520.py /app/omega/api.py; python p_ext520.py /app/omega/api.py; python p_agent520.py /app/omega/agent.py; python test_ext520.py /app/omega/api.py; python -m py_compile /app/omega/api.py /app/omega/agent.py; grep -c 'VERSION = "3.5.520"' /app/omega/api.py; python ci_guard.py /app /tmp/omega-520/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
