import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3588334
BASE_MD5 = "a238167b1d4489a5718e8974ec92da8e"
PAIRS = [('def _neon_sql(query: str, params=None):\n', 'def _store_time(kind, ms, ok):\n    """3.5.490 (Main 12:27): time every statement, so a turn\'s store cost is a sum and not a\n    guess. One log line per slow statement (200ms or more) or failure, plus a running total in\n    the store diag; the counters never raise into the caller.\n    """\n    try:\n        _STORE_DIAG["ms"] = round(float(_STORE_DIAG.get("ms") or 0.0) + float(ms), 1)\n        _STORE_DIAG["n"] = int(_STORE_DIAG.get("n") or 0) + 1\n    except Exception:  # noqa: BLE001 - a counter never costs a statement\n        logging.getLogger("omega.mem").info("store timing counter skipped %s", _evt("store_time", "KV003"))\n    if ms >= 200.0 or not ok:\n        logging.getLogger("omega.mem").info(\n            "store stmt kind=%s ms=%.0f ok=%s %s", kind, ms, ok, _evt("store_stmt", "KV004"))\n\n\ndef _neon_sql(query: str, params=None):\n'), ('    if not dsn:\n        _KV["err"] = "no DATABASE_URL"\n        return None\n    try:\n', '    if not dsn:\n        _KV["err"] = "no DATABASE_URL"\n        return None\n    _q0 = _time.time()\n    _kind = (str(query or "").strip().split(" ", 1)[0].upper() or "?")[:12]\n    try:\n'), ('                _KV["mode"] = "neon-http-keepalive"\n                return json.loads(_raw.decode("utf-8"))\n', '                _KV["mode"] = "neon-http-keepalive"\n                _store_time(_kind, (_time.time() - _q0) * 1000.0, True)\n                return json.loads(_raw.decode("utf-8"))\n'), ('        _KV["err"] = repr(exc)[:200]\n        logging.getLogger("omega.mem").info("neon sql failed: %r", exc)\n', '        _KV["err"] = repr(exc)[:200]\n        _store_time(_kind, (_time.time() - _q0) * 1000.0, False)\n        logging.getLogger("omega.mem").info("neon sql failed: %r", exc)\n'), ('        logging.getLogger("omega.slow").warning(\n            "slow request %s route=%s seconds=%.2f store_touched=%s kind=%s",\n            _evt("slow_request", "WC026"), _path, _dt,\n            bool(int(_STORE_DIAG.get("ops") or 0) != _ops0), "probe" if _probe else "visitor")\n', '        # 3.5.490 (Main 12:24): which container served this request, so a lingering old\n        # instance after a deploy can be told apart from the new one. Render sets HOSTNAME to\n        # the container\'s own name; the process start time separates two boots of one name.\n        if not _BOOT_T0.get("at"):\n            _BOOT_T0["at"] = _time.time()\n        import os as _osx\n        _boot = "%s/%d/%d" % ((_osx.environ.get("HOSTNAME") or "local"), _osx.getpid(), int(_BOOT_T0.get("at") or 0.0))\n        logging.getLogger("omega.slow").warning(\n            "slow request %s route=%s seconds=%.2f store_touched=%s kind=%s boot=%s",\n            _evt("slow_request", "WC026"), _path, _dt,\n            bool(int(_STORE_DIAG.get("ops") or 0) != _ops0), "probe" if _probe else "visitor", _boot)\n'), ('_SLOW_REQ = {"probe_at": 0.0}\n', '_SLOW_REQ = {"probe_at": 0.0}\n_BOOT_T0 = {"at": 0.0}\n')]


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), hashlib.md5(base).hexdigest()) == (BASE_LEN, BASE_MD5), (
        "wrong release base: %s" % hashlib.md5(base).hexdigest())
    out = base.decode("utf-8")
    for old, new in PAIRS:
        assert out.count(old) == 1, "anchor count %d" % out.count(old)
        out = out.replace(old, new, 1)
    assert out.count('VERSION = "3.5.489"') == 1
    out = out.replace('VERSION = "3.5.489"', 'VERSION = "3.5.491"', 1)
    ast.parse(out)
    p.write_bytes(out.encode("utf-8"))
    print("release api.py", len(out.encode("utf-8")), hashlib.md5(out.encode("utf-8")).hexdigest())


main()
