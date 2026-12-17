"""3.5.523 shape tests: the four items, checked on the patched file, before and after."""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
fails = []


def want(cond, what):
    if not cond:
        fails.append(what)


# 1. the renderer keeps the closing line out of the last item
want("lastRaw='';" in s, "md declares lastRaw")
want("lastRaw = (li ? li[1] : oli[2]);" in s, "md records the item text")
want("!gap && line.trim() && !/[.!?" in s, "the continuation rule tests the item's ending")
want("!gap && line.trim()){\n" not in s.replace("!gap && line.trim() && !/[.!?", ""),
     "the old unconditional merge is gone")

# 2. one marker per row
want('            out.append("%d. %s" % (i, ln[2:]))' in s, "row is numbered without a dash")
want('out.append("- %d. %s"' not in s, "no dash on a numbered row")

# 3. 410/411: the guest door
want('"/personality", "/api/style-pref",' in s, "both paths are on the public list")
want('("GET", "/personality"): ("public", 120),' in s, "personality is public")
want('("GET", "/api/style-pref"): ("public", 60),' in s, "style-pref get is public")
want('("POST", "/api/style-pref"): ("public", 30),' in s, "style-pref post is public")
want('("GET", "/personality"): ("session"' not in s, "no session gate left on personality")
want('    "/personality",\n' in s, "personality is a first-visit path")
want(s.count('sub = str(_mem_ident(request)[0] or "").strip()') == 2,
     "both style-pref handlers resolve the identity through _mem_ident")
want('        sess = _read_session(request) or {}\n        sub = str(sess.get("sub") or "").strip()' not in s,
     "no session-only identity left in the two handlers")
want('VERSION = "3.5.523"' in s, "version is 3.5.523")

# the report path is untouched apart from the marker
want('parts += ["", "لو حاجة منها غلط' in s, "the report still builds its own blank line")

if fails:
    print("FAIL " + p)
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("ok " + p)
