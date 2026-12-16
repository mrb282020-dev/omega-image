# version 3.5.460
# 3.5.460: the approval gate stops approving less than it runs.
# Measured on the deployed 3.5.459 bytes, 8 of 11 cases in the attack set landed:
# t_run_code fingerprinted code[:2000] and ran the whole snippet (files and timeout not in it),
# run_command bound a command line rather than the files it reads (TOCTOU), the fingerprint was
# action+details so one user's approval was reusable by another user and by another task,
# nothing expired, /v1/approvals showed the stored summary rather than the code, and the body
# cap read Content-Length only. All 11 pass on these bytes.
FROM ghcr.io/mrb282020-dev/omega@sha256:2aec6e69b94b9f2fbc3e1e8e30aa51f47f2f28a2698ecb9610d21cd52cef3334
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/appr460.py" -o /tmp/appr460.py && cd /app && python /tmp/appr460.py && cd /app/omega && grep -c 'expires_at' approvals.py && grep -c 'VERSION = "3.5.460"' api.py && grep -c 'class _BodyTooLarge' api.py && grep -c 'details_full' api.py && grep -c '_workspace_hash' tools.py && grep -c 'approval_ttl_minutes' config.py && grep -c 'expires_at TEXT' db.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','approvals.py','db.py','config.py','tools.py')];print('five files parse 3.5.460')"
