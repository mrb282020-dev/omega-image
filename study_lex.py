"""3.5.323: Egyptian words in a study answer, and a line that asks for the answers.

Main approved both on 14 Dec 09:59, with four conditions on the word map: whole word only,
never inside a code block or a quotation, a small closed list, and tested on at least eight
real answers word by word before it ships.

Measured on 3.5.321, on the client path: study answers drifted out of Egyptian into other
dialects - "شنو سرعة الضوء؟" (Gulf/Iraqi), "جرب حل هالمسألة" (Levantine) - and into MSA
("ما هو اسم الموجة"). The map below is exactly the list Main approved, nothing wider.

Measured on 3.5.322: the closing line was appended after a blank line, and a later
guard on the route collapses two or more spaces and newlines into one space, so the line
landed glued to the last question. One newline survives that guard; two do not.

The closing line goes on a quiz answer only: Arabic, no code block, has a question, and is
either marked as a quiz (اختبار / اختبر / سؤال / امتحان) or carries two or more numbered
lines. A plain answer that happens to end with a question is left alone.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.321"', 'VERSION = "3.5.323"', "version")

HELPER = r'''_EG_MAP = (
    ("شنو", "إيه"),
    ("شو", "إيه"),
    ("إيش", "إيه"),
    ("شلون", "إزاي"),
    ("كيف", "إزاي"),
    ("هالمسألة", "المسألة دي"),
    ("هيك", "كده"),
)

_EG_PROTECT = _re.compile(r"(```.*?```|«[^»]*»|\"[^\"]*\"|\u201c[^\u201d]*\u201d)", _re.S)


def _eg_words(ans):
    """3.5.322: the closed Egyptian map, whole words only, outside code and quotations."""
    _s = str(ans or "")
    if not _s or not _re.search(r"[\u0600-\u06FF]", _s):
        return ans
    _out = []
    _changed = False
    for _part in _EG_PROTECT.split(_s):
        if not _part:
            continue
        if _part.startswith("```") or _part.startswith("«") or _part.startswith('"') or _part.startswith("\u201c"):
            _out.append(_part)
            continue
        _t = _part
        for _a, _b in _EG_MAP:
            _pat = r"(?<![\u0600-\u06FF])" + _re.escape(_a) + r"(?![\u0600-\u06FF])"
            _t2 = _re.sub(_pat, _b, _t)
            if _t2 != _t:
                _changed = True
                _t = _t2
        _out.append(_t)
    if not _changed:
        return ans
    return "".join(_out)


def _study_close(ans):
    """3.5.322: a quiz answer ends by asking for the answers."""
    _s = str(ans or "")
    if len(_s) < 40 or len(_s) > 4000:
        return ans
    if "```" in _s or not _re.search(r"[\u0600-\u06FF]", _s):
        return ans
    if "\u061f" not in _s:
        return ans
    if "أصححلك" in _s or "جاوبني" in _s:
        return ans
    _quiz = bool(_re.search(r"اختبار|اختبر|سؤال|امتحان", _s))
    if not _quiz:
        _quiz = len(_re.findall(r"(?:^|\n)\s*\d{1,2}\s*[.)\-\u2013]", _s)) >= 2
    if not _quiz:
        return ans
    return _s.rstrip() + "\nجاوبني وأنا أصححلك."


'''

s = swap('def _study_shape(ans):', HELPER + 'def _study_shape(ans):', "helpers")

old_call = (
    '                # 3.5.321: a study answer\'s questions, one per line.\n'
    '                try:\n'
    '                    resp["answer"] = _study_shape(resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
)
new_call = (
    '                # 3.5.321: a study answer\'s questions, one per line.\n'
    '                try:\n'
    '                    resp["answer"] = _study_shape(resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
    '                # 3.5.322: Egyptian words, then the line that asks for the answers.\n'
    '                try:\n'
    '                    resp["answer"] = _eg_words(resp["answer"])\n'
    '                    resp["answer"] = _study_close(resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
)
s = swap(old_call, new_call, "call")

old_guard = (
    '                try:\n'
    '                    if _visible_len(resp.get("answer")) == 0:\n'
    '                        resp["answer"] = ("مش قادر أرد دلوقتي، جرّب تاني "\n'
    '                                          "بعد لحظة.")\n'
    '                except Exception:  # noqa: BLE001 - a reply is never lost to a guard\n'
    '                    pass\n'
)
new_guard = (
    '                try:\n'
    '                    if _visible_len(resp.get("answer")) == 0:\n'
    '                        # 3.5.322 (Main 09:59): one more try before the apology. A student\n'
    '                        # who answered the quiz and gets an apology is worse off than one\n'
    '                        # who waits a few more seconds.\n'
    '                        try:\n'
    '                            _r2 = await _webchat_impl(request)\n'
    '                            if isinstance(_r2, dict) and _visible_len(_r2.get("answer")) > 0:\n'
    '                                resp = _r2\n'
    '                        except Exception:  # noqa: BLE001 - the retry never blocks the apology\n'
    '                            pass\n'
    '                    if _visible_len(resp.get("answer")) == 0:\n'
    '                        resp["answer"] = ("مش قادر أرد دلوقتي، جرّب تاني "\n'
    '                                          "بعد لقطة.")\n'
    '                except Exception:  # noqa: BLE001 - a reply is never lost to a guard\n'
    '                    pass\n'
)
new_guard = new_guard.replace("بعد لقطة.", "بعد لحظة.")
s = swap(old_guard, new_guard, "guard")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.323")
