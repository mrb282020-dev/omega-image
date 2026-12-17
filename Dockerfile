# version 3.5.524
# Main 17 Dec 11:04. FROM the 3.5.523 image (api.py md5 6a29fb8104e75219cd14d11f47fc7609, read
# back out of GHCR) and replace its api.py with the trainer's cut for 3.5.524.
#
# The file: the 3.5.523 source plus p_524 (advice words, and the empty-search hedge line narrowed
# to news/price/result/weather/score) and p_526 (the advice-hedge strip becomes a clause rule, and
# _final_clean stops throwing the stripped text away). md5 b6720dcbcc02399340202c693dc1ceed,
# 3,655,493 bytes. The 3.5.521 link-cleaner block is intact - all five _LK_ constants assigned once
# each - and _lk_host/_lk_norm are defined once each. It adds no `except Exception: pass`: ci_guard
# reports 441 swallows, 3 duplicate definitions, 92 urlopen, the same as the 523 file.
#
# Gates, in order: the before-check (the advice word the patch adds is absent from the 523 file),
# the copy, the VERSION relabel, the VERSION grep, astcheck (a name a function uses that is bound
# nowhere fails the build), py_compile, the five _LK_ assignments, ci_guard, and the import check.
FROM ghcr.io/mrb282020-dev/omega@sha256:35bbb4ceeb7b2a3f221627fd34ca1866d8ec4c3356cace1938993df73c092a5d
USER root
COPY api_524.py astcheck.py /tmp/omega-524/
RUN set -eux; cd /tmp/omega-524; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-524; ! grep -q 'تايهة' /app/omega/api.py; cp api_524.py /app/omega/api.py; sed -i 's/^VERSION = "3.5.523"/VERSION = "3.5.524"/' /app/omega/api.py; grep -c 'VERSION = "3.5.524"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; python ci_guard.py /app /tmp/omega-524/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard'))"
USER 10001
