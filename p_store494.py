#!/usr/bin/env python3
"""3.5.494: a body is whole when it ends on a terminal mark, not when it is long enough.

The defect, reproduced live on 3.5.493: «يا عم أنا تايه في الدنيا دي، عايز أشتغل أونلاين في
البيت، أعمل إيه؟» came back as «حدد مهارة مطلوبة زي الجرافيك ديزاين، البر» - 42 characters,
ending inside «البرمجة». The path is _knowledge_answer, the branch the no-source net takes for
a question that needs no live source. Its acceptance test was:

    _bad = (not out) or len(out) < 40 or bool(_NOSOURCE_RE.search(out))

A torn 42-character body passes all three, which is why every cut the trainer saw landed just
over forty characters: forty was where the acceptance test stopped caring.

Three changes:
  1. _ends_whole: a body is whole when it ends on a terminal mark. A known refusal is whole by
     definition (the code wrote it), and a body with fewer than three words is not judged.
  2. _knowledge_answer's acceptance uses it instead of a length floor.
  3. The last gate before the client reads the text - the boundary stage - replaces any short,
     multi-word, non-refusal body that is still torn with the honest busy line, so a fragment
     from any leg cannot reach a customer.
"""
import hashlib
import sys

BASE_MD5 = "433ba3df869f7fa10fafc1dace6a05c0"  # served 3.5.493
FROM_VERSION = 'VERSION = "3.5.493"'
TO_VERSION = 'VERSION = "3.5.494"'

HELPER = '''_WHOLE_END = (".", "؟", "!", "…", ")", "]", "»", "۔", "”")


def _ends_whole(txt) -> bool:
    """3.5.494 (Main 13:46): wholeness is a terminal mark, not a character count.

    A length floor was standing in for a completeness test: a 42-character fragment ending
    inside a word passed it, and every cut the trainer measured landed just over forty
    characters because forty was where the acceptance stopped caring. A known refusal is whole
    by definition - the code wrote the sentence - and a body of fewer than three words is too
    short to judge by punctuation.
    """
    s = str(txt or "").strip()
    if not s:
        return False
    if s.endswith(_WHOLE_END):
        return True
    if _NOSOURCE_RE.search(s) or any(_x in s for _x in _REFUSAL_STEMS):
        return True
    return len(s.split()) < 3


def _torn_boundary(answer, sources, msg=""):
    """3.5.494 (Main 13:46): a fragment never reaches a client.

    A short, multi-word body that still ends inside a word came out of some leg torn. Half a
    sentence with no error in it is worse than an honest line, so the answer becomes the busy
    line and the sources go with it. No try/except here on purpose: the call sits inside the
    boundary stage's existing guard, and a new swallowed exception is a CI ratchet failure.
    """
    _bt = str(answer or "")
    if (_visible_len(_bt) < 160 and len(_bt.split()) >= 4
            and not _ends_whole(_bt) and not _dead_answer(_bt)):
        logging.getLogger("omega.webchat").warning(
            "torn answer replaced at the boundary %s msg_len=%d",
            _evt("torn_boundary", "WC018"), len(str(msg or "")))
        return _dead_turn_line(msg), []
    return answer, sources


'''

A_HELPER = "def _cut_answer(ans, msg) -> bool:"

A_ACCEPT = """        _bad = (not out) or len(out) < 40 or bool(_NOSOURCE_RE.search(out))"""
A_ACCEPT_NEW = """        # 3.5.494: the length floor is not the test - a torn body is short and passes it.
        _bad = (not out) or len(out) < 8 or bool(_NOSOURCE_RE.search(out)) or not _ends_whole(out)"""

A_BOUNDARY = """        try:
            _fin_txt = str(answer or "")"""
A_BOUNDARY_NEW = """        try:
            # 3.5.494 (Main 13:46): the last gate before a client reads the text.
            answer, sources = _torn_boundary(answer, sources, msg)
            _fin_txt = str(answer or "")"""

PAIRS = [
    (A_HELPER, HELPER + A_HELPER),
    (A_ACCEPT, A_ACCEPT_NEW),
    (A_BOUNDARY, A_BOUNDARY_NEW),
    (FROM_VERSION, TO_VERSION),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.493 bytes (%s)" % (path, md5))
        return 2
    for anchor, _new in PAIRS:
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR appears %d times (expected 1): %r" % (n, anchor[:70]))
            return 3
    out = src
    for anchor, new in PAIRS:
        out = out.replace(anchor, new, 1)
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: %d anchors, version 3.5.494, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
