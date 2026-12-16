"""3.5.504: a preview page never serves the literal canonical placeholder.

The publish path fills __OMEGA_CANONICAL__ with the page's public address; a /build/<tok>
preview filled nothing, so a shared preview carried the token in its canonical and og:url.
"""
import io
import re
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()

fails = []
m = re.search(r"^def _codelab_page\(tok: str, request: Request\):", src, re.M)
if not m:
    fails.append("_codelab_page not found")
    body = ""
else:
    end = re.search(r"^@app\.|^def ", src[m.end():], re.M)
    body = src[m.start(): m.end() + (end.start() if end else len(src))]
    if '.replace("__OMEGA_CANONICAL__"' not in body:
        fails.append("the preview route does not substitute the placeholder")
    if '"/build/" + tok' not in body:
        fails.append("the preview route does not claim its own address")
# the renderer must keep emitting the placeholder for the publish path to fill
if src.count('<link rel="canonical" href="__OMEGA_CANONICAL__">') != 1:
    fails.append("the renderer no longer emits the canonical placeholder")
if src.count('h = head.replace("__OMEGA_CANONICAL__"') != 1:
    fails.append("the publish substitution disappeared")

if fails:
    print("FAIL", path)
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("PASS", path)
