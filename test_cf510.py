"""3.5.510: the Cloudflare Workers AI leg is back, with a slug a real call has answered."""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
fails = []

SLUG = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

# The leg exists, first in the walk, with the verified slug and both token spellings.
m = re.search(r"_POOL_DEFS = \((.*?)\n\)\n", src, re.S)
if not m:
    fails.append("_POOL_DEFS not found")
    body = ""
else:
    body = m.group(1)

entry = re.search(r'\("cloudflare",\s*"cloudflare://workers-ai",\s*\("CLOUDFLARE_API_TOKEN",\s*"CF_API_TOKEN"\),\s*\[([^\]]*)\]\)', body)
if not entry:
    fails.append("no cloudflare entry in _POOL_DEFS")
else:
    if SLUG not in entry.group(1):
        fails.append("the verified slug is not the one in the entry")
    first = [ln for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")][0]
    if "cloudflare" not in first:
        fails.append("cloudflare is not the first leg: %r" % first.strip()[:60])

# A slug the catalogue no longer lists must not come back with the entry.
for old in ("@cf/meta/llama-3.1-8b-instruct",):
    if re.search(r'\("cloudflare".*?%s' % re.escape(old), body, re.S):
        fails.append("the retired slug is back in the cloudflare entry")

# The guards and the metering this leg depends on must all still be in place.
for label, needle in [
    ("the account-id guard", 'if name == "cloudflare" and not (os.environ.get("CLOUDFLARE_ACCOUNT_ID")'),
    ("the daily text allowance guard", 'if name == "cloudflare" and not _cf_text_allowed():'),
    ("the cloudflare:// url handling", 'startswith("cloudflare://")'),
    ("the per-day text meter in the walk", 'if name == "cloudflare":\n                _cf_meter("text")'),
    ("the daily cap", "_CF_TEXT_DAY_CAP = "),
]:
    if needle not in src:
        fails.append("missing: %s" % label)

# A failing leg must not end the turn: the walk must keep going on an exception.
if "_guard_err(\"_pool_answer:2807\")" not in src:
    fails.append("the per-leg exception fall-through changed shape")

if fails:
    print("FAIL", path)
    for x in fails:
        print("  " + x)
    sys.exit(1)
print("PASS", path)
