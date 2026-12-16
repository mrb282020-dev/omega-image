"""3.5.510: put the Cloudflare Workers AI leg back with a slug a real call has answered."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

BLOCK = '    # 3.5.510 (Main 17:44): Cloudflare Workers AI is back, and the slug is one a real call has\n    # answered. 3.4.295 removed this leg for good after its pool call answered 401\n    # "Authentication error" on the model slug; the dashboard now shows the account has spent\n    # 0 of its 10,000 free neurons a day, so nothing was ever tried again. The playground\n    # answered @cf/meta/llama-3.3-70b-instruct-fp8-fast with "okok" on 16 Dec, which is the\n    # evidence that comment asked for. The guards were already here: _pool_entries drops the\n    # leg without an account id and again once _cf_text_allowed() is false, _pool_call builds\n    # the /ai/run/<model> shape for a cloudflare:// url, and the walk meters one text call\n    # before it asks, so the day\'s allowance cannot be spent in an hour. A leg that fails is\n    # cooled and the walk moves on, exactly like every other provider.\n    ("cloudflare", "cloudflare://workers-ai",\n     ("CLOUDFLARE_API_TOKEN", "CF_API_TOKEN"),\n     ["@cf/meta/llama-3.3-70b-instruct-fp8-fast"]),\n'

OLD = "_POOL_DEFS = (\n"
assert s.count(OLD) == 1
s = s.replace(OLD, OLD + BLOCK)

assert s.count('VERSION = "3.5.509"') == 1
s = s.replace('VERSION = "3.5.509"', 'VERSION = "3.5.510"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
