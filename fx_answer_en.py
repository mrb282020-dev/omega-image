"""3.5.307: an English rate question gets an English rate, from the same feed.

Measured before this: `what is the dollar to Egyptian pound rate today?` answered
"I couldn't find that figure in the source I found, so I can't confirm it." while the
Arabic twin returned the Central Bank table. _fx_answer's gate only knew Arabic rate
words, so the English phrasing fell through to the search leg and refused.

This widens the gate for a message with no Arabic letters, names the currency from its
English words, and answers in English from the same keyless feed with its date.
"""
import os
import sys

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()

def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)

s = swap('VERSION = "3.5.306"', 'VERSION = "3.5.307"', "version")

old_gate = (
    '    low = _loose_ar(str(msg or "").lower())\n'
    '    if not any(w in low for w in ("\u0633\u0639\u0631", "\u0628\u0643\u0627\u0645", "\u0628\u0643\u0645", "\u0643\u0627\u0645", "price")):\n'
    '        return None\n'
    '    unit = next((u for u in _FX_UNITS if u[0] in low), None)\n'
    '    if not unit:\n'
    '        return None\n'
)
new_gate = (
    '    low = _loose_ar(str(msg or "").lower())\n'
    '    # 3.5.307: a question with no Arabic letters is answered in English, and the gate\n'
    '    # has to recognise its wording or the rate ask falls through to the search leg.\n'
    '    # No digits: a question carrying an amount is a conversion, and the converter\n'
    '    # keeps it. This leg answers the rate for one unit only.\n'
    '    _en_fx = (not _re.search(r"[\\u0600-\\u06FF]", str(msg or ""))\n'
    '              and not _re.search(r"\\d", str(msg or "")))\n'
    '    # The collapsed copy folds doubled letters ("dollar" -> "dolar"), so English\n'
    '    # words are matched on the message itself.\n'
    '    _en_low = str(msg or "").lower()\n'
    '    _en_rate_words = ("rate", "exchange", "how much", "worth", "in egp", "in pounds",\n'
    '                      "in egyptian")\n'
    '    if not any(w in low for w in ("\u0633\u0639\u0631", "\u0628\u0643\u0627\u0645", "\u0628\u0643\u0645", "\u0643\u0627\u0645", "price")):\n'
    '        if not (_en_fx and any(w in _en_low for w in _en_rate_words)):\n'
    '            return None\n'
    '    unit = next((u for u in _FX_UNITS if u[0] in low), None)\n'
    '    if not unit and _en_fx:\n'
    '        # Order matters: "dollar" before "pound", so "the dollar to Egyptian pound"\n'
    '        # answers the dollar and not the sterling.\n'
    '        _en_units = (("usd", "USD"), ("dollar", "USD"), ("eur", "EUR"), ("euro", "EUR"),\n'
    '                     ("gbp", "GBP"), ("sterling", "GBP"), ("pound", "GBP"),\n'
    '                     ("sar", "SAR"), ("saudi riyal", "SAR"), ("riyal", "SAR"),\n'
    '                     ("aed", "AED"), ("dirham", "AED"))\n'
    '        _hit = next((u for u in _en_units if u[0] in _en_low), None)\n'
    '        if _hit:\n'
    '            unit = (_hit[0], _hit[1], _hit[0])\n'
    '    if not unit:\n'
    '        return None\n'
)
s = swap(old_gate, new_gate, "gate")

old_tail = (
    '    fig = ("%.2f" % per).rstrip("0").rstrip(".")\n'
    '    if day:\n'
)
new_tail = (
    '    fig = ("%.2f" % per).rstrip("0").rstrip(".")\n'
    '    if _en_fx:\n'
    '        _en_name = {"USD": "The US dollar", "EUR": "The euro", "GBP": "The pound sterling",\n'
    '                    "SAR": "The Saudi riyal", "AED": "The UAE dirham"}.get(unit[1], "It")\n'
    '        if day:\n'
    '            return ("%s is about %s Egyptian pounds today, a reference rate last updated "\n'
    '                    "%s (open.er-api.com)." % (_en_name, fig, day))\n'
    '        return ("%s is about %s Egyptian pounds, a reference rate from open.er-api.com."\n'
    '                % (_en_name, fig))\n'
    '    if day:\n'
)
s = swap(old_tail, new_tail, "tail")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
