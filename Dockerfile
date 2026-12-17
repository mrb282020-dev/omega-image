# version 3.5.526
# Main 17 Dec 11:53. FROM the 3.5.525 image and replace its api.py with the account-deletion layer.
#
# The file: 3.5.525 plus p_526 - a customer can delete their own account. Two routes
# (GET /account/delete, public, explains itself signed out; POST /account/delete, session plus
# five attempts an hour per address), one purge that names every table it touches, the account
# row deleted last and only when every content step answered, and the privacy paragraph in both
# languages. Kept on purpose: order and payment records, analytics, and the address throttle.
#
# The second ANY( below is the kv sweep in the purge, not a second statement in _pref4_get.
# p_526 is one patch and it reverts alone.
FROM ghcr.io/mrb282020-dev/omega@sha256:03fefdba22a4fa27746f867a3a985bc73fceee9feb3e7101e9742e096189a715
USER root
COPY api_526.py astcheck.py /tmp/omega-526/
RUN set -eux; cd /tmp/omega-526; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-526; ! grep -q '/account/delete' /app/omega/api.py; cp api_526.py /app/omega/api.py; grep -c 'VERSION = "3.5.526"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "2"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; test "$(grep -c 'def _account_purge' /app/omega/api.py)" = "1"; python ci_guard.py /app /tmp/omega-526/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard')); print('delete routes', hasattr(m, '_acct_delete_get'), hasattr(m, '_acct_delete_post'))"
USER 10001
