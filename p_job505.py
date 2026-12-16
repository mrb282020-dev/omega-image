"""3.5.505 (Main 15:52): a job id is not a credential.

/api/codelab/job/<id> answered anyone holding the id, and its payload carries the page's edit key.
The caller must now be the owner, or the identity that created the job - a signed session sub, or
the signed visitor id for the anonymous build that is a product feature. The owner is recorded on
the job at creation and the page record already persists the same id as "cid", so ownership
survives a restart. A record with no owner is readable by the owner only.
"""
import io
import sys

path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()

HELPER = 'def _cl_job_readable(is_owner, caller, own) -> bool:\n    """3.5.505 (Main 15:52): a job id is not a credential.\n\n    The job endpoint used to answer anyone holding the id, and its payload carries the page\'s\n    edit key - so an id that travelled in a URL or a log handed out the key. The id is still not\n    a secret; the caller now has to be the owner, or the identity that created the job (a signed\n    session sub, or the signed visitor id for the anonymous build that is a product feature).\n    A record with no owner - anything created before this build - is readable by the owner only.\n    """\n    try:\n        if is_owner:\n            return True\n        _own = str(own or "")\n        _cal = str(caller or "")\n        if not _own or not _cal:\n            return False\n        return _own == _cal\n    except Exception:  # noqa: BLE001 - an unreadable identity is not an owner\n        return False\n\n\n'
ANCHOR = '@app.get("/api/codelab/job/{jid}")'
OLD_NOTFOUND = '    if not j:\n        return JSONResponse({"error": "not_found"}, status_code=404)\n'
GUARD = '    # 3.5.505: the id is not the credential. Owner, or the identity that created the job.\n    try:\n        _is_own = bool(_owner_ok(request))\n    except Exception:  # noqa: BLE001 - an unreadable session is not the owner\n        _is_own = False\n    _caller = ""\n    if not _is_own:\n        try:\n            _cs = _read_session(request) or {}\n            _caller = str(_cs.get("sub") or _cs.get("email") or "")\n        except Exception:  # noqa: BLE001\n            _caller = ""\n        if not _caller:\n            try:\n                _caller = "anon:" + _anon_sid_of(request)\n            except Exception:  # noqa: BLE001\n                _caller = ""\n    if not _cl_job_readable(_is_own, _caller, j.get("own")):\n        return JSONResponse({"error": "not_found"}, status_code=404)\n'
OLD_PUT = '    jid = secrets.token_hex(8)\n    _cl_job_put(jid, {"status": "building", "at": _time.time()})\n    try:\n        _bsub = str((_read_session(request) or {}).get("sub") or (_read_session(request) or {}).get("email") or "")\n    except Exception:  # noqa: BLE001\n        _bsub = ""\n    _bcid = _bsub or (("anon:" + _anon_sid_of(request)) if _guest else _probe_cid())\n'
NEW_PUT = '    jid = secrets.token_hex(8)\n    try:\n        _bsub = str((_read_session(request) or {}).get("sub") or (_read_session(request) or {}).get("email") or "")\n    except Exception:  # noqa: BLE001\n        _bsub = ""\n    _bcid = _bsub or (("anon:" + _anon_sid_of(request)) if _guest else _probe_cid())\n    # 3.5.505: the job remembers who created it, so the id alone no longer reads the job - and\n    # the page record already persists the same id as "cid", so this survives a restart.\n    _cl_job_put(jid, {"status": "building", "at": _time.time(), "own": _bcid})\n'

assert s.count(ANCHOR) == 1, "job route anchor missing"
assert s.count(OLD_NOTFOUND) >= 1, "not-found block missing"
assert s.count(OLD_PUT) == 1, "build creation block found %d times" % s.count(OLD_PUT)
assert s.count('VERSION = "3.5.504"') == 1, "version anchor missing"

i = s.index(ANCHOR)
s = s[:i] + HELPER + s[i:]
j = s.index(ANCHOR)
k = s.index(OLD_NOTFOUND, j)
s = s[:k] + OLD_NOTFOUND + GUARD + s[k + len(OLD_NOTFOUND):]
s = s.replace(OLD_PUT, NEW_PUT, 1)
s = s.replace('VERSION = "3.5.504"', 'VERSION = "3.5.505"', 1)
io.open(path, "w", encoding="utf-8").write(s)
print("patched %s: job id is not a credential, version 3.5.505" % path)
