# version 3.5.515
# A built page has a door (Main 19:31), on top of 3.5.514. A page that states a price and offers
# nowhere to go is a shop with no door: the credit at the bottom was already there - «صفحة اتعملت
# بـ OMEGA AI» - but it was two plain spans, so a visitor had no way back to the conversation. The
# words do not change; the credit becomes a link to "/", in the footer's own colour and weight,
# because it is the client's page and not our shopfront.
FROM ghcr.io/mrb282020-dev/omega@sha256:18e3cfb7651ca33feb81b0ffc577bc612c718f6b6f1cf05daef9fe2ec1778a46
USER root
COPY p_door515.py test_door515.py /tmp/omega-515/
RUN set -eux; cd /tmp/omega-515; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/8e12443f/$f"; done
RUN set -eux; cd /app; ! python /tmp/omega-515/test_door515.py omega/api.py; python /tmp/omega-515/p_door515.py omega/api.py; python /tmp/omega-515/test_door515.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.515"' omega/api.py; python /tmp/omega-515/ci_guard.py /app /tmp/omega-515/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
