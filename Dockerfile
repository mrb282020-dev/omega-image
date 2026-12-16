# version 3.5.472
# 3.5.472: a per-user daily counter on the Judge0/Paiza path, owner and paid plans exempt.
# The free runners publish no daily quota, so the ceiling was somebody else's undocumented per-IP
# throttle: a signed-in user could run snippets in a loop and degrade the path for everyone on the
# same instance. run_code now goes through the existing store-backed tool gate at 20 a day, the
# refusal is one Arabic line that names the limit, and each refusal is logged with an identity
# class (owner, signed-in, anonymous) so the number can be judged after a week. No approval is
# added: an approval in front of a calculation makes the gate meaningless. Path A (the sandbox)
# is untouched - tools.t_run_code already requires a human-approved fingerprint.
FROM ghcr.io/mrb282020-dev/omega@sha256:87d455208f130308fb874780a2399cc7acfa3b1d3a47aa3b993b4faa11071dd9
USER root
RUN set -eux; apt-get update; apt-get install -y --no-install-recommends ca-certificates; rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/p3a472.py" -o /tmp/p3a472.py && cd /app && python /tmp/p3a472.py
RUN curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_guard.py" -o /tmp/ci_guard.py && curl -fsSL "https://raw.githubusercontent.com/mrb282020-dev/omega-image/main/ci_baseline.json" -o /tmp/ci_baseline.json && python /tmp/ci_guard.py /app /tmp/ci_baseline.json
RUN cd /app/omega && grep -c '"run_code": 20' api.py && grep -c '_CODE_CAP_MSG' api.py && grep -c 'code refused: class=' api.py && grep -c 'VERSION = "3.5.472"' api.py && grep -c '_ROUTE_DECL' api.py && grep -c 'image_to_osd' media_probe.py && python -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ('api.py','media_probe.py','lw/leakwatch.py')];print('three files parse 3.5.472')"
USER 10001
