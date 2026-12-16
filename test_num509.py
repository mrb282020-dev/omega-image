"""3.5.509: two numbers, two jobs - payments to the wallet, contact to the WhatsApp number."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

WALLET = "01023861841"      # Omar's wallet, via the app chat 08:59 - money goes here
WHATSAPP = "01032861841"    # Omar's WhatsApp, confirmed 7 Dec - the contact number
fails = []


def need(label, needle):
    if needle not in src:
        fails.append("missing: %s" % label)


def forbid(label, needle):
    if needle in src:
        fails.append("wrong number in %s: %s" % (label, needle))


# PAYMENT paths carry the wallet number.
need("_TRANSFER_NUM on the wallet number", '_TRANSFER_NUM = "%s"' % WALLET)
need("the prompt's transfer line on the wallet number", "- رقم التحويل %s بيتقال" % WALLET)
need("the product payment details on the wallet number", "محفظة الموبايل: %s" % WALLET)

# CONTACT paths carry the WhatsApp number.
need("the contact row on the WhatsApp number",
     '("تليفون", "%s", "tel:+20%s")' % (WHATSAPP, WHATSAPP[1:]))
need("the contact page link on the WhatsApp number",
     '<a href="tel:+20%s">%s</a>' % (WHATSAPP[1:], WHATSAPP))
need("the header whatsapp link on the WhatsApp number", "wa.me/20%s" % WHATSAPP[1:])

# Neither number may drift into the other's places - this is the check 508 lacked.
forbid("the contact row", '"تليفون", "%s"' % WALLET)
forbid("the contact page link", '<a href="tel:+20%s">%s</a>' % (WALLET[1:], WALLET))
forbid("a wa.me link", "wa.me/20%s" % WALLET[1:])
forbid("the prompt's transfer line", "- رقم التحويل %s بيتقال" % WHATSAPP)
forbid("_TRANSFER_NUM", '_TRANSFER_NUM = "%s"' % WHATSAPP)

# The payment gate must quote the constant, never a second literal.
gate = re.findall(r'"حوّل على %s وابعت سكرين شوت التحويل\." % (\w+)', src)
if not gate:
    fails.append("the payment gate's transfer line changed shape")
elif set(gate) != {"_TRANSFER_NUM"}:
    fails.append("the payment gate no longer quotes _TRANSFER_NUM: %r" % (set(gate),))

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
