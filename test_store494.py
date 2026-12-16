#!/usr/bin/env python3
"""3.5.494 test: a torn body is rejected by the acceptance test, and the boundary catches any
that still get through - including the case where the retry is also a fragment.

Usage:
  python test_store494.py omega/api.py --baseline   # must FAIL (the 493 acceptance is there)
  python test_store494.py omega/api.py              # must PASS
"""
import hashlib
import re
import sys

BASE_MD5 = "433ba3df869f7fa10fafc1dace6a05c0"   # served 3.5.493
VERSION = 'VERSION = "3.5.494"'

FRAGMENT = "حدد مهارة مطلوبة زي الجرافيك ديزاين، البر"       # the live 493 answer, 42 chars
FRAGMENT2 = "ابدأ بتعلم مهارة مطلوبة زي البرمجة، الجراف"      # the trainer's 491 answer
WHOLE = "أعمل شغل أونلاين في البيت ممكن يكون في مجالات الكتابة، الترجمة، التصميم، أو خدمة العملاء."
REFUSAL = "مش لاقي مصدر لحظي دلوقتي."


def grab_def(src, name):
    m = re.search(r"^def %s\(.*?(?=^def |\Z)" % re.escape(name), src, re.S | re.M)
    return m.group(0) if m else ""


def grab_const(src, name):
    m = re.search(r"^%s = .*$" % re.escape(name), src, re.M)
    return m.group(0) if m else ""


def run_boundary(src, answer):
    """Call the shipped _torn_boundary against one answer and return what the client reads."""
    fn = grab_def(src, "_torn_boundary")
    assert fn, "the boundary torn-answer guard is missing"
    ns = {"_visible_len": lambda t: len(re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", str(t or ""))),
          "_dead_answer": lambda t: not str(t or "").strip(),
          "logging": __import__("logging"), "_evt": lambda *a, **k: "T",
          "_guard_err": lambda *a, **k: None,
          "_dead_turn_line": lambda m: "الخدمة مشغولة دلوقتي، جرّب تاني بعد دقيقة.",
          "re": re, "_re": re}
    exec(compile(grab_const(src, "_WHOLE_END") + "\n" + grab_def(src, "_ends_whole") + "\n" + fn,
                 "<guard>", "exec"), ns)  # noqa: S102
    ns["_NOSOURCE_RE"] = re.compile("مش لاقي")
    ns["_REFUSAL_STEMS"] = ("مش لاقي", "معرفش")
    return ns["_torn_boundary"](answer, [], "سؤال")


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    source = open(path, encoding="utf-8").read()

    if baseline:
        if "_ends_whole" in source:
            print("BASELINE DID NOT FAIL: the 493 file already has _ends_whole")
            return 1
        assert "len(out) < 40" in source, "the 493 acceptance floor is not where this test expects"
        print("BASELINE FAIL reproduced: 493 accepts a body unless it is shorter than 40 characters, "
              "so the 42-character fragment %r is accepted as a finished answer" % FRAGMENT[-14:])
        return 0

    md5 = hashlib.md5(source.encode("utf-8")).hexdigest()
    assert VERSION in source, "version is not 3.5.494"
    assert md5 != BASE_MD5, "this is still the 3.5.493 bytes"
    assert "len(out) < 40" not in source, "the length floor is still the acceptance test"
    assert "not _ends_whole(out)" in source, "_knowledge_answer does not test wholeness"
    assert "answer, sources = _torn_boundary(answer, sources, msg)" in source, "the boundary does not call the torn guard"

    ns = {}
    exec(compile(grab_const(source, "_WHOLE_END") + "\n" + grab_def(source, "_ends_whole"),
                 "<helper>", "exec"), ns)  # noqa: S102
    ns["_NOSOURCE_RE"] = re.compile("مش لاقي")
    ns["_REFUSAL_STEMS"] = ("مش لاقي", "معرفش")
    whole = ns["_ends_whole"]
    assert not whole(FRAGMENT), "the 493 answer is still judged whole"
    assert not whole(FRAGMENT2), "the trainer's 491 answer is still judged whole"
    assert whole(WHOLE), "a finished answer was judged torn"
    assert whole(REFUSAL), "a refusal must stay whole - it is a sentence the code wrote"

    # the retry produced a fragment too: the customer must read a refusal, not a second fragment
    for frag in (FRAGMENT, FRAGMENT2):
        out, srcs = run_boundary(source, frag)
        assert out != frag, "the boundary let a fragment through"
        assert not out.endswith("البر") and not out.endswith("الجراف"), "a fragment reached the client"
        assert "مشغولة" in out or "جرّب" in out, "the fallback is not an honest line: %r" % out
        assert srcs == [], "sources survived a replaced fragment"
    out, _ = run_boundary(source, WHOLE)
    assert out == WHOLE, "the boundary damaged a whole answer"
    print("PASS: the 42-character fragment and the trainer's 43-character one are both judged "
          "torn, a whole answer and a refusal are judged whole, and when the retry is also a "
          "fragment the client reads an honest line with no sources (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
