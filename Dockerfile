# version 3.5.514
# One number, and it is 01032861841 (Omar 19:18, via Main 19:19), on top of 3.5.513. The three
# product pages told a customer to transfer money to 01023861841, which is not his number - the
# 08:59 message that produced it was his own mix-up, and he answered «خلي علي الرقم القديم» when
# asked which number the pages should carry. This patch moves _TRANSFER_NUM and
# _PRODUCT_PAY_DETAILS, sweeps the rest, and leaves zero occurrences of the old number in the
# file, so it cannot creep back. The payment gate and the product page still read the constants.
FROM ghcr.io/mrb282020-dev/omega@sha256:267f9ee69defdd650492fe75ec67fef417b8012f2c1377ef979e35f048c7d0b3
USER root
COPY p_num514.py test_num514.py /tmp/omega-514/
RUN set -eux; cd /tmp/omega-514; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/58b3fbaa/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-514/test_num514.py omega/api.py; python /tmp/omega-514/p_num514.py omega/api.py; python /tmp/omega-514/test_num514.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.514"' omega/api.py; python /tmp/omega-514/ci_guard.py /app /tmp/omega-514/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
