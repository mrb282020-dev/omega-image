# version 3.5.505
# A job id is not a credential (Main 15:52), on top of 3.5.504.
# GET /api/codelab/job/<id> answered anyone holding the id, and its payload carries the page's edit
# key - an id travels in URLs and logs, so not-enumerable is not not-disclosed. The caller must now
# be the owner, or the identity that created the job: a signed session sub, or the signed visitor
# id for the anonymous build that is a product feature. The owner is recorded on the job at
# creation; the page record already persists the same id as "cid", so it survives a restart.
FROM ghcr.io/mrb282020-dev/omega@sha256:d0da305878d856d2c282e81eb1fd4e9b968c63494a309dd69d89b18069a3ef75
USER root
COPY p_job505.py test_job505.py /tmp/omega-505/
RUN set -eux; cd /tmp/omega-505; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-505/test_job505.py omega/api.py; python /tmp/omega-505/p_job505.py omega/api.py; python /tmp/omega-505/test_job505.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.505"' omega/api.py; python /tmp/omega-505/ci_guard.py /app /tmp/omega-505/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
