# version 3.5.498
# The chat now says the prices the pages print (Main 14:29, 14:32).
# Measured on 3.5.497: «بكام حارس الشركات؟» -> «معرفش» (page: 499), «بكام خدمة الأوراق والحسابات؟»
# -> a 25s search then a refusal (page: 1,200), «بكام فحص فيديو؟» -> the video PRODUCTION price
# (page: 250). /services promises the chat says the same price, so the chat broke a promise to a
# paying customer.
# Cause: the three products existed only as page links, never in SERVICE_CATALOG, so they never
# reached the prompt's price list; and _self_price_answer needed a self word («أسعارك») which a
# price question about a named product does not carry.
# Fix: the three products enter SERVICE_CATALOG under customer names with the page's own figures
# (video production stays untouched), and a price question naming a catalog service is answered
# from the table with no search. Gate: 499 / 1,200 / 250-or-10-for-2,000 / «بكام الفيديو؟»
# unchanged at 200 and 700, all in 15-20ms. The ambiguous bare «فيديو» case is its own item.
FROM ghcr.io/mrb282020-dev/omega@sha256:78d77bd77dc30e1b930d8cb927fa9f90379dfea271f206dc286929c7cf431fce
USER root
COPY p_store498.py /tmp/omega-498/
RUN set -eux; cd /tmp/omega-498; for f in ci_guard.py ci_baseline.json; do curl -fsSLO "https://raw.githubusercontent.com/mrb282020-dev/omega-image/f1904bb5e9a427cccfe1a6870f0f445a1ed2b016/$f"; done
RUN set -eux; cd /app; python /tmp/omega-498/p_store498.py omega/api.py; python -m py_compile omega/api.py; grep -c 'VERSION = "3.5.498"' omega/api.py; python /tmp/omega-498/ci_guard.py /app /tmp/omega-498/ci_baseline.json
RUN set -eux; cd /app; python -c "import omega.api as m; print('module imports, version', m.VERSION)"
USER 10001
