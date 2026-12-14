"""3.5.308: an amount conversion is answered by the converter, in the question's language.

Measured on 3.5.307:
  - `حول 100 دولار لمصري` and `100 دولار بكام جنيه؟` returned the Central Bank rate table
    instead of converting the amount: the source-map leg answers before the converter and
    swallows the number.
  - `how much is 100 usd in egp today?` answered "≈ 310 EGP" - a wrong figure, because the
    English wording never reached the converter and the model made the number up.

This makes the converter own any message that carries an amount and a currency in either
language, answers in the language of the question, and stops the map and the single-unit
rate leg from answering over it.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.307"', 'VERSION = "3.5.308"', "version")

# 1. the gate: English rate wording counts, and the answer follows the question's language
old_gate = (
    '    low = str(msg or "").translate(_AR_DIGIT_MAP)\n'
    '    if not any(w in low for w in ("\u062d\u0648\u0644", "\u0628\u0643\u0627\u0645", "\u0628\u0643\u0645", "\u0643\u0627\u0645", "\u0633\u0639\u0631", "convert", "\u0628\u0640")):\n'
    '        return None\n'
)
new_gate = (
    '    low = str(msg or "").translate(_AR_DIGIT_MAP)\n'
    '    _en_conv = not _re.search(r"[\\u0600-\\u06FF]", str(msg or ""))\n'
    '    _en_words = ("convert", "how much", "worth", "in egp", "in pounds", "in egyptian",\n'
    '                 "in usd", "in dollars", "in euros", "to egp", "in pounds")\n'
    '    if not any(w in low for w in ("\u062d\u0648\u0644", "\u0628\u0643\u0627\u0645", "\u0628\u0643\u0645", "\u0643\u0627\u0645", "\u0633\u0639\u0631", "convert", "\u0628\u0640")):\n'
    '        if not (_en_conv and any(w in low.lower() for w in _en_words)):\n'
    '            return None\n'
)
s = swap(old_gate, new_gate, "gate")

# 2. English currency words join the candidates, at their own position in the sentence
old_adj = (
    '    for _w, _code, _name in _FX_ADJ:\n'
    '        _i = low.find(_w)\n'
    '        if _i >= 0:\n'
    '            cands.append((_i, next((x for x in _FX_UNITS if x[1] == _code),\n'
    '                                   (_w, _code, _name))))\n'
)
new_adj = old_adj + (
    '    # 3.5.308: an English question names its currency in English.\n'
    '    if _en_conv:\n'
    '        for _w, _code in (("usd", "USD"), ("dollar", "USD"), ("eur", "EUR"),\n'
    '                          ("euro", "EUR"), ("gbp", "GBP"), ("sterling", "GBP"),\n'
    '                          ("pound", "GBP"), ("sar", "SAR"), ("riyal", "SAR"),\n'
    '                          ("aed", "AED"), ("dirham", "AED"), ("egp", "EGP"),\n'
    '                          ("egyptian", "EGP")):\n'
    '            _i = low.lower().find(_w)\n'
    '            if _i >= 0:\n'
    '                cands.append((_i, next((x for x in _FX_UNITS if x[1] == _code),\n'
    '                                       (_w, _code, _code))))\n'
)
s = swap(old_adj, new_adj, "adj")

# 3. the answer: same figures, the question's language
old_out = (
    '    if to_egp:\n'
    '        body = "%s %s = %s \u062c\u0646\u064a\u0647" % (_fmt_num(amount), src[0], "{:,.2f}".format(egp).rstrip("0").rstrip("."))\n'
    '        return body + ("\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b %s (open.er-api.com)." % day if day else\n'
    '                       "\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0645\u0646 open.er-api.com.")\n'
)
new_out = (
    '    if to_egp:\n'
    '        if _en_conv:\n'
    '            return ("%s %s = %s EGP, a reference rate last updated %s (open.er-api.com)."\n'
    '                    % (_fmt_num(amount), src[1], "{:,.2f}".format(egp).rstrip("0").rstrip("."),\n'
    '                       day)\n'
    '                    if day else\n'
    '                    "%s %s = %s EGP, a reference rate from open.er-api.com."\n'
    '                    % (_fmt_num(amount), src[1], "{:,.2f}".format(egp).rstrip("0").rstrip(".")))\n'
    '        body = "%s %s = %s \u062c\u0646\u064a\u0647" % (_fmt_num(amount), src[0], "{:,.2f}".format(egp).rstrip("0").rstrip("."))\n'
    '        return body + ("\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b %s (open.er-api.com)." % day if day else\n'
    '                       "\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0645\u0646 open.er-api.com.")\n'
)
s = swap(old_out, new_out, "out-egp")

old_out2 = (
    '    body = "%s %s = %s %s" % (_fmt_num(amount), src[0], "{:,.2f}".format(out).rstrip("0").rstrip("."), tgt[2])\n'
    '    return body + ("\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b %s (open.er-api.com)." % day if day else\n'
    '                   "\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0645\u0646 open.er-api.com.")\n'
)
new_out2 = (
    '    if _en_conv:\n'
    '        return ("%s %s = %s %s, a reference rate last updated %s (open.er-api.com)."\n'
    '                % (_fmt_num(amount), src[1], "{:,.2f}".format(out).rstrip("0").rstrip("."),\n'
    '                   tgt[1], day) if day else\n'
    '                "%s %s = %s %s, a reference rate from open.er-api.com."\n'
    '                % (_fmt_num(amount), src[1], "{:,.2f}".format(out).rstrip("0").rstrip("."),\n'
    '                   tgt[1]))\n'
    '    body = "%s %s = %s %s" % (_fmt_num(amount), src[0], "{:,.2f}".format(out).rstrip("0").rstrip("."), tgt[2])\n'
    '    return body + ("\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b %s (open.er-api.com)." % day if day else\n'
    '                   "\u060c \u0628\u0633\u0639\u0631 \u0645\u0631\u062c\u0639\u064a \u0645\u0646 open.er-api.com.")\n'
)
s = swap(old_out2, new_out2, "out-cross")

# 4. the single-unit rate leg and the source map step aside when an amount is being converted
old_fx = (
    '    low = _loose_ar(str(msg or "").lower())\n'
    '    # 3.5.307: a question with no Arabic letters is answered in English, and the gate\n'
)
new_fx = (
    '    # 3.5.308: a message that carries an amount to convert belongs to the converter, not\n'
    '    # to the one-unit rate leg.\n'
    '    try:\n'
    '        if _convert_direct(msg):\n'
    '            return None\n'
    '    except Exception:  # noqa: BLE001 - the converter never blocks a rate\n'
    '        pass\n'
    '    low = _loose_ar(str(msg or "").lower())\n'
    '    # 3.5.307: a question with no Arabic letters is answered in English, and the gate\n'
)
s = swap(old_fx, new_fx, "fx-skip")

old_map = '        kind = _SM.classify(msg)\n'
new_map = (
    '        # 3.5.308: the map answered "\u062d\u0648\u0644 100 \u062f\u0648\u0644\u0627\u0631 \u0644\u0645\u0635\u0631\u064a" with the rate table and lost the 100.\n'
    '        # An amount to convert is the converter\'s question, so the map stays silent.\n'
    '        try:\n'
    '            if _convert_direct(msg):\n'
    '                return None, []\n'
    '        except Exception:  # noqa: BLE001 - the map never fails a turn\n'
    '            pass\n'
    '        kind = _SM.classify(msg)\n'
)
s = swap(old_map, new_map, "map-skip")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
