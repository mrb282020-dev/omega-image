"""3.5.513: the two sign-in offers carry a tag, and the sign-in that follows is counted."""
import ast
import io
import sys

path = sys.argv[1]
src = io.open(path, encoding="utf-8").read()
fails = []


def need(label, needle):
    if needle not in src:
        fails.append("missing: %s" % label)


def forbid(label, needle):
    if needle in src:
        fails.append("unexpected: %s" % label)


tree = ast.parse(src)
consts = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", ""):
        try:
            consts[node.targets[0].id] = ast.literal_eval(node.value)
        except Exception:  # noqa: BLE001 - not a literal, not our business
            pass

QUOTA = consts.get("_ANON_QUOTA_MSG") or ""
POOL = consts.get("_ANON_SIGNIN_LINE") or ""

# 1. Each offer carries its own tag, and only its own.
if "/auth/google?from=quota" not in QUOTA:
    fails.append("the guest-allowance line does not carry ?from=quota")
if "/auth/google?from=pool" not in POOL:
    fails.append("the shared-pool line does not carry ?from=pool")
if "from=pool" in QUOTA:
    fails.append("the guest-allowance line carries the pool tag")
if "from=quota" in POOL:
    fails.append("the shared-pool line carries the quota tag")
if "/auth/google)" in QUOTA or "/auth/google)" in POOL:
    fails.append("an offer still links to the untagged route")

# 2. The route reads the tag, and only accepts our two words.
need("the route reads the from parameter", 'request.query_params.get("from")')
need("the route stores it only for a known tag", "if _from in _SIGNIN_TAGS:")
need("the cookie is short-lived", 'resp.set_cookie(_SIGNIN_FROM_COOKIE, _from, max_age=600')
need("the tags are the two we know", '_SIGNIN_TAGS = ("quota", "pool")')

# 3. The callback counts the sign-in, on both ways home, and clears the cookie on both.
if src.count('_funnel_note("signin_" + _tag)') != 2:
    fails.append("expected the sign-in counted on both return paths, found %d"
                 % src.count('_funnel_note("signin_" + _tag)'))
if src.count("resp.delete_cookie(_SIGNIN_FROM_COOKIE)") != 2:
    fails.append("expected the tag cookie cleared on both return paths, found %d"
                 % src.count("resp.delete_cookie(_SIGNIN_FROM_COOKIE)"))
need("the tag is validated before use", 'if _tag not in _SIGNIN_TAGS:')

# 4. The serve is counted where the refusal is produced, not in the read-only check.
need("the serve counter", '_funnel_note("serve_quota")')
need("the pool serve counter", '_funnel_note("serve_pool")')
_i = src.index("def _refuse_line_for")
_j = src.index("def _model_refuse_line")
_k = src.index("_funnel_note(\"serve_quota\")")
if not (_j < _k < src.index("def _quota_set", _j)):
    fails.append("the serve counter is not inside _model_refuse_line")
if _i < _k < _j:
    fails.append("the serve counter sits inside _refuse_line_for, which the check calls")

# 5. The counts live in the existing key-value table, with no schema change.
need("the store is omega_kv", 'INSERT INTO omega_kv (k, v) VALUES ($1,')
need("the increment is atomic", "ON CONFLICT (k) DO UPDATE SET v =")
need("the key is namespaced by kind and day", '"funnel:%s:%s" % (_k, _d)')
forbid("a new table for the funnel", "CREATE TABLE IF NOT EXISTS omega_funnel")

# 6. A way to read it.
need("the funnel endpoint", '@app.get("/selftest/funnel")')
need("the endpoint is probe gated", "if not _probe_ok(request):")
need("the four numbers", '_FUNNEL_KINDS = ("serve_quota", "serve_pool", "signin_quota", "signin_pool")')

# 7. Version.
need('VERSION = "3.5.513"', 'VERSION = "3.5.513"')
forbid("the old version string", 'VERSION = "3.5.512"')

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: both offers tagged, the sign-in counted, no new table")
