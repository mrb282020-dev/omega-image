#!/usr/bin/env python3
"""Write each generated doc's own age at the top of it, from the code, never by hand.

3.5.630 (Main 11:51): a state file that is fifty builds stale is worse than no state file,
because it reads as current and nobody can tell. The stamp is generated here - the version comes
from `app/omega/api.py`, the commit from git, the time from the clock - so a doc that has not been
re-stamped announces its own age instead of lying about it.

Run from the repository root before the commit: `python3 docs/stamp.py`.
"""
import datetime
import io
import os
import re
import subprocess
import sys

DOCS = ("HANDOFF.md", "REQUIREMENTS.md", "FEATURE_REGISTRY.md", "KNOWN_ISSUES.md",
        "IMPLEMENTATION_PLAN.md", "SECURITY.md", "TESTING.md", "PROJECT_CHARTER.md",
        "DECISIONS.md", "README.md")
# The version each document's content was last re-derived against. Bumping one of these is a
# deliberate act - it says "I re-read the code and the live service and the prose below matches".
# The build stamp around it is generated and moves on every release by itself.
DERIVED = {
    "HANDOFF.md": "3.5.630 (state table and the change list; the sections below it are older)",
    "REQUIREMENTS.md": "3.5.578",
    "FEATURE_REGISTRY.md": "3.5.578",
    "KNOWN_ISSUES.md": "3.5.578",
    "IMPLEMENTATION_PLAN.md": "3.5.578",
    "SECURITY.md": "3.5.578",
    "TESTING.md": "3.5.578",
    "PROJECT_CHARTER.md": "3.5.578",
    "DECISIONS.md": "3.5.630",
    "README.md": "3.5.578",
}
BEGIN = "<!-- stamp:begin -->"
END = "<!-- stamp:end -->"


def version():
    src = io.open(os.path.join("app", "omega", "api.py"), encoding="utf-8").read()
    m = re.search(r'^VERSION = "([^"]+)"', src, re.M)
    return m.group(1) if m else "unknown"


def commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:  # noqa: BLE001 - a doc without a commit is still a doc
        return "unknown"


def main():
    v, c = version(), commit()
    now = datetime.datetime.now()
    def stamp_for(name):
        derived = DERIVED.get(name, "unknown")
        return ("%s\n**Stamped by build %s, generated on top of commit `%s`, %s.** The build stamp is generated. The "
                "content below was last re-derived against **%s**; if that is older than the live "
                "`/ready` version, this document is stale - trust the live number, not the prose."
                "\n%s" % (BEGIN, v, c, now.strftime("%Y-%m-%d %H:%M").strip(), derived, END))
    changed = []
    for name in DOCS:
        path = os.path.join("docs", name)
        if not os.path.exists(path):
            continue
        text = io.open(path, encoding="utf-8").read()
        if BEGIN in text and END in text:
            new = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), stamp_for(name), text, flags=re.S)
        else:
            lines = text.split("\n")
            # after the title line, before the first blank-separated paragraph
            head = lines[0] if lines else ""
            rest = "\n".join(lines[1:]).lstrip("\n")
            new = head + "\n\n" + stamp_for(name) + "\n\n" + rest
        if new != text:
            io.open(path, "w", encoding="utf-8").write(new)
            changed.append(name)
    print("stamped %s at %s: %s" % (v, c, ", ".join(changed) or "nothing changed"))


if __name__ == "__main__":
    sys.exit(main())
