"""3.5.504 (Main 15:28): a preview page never serves the literal canonical placeholder.

__OMEGA_CANONICAL__ was filled in only at publish, so a /build/<tok> link a client shared carried
the token itself in its canonical and og:url. A preview is served at its own address, so that is
what it claims.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

OLD = '    _html = _cl_apply_photos(hit[0], _cl_photos(tok))\n'
NEW = '    _html = _cl_apply_photos(hit[0], _cl_photos(tok))\n    # 3.5.504 (Main 15:28): the canonical address was only filled in at publish, so a preview\n    # link a client shared carried the literal placeholder in its canonical and og:url - the\n    # share card read «__OMEGA_CANONICAL__» instead of an address. A preview is served at its\n    # own URL, so that is what it claims.\n    try:\n        _pv_url = str(request.base_url).rstrip("/") + "/build/" + tok\n        _html = str(_html).replace("__OMEGA_CANONICAL__", _pv_url)\n    except Exception:  # noqa: BLE001 - a page always renders\n        pass\n'

assert s.count(OLD) == 1, "preview html line found %d times" % s.count(OLD)
assert s.count('VERSION = "3.5.503"') == 1, "version anchor missing"
s = s.replace(OLD, NEW, 1)
s = s.replace('VERSION = "3.5.503"', 'VERSION = "3.5.504"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: preview claims its own address, version 3.5.504" % path)
