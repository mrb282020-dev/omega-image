# version 3.5.524
# Main 17 Dec 10:53. FROM the 3.5.523 image, whose api.py was read back out of GHCR
# (md5 6a29fb8104e75219cd14d11f47fc7609), and replace it with the reviewed 524 file.
#
# The 524 file is the 3.5.523 source plus p_524 (advice words, and the empty-search hedge line
# narrowed to news/price/result/weather/score) and p_526 (the advice-hedge strip becomes a clause
# rule, and _final_clean stops throwing the stripped text away), PLUS the 3.5.521 link-cleaner
# block restored: the file as cut had lost _LK_IMG, _LK_LINK, _LK_LOCAL_IMG, _LK_OWN_HOSTS and
# _LK_OWN_URLS while _links_clean still used them, which would have raised inside _final_clean and
# skipped the leak guard and every guard after it. Restored md5 559ff7b4ec85fb2179aaba8a7bb8290b.
#
# astcheck.py is the gate that would have caught it: any name used in a function that is neither
# bound at module level nor a builtin fails the build.
FROM ghcr.io/mrb282020-dev/omega@sha256:35bbb4ceeb7b2a3f221627fd34ca1866d8ec4c3356cace1938993df73c092a5d
USER root
COPY api.py astcheck.py /tmp/omega-524/
RUN set -eux; cd /tmp/omega-524; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-524; ! grep -q 'تايهة' /app/omega/api.py; cp api.py /app/omega/api.py; sed -i 's/^VERSION = "3.5.523"/VERSION = "3.5.524"/' /app/omega/api.py; grep -c 'VERSION = "3.5.524"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; grep -c '_LK_IMG' /app/omega/api.py; python ci_guard.py /app /tmp/omega-524/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard'))"
USER 10001
