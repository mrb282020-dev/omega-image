#!/usr/bin/env python3
"""3.5.496 test: the legs are measured, and both give-up branches name themselves.

Log-only build. The test therefore checks three things: the timing line carries both the time
and the deadline, both give-up sites call the branch logger with distinct names, and nothing in
the deadline arithmetic changed - Main's instruction was to measure before touching it.

Usage:
  python test_store496.py omega/api.py --baseline   # must FAIL (495 has no leg timing)
  python test_store496.py omega/api.py              # must PASS
"""
import hashlib
import re
import sys

BASE_MD5 = "bbb488487485595fd18cc51207b268b2"
VERSION = 'VERSION = "3.5.496"'
DEADLINE_ARITH = "_eff = _cap(min(timeout, 20.0, max(2.0, min(_left, _share))))"


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    src = open(path, encoding="utf-8").read()

    if baseline:
        if "answered in %.2fs (deadline %.2fs)" in src:
            print("BASELINE DID NOT FAIL: 495 already logs the leg timing")
            return 1
        assert "pool %s %s answered%s" in src, "the 495 answered line is not where expected"
        print("BASELINE FAIL reproduced: 495 logs that a leg answered, not how long it took or "
              "what deadline it was given, and neither give-up site names its branch")
        return 0

    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    assert VERSION in src, "version is not 3.5.496"
    assert md5 != BASE_MD5, "this is still the 3.5.495 bytes"

    # 1. the timing line
    m = re.search(r'log\.info\("pool %s %s answered in %\.2fs \(deadline %\.2fs\)%s", name, model,\s*\n\s*_time\.time\(\) - float\(_lt0 or _time\.time\(\)\), float\(_eff or 0\.0\),', src)
    assert m, "the answered line does not carry the elapsed time and the deadline"
    assert src.count("_lt0 = _time.time()") == 2, "both call sites must set the leg clock"

    # 2. both give-up branches name themselves, distinctly
    assert src.count("_gave_up_branch(") == 3, "the helper and its two call sites are expected"
    assert '_gave_up_branch("busy_after_single_leg"' in src, "the busy site does not name itself"
    assert '_gave_up_branch("cut_after_single_leg"' in src, "the cut site does not name itself"
    assert '_stage("gave_up_cut")' in src, "the cut site does not set its own stage"
    assert "give_up branch=%s" in src, "the line does not carry the branch field"

    # 3. the deadline arithmetic is untouched - measure first, change later
    assert DEADLINE_ARITH in src, "the deadline arithmetic changed in a measuring build"
    assert src.count("max(2.0, min(_left, _share))") == 1, "a second deadline rule appeared"

    print("PASS: the answered line carries time and deadline for both call sites, both give-up "
          "branches name themselves with distinct stages, and the deadline arithmetic is "
          "byte-identical (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
