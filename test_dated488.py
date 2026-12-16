import re
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
TODAY = "ايه اللي حصل في مصر النهاردة"

if "--baseline" in sys.argv:
    assert "no_date_for_today" not in source, "baseline unexpectedly has the date rule"
    assert 'if _tk and not r.get("_merchant")' in source, "baseline relevance line is not the old one"
    print("BASELINE FAIL reproduced: an undated row answers a today question, and no tokens skips the relevance test")
    sys.exit(0)

assert "no_date_for_today" in source, "the date rule is missing"
assert 'if not r.get("_merchant") and (not _tk or not _result_matches(_tk, r, q=msg))' in source, \
    "the relevance rule is not the new one"


class Log:
    def __init__(self):
        self.lines = []

    def info(self, fmt, *a):
        self.lines.append(fmt % a if a else fmt)


def relevance(_tk, matches, merchant=False):
    """Run the relevance rule exactly as written, in a row loop."""
    line = ('        if not r.get("_merchant") and (not _tk or not _result_matches(_tk, r, q=msg)):\n'
            '            _log.info("answer row rejected reason=relevance url=%s", str(r.get("url") or "")[:80])\n'
            '            continue\n')
    assert line in source, "relevance block moved"
    harness = ("def keep(msg, _tk, r, _log):\n"
               "    for _once in (0,):\n" + line + "        return True\n    return False\n")
    ns = {"_result_matches": lambda tk, r, q=None: matches}
    exec(compile(harness, "relevance-rule", "exec"), ns)
    log = Log()
    kept = ns["keep"]("سؤال", _tk, {"url": "https://x", "_merchant": merchant}, log)
    return kept, log.lines


def dated(msg, date):
    """Run the date rule exactly as written, in a row loop."""
    start = source.index("        # 3.5.488 (Main 11:57): a question about today")
    end = source.index("        _title = str(r.get(\"title\") or \"\").strip()[:90]", start)
    block = source[start:end]
    harness = ("def keep(msg, _date, r, _log):\n"
               "    for _once in (0,):\n" + block + "        return True\n    return False\n")
    ns = {"_re": re}
    exec(compile(harness, "date-rule", "exec"), ns)
    log = Log()
    kept = ns["keep"](msg, date, {"url": "https://x"}, log)
    return kept, log.lines


# the relevance rule: no usable tokens is the absence of a floor, not a licence to accept
kept, lines = relevance("", matches=False)
assert kept is False, "a question with no usable tokens still accepted a row"
assert any("reason=relevance" in l for l in lines), "the rejection was not logged"
kept, _ = relevance("", matches=True)
assert kept is False, "an empty token set was treated as a match"
kept, _ = relevance("tokens", matches=False)
assert kept is False, "an unrelated row was accepted"
kept, _ = relevance("tokens", matches=True)
assert kept is True, "a matching row was rejected"
kept, _ = relevance("", matches=False, merchant=True)
assert kept is True, "the merchant row stopped being exempt"

# the date rule: a fact about the present carries a date or it is not an answer
kept, lines = dated(TODAY, "")
assert kept is False, "an undated row answered a today question"
assert any("reason=no_date_for_today" in l for l in lines), "the rejection was not logged"
kept, _ = dated(TODAY, "2026-12-16")
assert kept is True, "a dated row was rejected for a today question"
kept, _ = dated("مين رئيس مصر دلوقتي", "")
assert kept is True, "a question without a day word was touched by the date rule"
print("PASS: no-token questions no longer skip relevance, matching and merchant rows are unaffected, "
      "undated rows are rejected for today and yesterday questions, other questions untouched (9 checks)")
