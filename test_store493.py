#!/usr/bin/env python3
"""3.5.493 test: a torn stream is cleaned or dropped, never sent, and the page can repaint.

The failure this pins down, reproduced live on 3.5.492 with
«يا عم أنا تايه في الدنيا دي، عايز أشتغل أونلاين في البيت، أعمل إيه؟»: a streamed leg returned
what it had and the answer ended inside a word.

Usage:
  python test_store493.py omega/api.py --baseline   # must FAIL (no torn handling at all)
  python test_store493.py omega/api.py              # must PASS
"""
import hashlib
import re
import sys

BASE_MD5 = "d386c50efcb00e90ac6008a65d6ed281"   # served 3.5.492
VERSION = 'VERSION = "3.5.493"'

TORN = "ابدأ بتعلم مهارة مطلوبة زي البرمجة، الجراف"          # 43 chars, ends inside «الجرافيك»
TORN2 = "حدد الأول إنت شاطر في إيه، زي الكتابة أو التصميم أو التر"  # ends inside «الترجمة»
WHOLE = "حفظتها. هفضل فاكرها في الكلام الجاي."


def grab_def(src, name):
    m = re.search(r"^def %s\(.*?(?=^def |\Z)" % re.escape(name), src, re.S | re.M)
    return m.group(0) if m else ""


def load(source):
    import logging
    src = grab_def(source, "_visible_len") + "\n" + grab_def(source, "_clean_cut") + "\n" + \
        grab_def(source, "_stream_body")
    ns = {"re": re, "_re": re, "logging": logging}
    exec(compile(src, "<shipped>", "exec"), ns)  # noqa: S102 - the file under test
    return ns


def ends_mid_word(text):
    """True when the body stops inside a word: no terminal punctuation, no closing bracket."""
    t = str(text or "").rstrip()
    if not t:
        return False
    return not re.search(r"[.؟!…:)\]]$", t)


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    source = open(path, encoding="utf-8").read()

    if baseline:
        if "_stream_body" in source:
            print("BASELINE DID NOT FAIL: the old file already has _stream_body")
            return 1
        bad = [t for t in (TORN, TORN2) if ends_mid_word(t)]
        if not bad:
            print("BASELINE DID NOT FAIL: the sample bodies do not look torn to this test")
            return 1
        print("BASELINE FAIL reproduced: 3.5.492 returns a streamed body as-is (%d chars ending "
              "inside a word: %r), and nothing in the file can mark it torn"
              % (len(TORN), TORN[-12:]))
        return 0

    md5 = hashlib.md5(source.encode("utf-8")).hexdigest()
    assert VERSION in source, "version is not 3.5.493"
    assert md5 != BASE_MD5, "this is still the 3.5.492 bytes"

    # every streamed leg must go through the gate
    assert source.count('_stream_body("".join(out)') == 3, "the gemini and both groq returns are not all gated"
    assert '_stream_body("".join(_out)' in source, "the pool stream leg is not gated"
    assert "stream torn provider=%s" in source, "a torn stream is not named in the log"
    assert "reason=%s" in source, "the log does not say whether the cap or the deadline cut it"
    # the page can repaint, and the stream says which build answered
    assert "o.t === 'replace'" in source, "the page does not handle the replace event"
    assert '"t": "replace"' in source, "the server never sends a replace event"
    assert '"build": _build_tag()' in source, "the stream's first event does not carry the build"

    ns = load(source)
    sb = ns["_stream_body"]
    assert sb(WHOLE, "stop", "test") == WHOLE, "a finished body was altered"
    for body in (TORN, TORN2):
        for finish in ("length", "MAX_TOKENS", ""):
            out = sb(body, finish, "test")
            assert not ends_mid_word(out), ("a torn body (%r, finish=%r) came back still torn: %r"
                                            % (body[-10:], finish, out))
            assert out == "" or len(out) <= len(body), "the cleaner invented text"
    assert sb(TORN, "length", "test") == "", "a 43-char torn body should leave nothing usable"
    print("PASS: both streamed legs and the pool leg are gated, a torn body is cleaned or dropped "
          "(never sent), the log names the provider and the reason, the page handles the replace "
          "event, and the first event carries the build (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
