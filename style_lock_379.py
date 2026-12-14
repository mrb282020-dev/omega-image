"""3.5.379 (Main 18:58): a rule shipped in code is not something the store can overwrite.

Main read the queue as "a RUN step restores old constants over patches that already ran".
The image says otherwise: the api.py in the 3.5.375 image and the api.py in the 3.5.378 image
differ only by the intended patches (the design fills, the retry height, the news walk, the
match line). No step rewrote the how-first rule; the rule is in both trees, byte for byte.

The real mechanism is one line in _house_style(): the stored style wins over the default, and
every rule we add to HOUSE_STYLE_DEFAULT is invisible on a site whose key already holds an
older style. The style trainer writes that stored value, so a trainer run silently removed
rules that a build had shipped - which is why a fix looks green on one build and gone on the
next with no code change between them.

This patch keeps the code-shipped rules in force whatever the store holds: the mandatory block
is appended when the stored style does not already carry it, and /health says whether it is on,
so the next build is checked from the host instead of from a chat reply.
"""
import io
import os
import re

p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new, 1)


MARK = "- \u0644\u0648 \u0627\u0644\u0633\u0624\u0627\u0644 \u00ab\u0625\u0632\u0627\u064a \u0623\u0639\u0645\u0644 \u062d\u0627\u062c\u0629\u061f\u00bb"

CONSTS = '''# 3.5.379 (Main 18:58): the rules that must hold on every turn, kept in code and enforced
# over whatever the store holds. _house_style() prefers the stored style, so a rule added to
# HOUSE_STYLE_DEFAULT alone never reached a site whose key already had an older style - the
# how-first rule from 3.5.375 was in the 3.5.378 image and still absent from the prompt.
_STYLE_MANDATORY_MARK = "%s"
_STYLE_MANDATORY = (
    "- \u0644\u0648 \u0627\u0644\u0633\u0624\u0627\u0644 \u00ab\u0625\u0632\u0627\u064a \u0623\u0639\u0645\u0644 \u062d\u0627\u062c\u0629\u061f\u00bb \u0641\u0627\u0644\u062c\u0648\u0627\u0628 \u0647\u0648 \u0627\u0644\u062e\u0637\u0648\u0627\u062a \u0646\u0641\u0633\u0647\u0627\u060c \u062e\u0637\u0648\u0629 \u062e\u0637\u0648\u0629\u060c \u0645\u0646 \u063a\u064a\u0631 \u0623\u064a \u0639\u0631\u0636 \u062e\u062f\u0645\u0629\\n"
    "  \u0642\u0628\u0644\u0647\u0627. \u0645\u0645\u0646\u0648\u0639 \u062a\u0637\u0644\u0628 \u0645\u0646\u0647 \u0645\u0644\u0641 \u0623\u0648 \u062a\u0642\u0648\u0644 \u0633\u0639\u0631 \u0642\u0628\u0644 \u0645\u0627 \u064a\u0643\u0648\u0646 \u062e\u062f \u0627\u0644\u062e\u0637\u0648\u0627\u062a \u0627\u0644\u0644\u064a \u0637\u0644\u0628\u0647\u0627. \u0627\u0644\u0639\u0631\u0636 \u064a\u062c\u064a\\n"
    "  \u0628\u0639\u062f \u0627\u0644\u062c\u0648\u0627\u0628\u060c \u0648\u0644\u0648 \u062c\u0627\u060c \u0641\u064a \u0633\u0637\u0631 \u0648\u0627\u062d\u062f \u0641\u064a \u0627\u0644\u0622\u062e\u0631.\\n"
    "- \u0627\u0633\u0645\u0643 \u0623\u0648\u0645\u064a\u062c\u0627\u060c \u0648\u0645\u0645\u0646\u0648\u0639 \u062a\u0646\u0627\u062f\u064a \u0627\u0644\u0639\u0645\u064a\u0644 \u0628\u0623\u064a \u0627\u0633\u0645 \u0647\u0648 \u0645\u0627 \u0642\u0627\u0644\u0647\u0648\u0634 \u0641\u064a \u0627\u0644\u0645\u062d\u0627\u062f\u062b\u0629 \u062f\u064a. \u0644\u0648 \u0645\u0627 \u0642\u0627\u0644\u0634 \u0627\u0633\u0645\u0647\u060c\\n"
    "  \u0643\u0644\u0651\u0645\u0647 \u0645\u0646 \u063a\u064a\u0631 \u0627\u0633\u0645 \u062e\u0627\u0644\u0635. \u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0644\u064a \u0641\u064a \u0627\u0644\u0633\u064a\u0627\u0642 \u0644\u064a\u0643 \u0645\u0634 \u0644\u064a\u0647.\\n"
    "- \u0644\u0648 \u0634\u063a\u0651\u0644\u062a \u0643\u0648\u062f\u060c \u0627\u0639\u0631\u0636 \u0627\u0644\u0646\u0627\u062a\u062c \u0628\u0633. \u0645\u0645\u0646\u0648\u0639 \u062a\u0643\u062a\u0628 \u00ab\u0634\u063a\u0651\u0644\u062a\u0647 \u0639\u0644\u0649 \u0633\u0627\u0646\u062f\u0628\u0648\u0643\u0633\u00bb \u0623\u0648 \u0623\u064a \u0643\u0644\u0627\u0645 \u0639\u0646 \u0625\u0646\u0643\\n"
    "  \u0634\u063a\u0651\u0644\u062a \u062d\u0627\u062c\u0629.\\n"
)


def _style_mandatory_on() -> bool:
    """True when the effective style carries the mandatory block. Read by /health."""
    try:
        return bool(_STYLE_MANDATORY_MARK) and _STYLE_MANDATORY_MARK in str(_house_style() or "")
    except Exception:  # noqa: BLE001 - a health field never fails the page
        return False


''' % MARK

s = swap("def _house_style() -> str:", CONSTS + "def _house_style() -> str:", "house_style def")

OLD = '''        # 3.5.348: the one block every visitor receives, with no personal name in it.
        text = _hs_scrub(text)'''
NEW = '''        # 3.5.348: the one block every visitor receives, with no personal name in it.
        text = _hs_scrub(text)
        # 3.5.379 (Main 18:58): the store can change the voice, not delete a rule we shipped.
        # A trainer run that wrote an older style silently removed the how-first rule, and the
        # same code answered differently on two builds. The block is appended, not merged, so
        # nothing in the stored text can cut it.
        try:
            if _STYLE_MANDATORY and _STYLE_MANDATORY_MARK not in text:
                text = text.rstrip() + "\\n" + _STYLE_MANDATORY
                logging.getLogger("omega.style").warning(
                    "mandatory style rules appended %s", _evt("style_mandatory", "ST001"))
        except Exception:  # noqa: BLE001 - the default still holds
            _guard_err("house_style:mandatory")'''
s = swap(OLD, NEW, "house_style body")

OLD2 = '''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,
            "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N,'''
NEW2 = '''    _body = {"status": st["status"], "service": get_settings().app_name, "version": VERSION,
            "style_version": _STYLE_VERSION, "style_rules": _STYLE_RULES_N,
            "style_mandatory": _style_mandatory_on(),'''
s = swap(OLD2, NEW2, "health body")

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.379"', s, count=1)
if nv != 1:
    raise SystemExit("version line matched %d times" % nv)
io.open(p, "w", encoding="utf-8").write(s)
print("style 3.5.379: mandatory style rules enforced over the store, /health reports it")
