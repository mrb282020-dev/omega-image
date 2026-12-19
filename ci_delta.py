"""Fail when a branch adds a swallow or a raw urlopen that the base commit did not have.

ci_guard.py holds each file's count against a baseline, which is right for the tree as a whole
but blind to churn: delete one `except Exception: pass` and add another in the same file, and
the count is unchanged, so the gate passes while the new code arrived with a swallow in it.
That happened four times on 19 December, and each time the hosting agent unwrapped it by hand
at the deploy.

This compares the branch against the commit it was built on, per file, so a new one fails on
the branch instead of at the deploy.

Usage: python ci_delta.py <base_app_root> <head_app_root>
"""
import sys
from pathlib import Path

from ci_guard import measure


def counts(root):
    _dups, urlopen, swallow, parse_errors, _files = measure(Path(root))
    return ({rel: len(lines) for rel, lines in urlopen.items()},
            {rel: len(lines) for rel, lines in swallow.items()},
            parse_errors)


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: ci_delta.py <base_app_root> <head_app_root>")
        return 2
    base_url, base_sw, _ = counts(sys.argv[1])
    head_url, head_sw, parse_errors = counts(sys.argv[2])

    problems = []
    for rule, base, head in (("raw urlopen", base_url, head_url),
                             ("`except ...: pass`", base_sw, head_sw)):
        for rel in sorted(set(base) | set(head)):
            was, now = base.get(rel, 0), head.get(rel, 0)
            if now > was:
                problems.append("%s: %s %d -> %d" % (rule, rel, was, now))

    for rel, lineno, msg in sorted(parse_errors):
        problems.append("cannot parse %s at line %s: %s" % (rel, lineno, msg))

    print("delta: urlopen %d -> %d, swallowed exceptions %d -> %d"
          % (sum(base_url.values()), sum(head_url.values()),
             sum(base_sw.values()), sum(head_sw.values())))
    if problems:
        print("FAILED - this branch adds %d thing(s) the base commit did not have:" % len(problems))
        for p in problems:
            print("  " + p)
        print("A new guard should not arrive with a swallow in it: handle the error, or let it raise.")
        return 1
    print("PASSED - nothing added against the base commit")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# The message is written for the person who has to unwrap it at 2am, not for the linter.
