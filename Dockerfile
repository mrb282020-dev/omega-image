# version 3.5.513
# The two sign-in offers become a funnel (Main 19:11), on top of 3.5.512. A guest refused for
# their own allowance is offered a free sign-in, and nothing recorded whether they took it. The
# tag now rides on the link, the route keeps it in a short cookie, and the callback counts the
# sign-in against it - in the key-value store that already exists, one row per kind per day, so
# no new table. Serve counts are taken where the refusal is produced, never in the read-only
# check, so the denominator cannot be inflated by a probe.
#
# p_funnel513b.py is the corrected patch: the first cut wrapped each counter in a swallowed
# exception, the CI guard counted three new swallows and failed the build, and the counters now
# report their own failures. p_funnel513.py is the superseded copy.
FROM ghcr.io/mrb282020-dev/omega@sha256:0edb02a2835d4bb199fd49f3b77345d8f432397b3e0732e8f49e7b1045ba5bef
USER root
COPY p_funnel513b.py test_funnel513.py /tmp/omega-513/
RUN set -eux; cd /tmp/omega-513; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/3c18013/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-513/test_funnel513.py omega/api.py; python /tmp/omega-513/p_funnel513b.py omega/api.py; python /tmp/omega-513/test_funnel513.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.513"' omega/api.py; python /tmp/omega-513/ci_guard.py /app /tmp/omega-513/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
