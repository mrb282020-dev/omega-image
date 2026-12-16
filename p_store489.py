import ast
import hashlib
from pathlib import Path
import sys

BASE_LEN = 3584249
BASE_MD5 = "9bdfc255ba38a8406a7c7d43031530bd"
PAIRS = [('def _health_state() -> dict:\n', 'def _health_state_uncached() -> dict:\n'), ('@app.get("/health")\ndef health(request: Request):\n', '_HEALTH_STATE_CACHE = {"at": 0.0, "val": None}\n\n\ndef _health_state() -> dict:\n    """3.5.489 (Main 12:15): /health rebuilt the provider chain and the pool capacity on every\n    request - 3 to 7 seconds on a fresh container, while /ready answered in 0.04s from a cached\n    verdict. The state is memoised for five seconds. The version string does not come from here,\n    so a five second old status can never hide a new build.\n    """\n    _now = _time.time()\n    _c = _HEALTH_STATE_CACHE\n    if _c["val"] is not None and (_now - float(_c["at"] or 0.0)) < 5.0:\n        return _c["val"]\n    _val = _health_state_uncached()\n    _c["val"] = _val\n    _c["at"] = _now\n    return _val\n\n\n@app.get("/health")\ndef health(request: Request):\n'), ('        host = dsn.split("@", 1)[-1].split("/")[0].split("?")[0]\n        endpoint = "https://%s/sql" % host\n        body = json.dumps({"query": query, "params": params or []}).encode("utf-8")\n        req = urllib.request.Request(endpoint, data=body, method="POST", headers={\n            "content-type": "application/json",\n            "Neon-Connection-String": dsn,\n            "user-agent": "OMEGA-AI/2.0",\n        })\n        with urllib.request.urlopen(req, timeout=12) as resp:  # noqa: S310 - fixed neon host\n            _KV["ok"] = True\n            _KV["err"] = ""\n            _KV["mode"] = "neon-http"\n            return json.loads(resp.read().decode("utf-8"))\n', '        host = dsn.split("@", 1)[-1].split("/")[0].split("?")[0]\n        body = json.dumps({"query": query, "params": params or []}).encode("utf-8")\n        headers = {"content-type": "application/json",\n                   "Neon-Connection-String": dsn,\n                   "user-agent": "OMEGA-AI/2.0"}\n        # 3.5.489 (Main 12:15): one kept-alive connection per host instead of a fresh TLS\n        # handshake for every statement. A read to the cross-region Neon endpoint measured about\n        # 1.5s and most of that was the handshake; the socket is dropped only when it fails.\n        _conn = _neon_conn(host)\n        for _attempt in (1, 2):\n            try:\n                _conn.request("POST", "/sql", body=body, headers=headers)\n                _resp = _conn.getresponse()\n                _raw = _resp.read()\n                if _resp.status >= 400:\n                    raise RuntimeError("store HTTP %s" % _resp.status)\n                _KV["ok"] = True\n                _KV["err"] = ""\n                _KV["mode"] = "neon-http-keepalive"\n                return json.loads(_raw.decode("utf-8"))\n            except Exception:\n                _neon_drop(host, _conn)\n                if _attempt == 2:\n                    raise\n                _conn = _neon_conn(host)\n'), ('_KV = {"ok": None, "err": "", "mode": ""}\n', '_KV = {"ok": None, "err": "", "mode": ""}\n_NEON_LOCK = threading.Lock()\n_NEON_CONN = {"host": "", "conn": None}\n\n\ndef _neon_conn(host):\n    """The kept-alive HTTPS connection for this Neon host, opened once and reused.\n\n    3.5.489: the store had no connection reuse at all - every statement opened a new TLS\n    connection - so the handshake was paid on every read. One socket per host, guarded by a\n    lock, rebuilt only when a call actually fails.\n    """\n    import http.client as _httpc\n    with _NEON_LOCK:\n        if _NEON_CONN.get("host") != host or _NEON_CONN.get("conn") is None:\n            _old = _NEON_CONN.get("conn")\n            if _old is not None:\n                try:\n                    _old.close()\n                except Exception:  # noqa: BLE001 - a socket that is already dead is closed\n                    pass\n            _NEON_CONN["host"] = host\n            _NEON_CONN["conn"] = _httpc.HTTPSConnection(host, timeout=12)\n        return _NEON_CONN["conn"]\n\n\ndef _neon_drop(host, conn):\n    """Forget a connection that failed, so the next statement opens a fresh one."""\n    with _NEON_LOCK:\n        if _NEON_CONN.get("conn") is conn:\n            try:\n                conn.close()\n            except Exception:  # noqa: BLE001 - closing a broken socket can raise\n                pass\n            _NEON_CONN["conn"] = None\n            _NEON_CONN["host"] = ""\n\n\n')]


def main():
    p = Path(sys.argv[1])
    base = p.read_bytes()
    assert (len(base), hashlib.md5(base).hexdigest()) == (BASE_LEN, BASE_MD5), (
        "wrong release base: %s" % hashlib.md5(base).hexdigest())
    out = base.decode("utf-8")
    for old, new in PAIRS:
        assert out.count(old) == 1, "anchor count %d" % out.count(old)
        out = out.replace(old, new, 1)
    assert out.count('VERSION = "3.5.488"') == 1
    out = out.replace('VERSION = "3.5.488"', 'VERSION = "3.5.489"', 1)
    ast.parse(out)
    p.write_bytes(out.encode("utf-8"))
    print("release api.py", len(out.encode("utf-8")), hashlib.md5(out.encode("utf-8")).hexdigest())


main()
