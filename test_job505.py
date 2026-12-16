"""3.5.505: a job id is not a credential, and the anonymous builder still reads its own job.

Six cases, and the anonymous one is the one that decides whether this ships at all: /api/codelab/
build is public, so a stranger with a visitor cookie builds a page and must still be able to read
the job that build created.
"""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

fails = []
m = re.search(r"^def _cl_job_readable\(", src, re.M)
if not m:
    fails.append("_cl_job_readable is missing")
    f = None
else:
    end = re.search(r"^def |^@app\.", src[m.end():], re.M)
    block = src[m.start(): m.end() + (end.start() if end else len(src))]
    ns = {}
    exec(compile(block, path, "exec"), ns)
    f = ns["_cl_job_readable"]

if f:
    cases = [
        ("owner reads any job", dict(is_owner=True, caller="", own="anon:abc"), True),
        ("anonymous creator reads own job", dict(is_owner=False, caller="anon:abc", own="anon:abc"), True),
        ("another visitor cannot read it", dict(is_owner=False, caller="anon:xyz", own="anon:abc"), False),
        ("signed-in creator reads own job", dict(is_owner=False, caller="sub-1", own="sub-1"), True),
        ("no owner on an old record, not the owner", dict(is_owner=False, caller="anon:abc", own=""), False),
        ("no identity at all", dict(is_owner=False, caller="", own="anon:abc"), False),
    ]
    for name, kw, want in cases:
        got = f(**kw)
        if got != want:
            fails.append("%s: got %s want %s" % (name, got, want))

# the route must use it, and the build route must record the owner
if "if not _cl_job_readable(_is_own, _caller, j.get(\"own\")):" not in src:
    fails.append("the job route does not call _cl_job_readable")
if '"status": "building", "at": _time.time(), "own": _bcid' not in src:
    fails.append("the build route does not record the owner on the job")

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
