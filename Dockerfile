# version 3.5.519
# The legacy agent's memory survives a restart (Main 20:46). WhatsApp, Telegram and /v1/chat keep
# each user's chat history and remembered notes in ./data/omega.db, which the free instance loses at
# every boot (about 44 boots a day). api.py now mirrors each user's rows to Neon omega_kv
# (agentmem:<user>, newest 200 messages and 300 notes) and restores them the first time the user is
# seen in a process. SQLite stays the read path; a failed store read or write never breaks a reply
# and a copy that could not be read is never written over.
FROM ghcr.io/mrb282020-dev/omega@sha256:e1fb8e105fcc5d692849ecafaf3787774887e5247ccc3b5fa02aa5ab9722776b
USER root
COPY p_agentmem519.py block519.py test_agentmem519.py /tmp/omega-519/
RUN set -eux; cd /tmp/omega-519; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; export OMEGA_APP_DIR=/app; cd /tmp/omega-519; ! python test_agentmem519.py /app/omega/api.py; python p_agentmem519.py /app/omega/api.py; python test_agentmem519.py /app/omega/api.py; python -m py_compile /app/omega/api.py; grep -c 'VERSION = "3.5.519"' /app/omega/api.py; python ci_guard.py /app /tmp/omega-519/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
