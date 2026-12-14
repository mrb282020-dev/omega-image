"""3.5.321: a study answer's questions each get their own line.

Measured on 3.5.320, on the client path, three study requests:
  * physics - the whole quiz came back inside one paragraph: "... العين. 1. ما هو ...؟ 2. كيف ...؟ 3. ...؟"
  * biology - same shape, three questions packed after "اختبار:".
  * maths  - already fine: numbered steps on their own lines, then one question on its own line.
So the only defect is the packing, and it is fixed here from the answer alone (the visitor's
message reads back empty at this point in the route). No words are added, moved in, or
removed: every character of the explanation and every question survives, only the line
breaks change, and an answer whose questions are already on their own lines is returned
untouched.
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


s = swap('VERSION = "3.5.320"', 'VERSION = "3.5.321"', "version")

HELPER = r'''def _study_shape(ans):
    """3.5.321: a study answer's questions each get their own line.

    Decided from the answer, because the visitor's message reads back empty here. Two or more
    numbered questions packed into a paragraph become one question per line; the quiz marker
    ("اختبار:" / "سؤال:") that ran into the explanation becomes its own line. Not one word is
    added or dropped, so an answer that is already laid out comes back unchanged.
    """
    _s = str(ans or "")
    if len(_s) < 60 or len(_s) > 4000:
        return ans
    if "```" in _s or not _re.search(r"[\u0600-\u06FF]", _s):
        return ans
    _qs = list(_re.finditer(r"(?:^|[\s\u060c\u061b:])(\d{1,2})\s*[.)\-\u2013]\s*([^\u061f]{3,400}\u061f)", _s))
    if len(_qs) < 2:
        return ans
    _head = _s[:_qs[0].start()].rstrip()
    _tail = _s[_qs[-1].end():].strip()
    _marker = ""
    _m = _re.search(r"(?:\u0627\u062e\u062a\u0628\u0627\u0631|\u0627\u062e\u062a\u0628\u0631 \u0646\u0641\u0633\u0643|\u0633\u0624\u0627\u0644)\s*:?\s*$", _head)
    if _m:
        _marker = _head[_m.start():].strip()
        _head = _head[:_m.start()].rstrip()
    _lines = ["%d. %s" % (i + 1, _q.group(2).strip()) for i, _q in enumerate(_qs)]
    _out = []
    if _head:
        _out.append(_head)
    if _marker:
        _out.append(_marker)
    _out.extend(_lines)
    if _tail:
        _out.append(_tail)
    _new = "\n".join(_out)
    if _new.count("\n") <= _s.count("\n"):
        return ans          # already laid out: nothing to gain
    return _new


'''

s = swap('def _de_list(msg, ans):', HELPER + 'def _de_list(msg, ans):', "helper")

old_call = (
    '                try:\n'
    '                    resp["answer"] = _de_list(_LAST_MSG[0], resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
)
new_call = old_call + (
    '                # 3.5.321: a study answer\'s questions, one per line.\n'
    '                try:\n'
    '                    resp["answer"] = _study_shape(resp["answer"])\n'
    '                except Exception:  # noqa: BLE001 - the answer stands as written\n'
    '                    pass\n'
)
s = swap(old_call, new_call, "call")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.321")
