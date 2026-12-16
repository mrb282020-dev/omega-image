# version 3.5.459
# 3.5.459: the WhatsApp door closes (allowlist read, empty means nobody, sender refused once),
# the provider message id dedupes a Meta resend, the workspace splits per user through a
# hashed directory and a ContextVar, and a reply can no longer carry an external image URL.
# Measured on 3.5.458: _wa_allowed returned True for everyone, wa_inbound never deduped, one
# workspace root for all users, and the chat JS rendered ![alt](https://...) with img-src https:.
FROM ghcr.io/mrb282020-dev/omega@sha256:f5ef5ab201deb1fee146abda81e1e8bb553656c7fe3fdbc3b9b87ca9704483e2
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/wa459.py" -o /tmp/wa459.py && cd /app && python /tmp/wa459.py && cd /app/omega && grep -c '_wa_duplicate' api.py && grep -c 'VERSION = "3.5.459"' api.py && grep -c '_user_root' runner.py && grep -c 'set_workspace_user' tools.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','runner.py','tools.py')];print('three files parse 3.5.459')"
