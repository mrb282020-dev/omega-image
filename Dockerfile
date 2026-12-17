# version 3.5.525
# Main 17 Dec 11:39. FROM the 3.5.524 image and replace its api.py with the batching patch.
#
# The file: 3.5.524 plus p_525 - _pref4_get reads its five rows in one statement
# (WHERE k = ANY(...)) and _model_charge reads its three counters in one statement with two scalar
# subqueries. Nothing else changes: the history read, the history write and every INSERT are
# untouched, and both functions were compared old against new against a fake store, in four and
# five cases, with identical results (test_525.py). The patch itself carries the VERSION bump, so
# there is no sed here; the grep below proves the relabel happened.
#
# Plus patch 40 (Main 17 Dec 11:40), the gate trim: 101px of vertical rhythm reclaimed so
# /login fits a 360x740 phone without scrolling, scoped to max-width:560px so desktop is
# unchanged, applied to all three gate stylesheets.
#
# p_525 is one patch and it reverts alone. Statement counts per turn: warm signed-in 6-7 -> 5-6,
# warm guest 8 -> 6, cold 16-17 -> 11-12.
FROM ghcr.io/mrb282020-dev/omega@sha256:4e67ee484959606d00549e0135cc34e6184476ccc0e50c80df08d427fb1bcf8d
USER root
COPY api_525.py astcheck.py /tmp/omega-525/
RUN set -eux; cd /tmp/omega-525; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/cff369b2/$f"; done
RUN set -eux; cd /tmp/omega-525; ! grep -q 'ANY(' /app/omega/api.py; cp api_525.py /app/omega/api.py; grep -c 'VERSION = "3.5.525"' /app/omega/api.py; python astcheck.py /app/omega/api.py; python -m py_compile /app/omega/api.py; test "$(grep -c '^_LK_' /app/omega/api.py)" = "5"; test "$(grep -c 'ANY(' /app/omega/api.py)" = "1"; test "$(grep -c 'gate-trim-360' /app/omega/api.py)" = "3"; python ci_guard.py /app /tmp/omega-525/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION); print('leak guard', hasattr(m, '_leak_guard'))"
USER 10001
