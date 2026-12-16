import ast
import sys
import threading
import types
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
tree = ast.parse(source)


def seg(name):
    hits = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    assert hits, "no function %s" % name
    return ast.get_source_segment(source, hits[-1])


if "--baseline" in sys.argv:
    assert "_neon_conn" not in source, "baseline already keeps a connection"
    assert "_HEALTH_STATE_CACHE" not in source, "baseline already caches health"
    print("BASELINE FAIL reproduced: every statement opens its own TLS connection, and /health rebuilds its state per request")
    sys.exit(0)

# 1. one connection per host, reused, replaced only when dropped
ns = {"threading": threading}
head_conn = source[source.index("_NEON_LOCK = "):source.index("def _neon_conn")]
exec(compile(head_conn, "conn-head", "exec"), ns)
exec(compile(ast.parse(seg("_neon_conn")), "conn", "exec"), ns)
exec(compile(ast.parse(seg("_neon_drop")), "drop", "exec"), ns)
a = ns["_neon_conn"]("example.neon.tech")
b = ns["_neon_conn"]("example.neon.tech")
assert a is b, "the connection was not reused for the same host"
c = ns["_neon_conn"]("other.neon.tech")
assert c is not a, "a different host reused the old connection"
ns["_neon_drop"]("other.neon.tech", c)
d = ns["_neon_conn"]("other.neon.tech")
assert d is not c, "a dropped connection was handed out again"
e = ns["_neon_conn"]("example.neon.tech")
assert e is not a, "the single slot did not replace the connection after a host switch"
assert ns["_neon_conn"]("example.neon.tech") is e, "the connection for the active host is not reused"

# 2. the store uses it, and no longer opens a URL per statement
store = seg("_neon_sql")
assert "_conn = _neon_conn(host)" in store, "the store does not use the kept-alive connection"
assert "urlopen(req" not in store, "the store still opens a fresh URL per statement"
assert 'neon-http-keepalive' in store, "the mode label was not updated"

# 3. health state is memoised for five seconds, and the version never comes from it
wrapper = seg("_health_state")
assert "_health_state_uncached()" in wrapper, "the cached wrapper does not call the real state"
calls = []
clock = {"t": 1000.0}
ns2 = {"_time": types.SimpleNamespace(time=lambda: clock["t"]),
       "_health_state_uncached": lambda: calls.append(1) or {"status": "ok", "n": len(calls)}}
head = source[source.index("_HEALTH_STATE_CACHE = "):source.index("def _health_state() -> dict:")]
exec(compile(head, "cache", "exec"), ns2)
exec(compile(ast.parse(wrapper), "wrapper", "exec"), ns2)
first = ns2["_health_state"]()
second = ns2["_health_state"]()
assert len(calls) == 1 and first is second, "two calls inside the window recomputed the state"
clock["t"] += 4.9
ns2["_health_state"]()
assert len(calls) == 1, "a call just inside five seconds recomputed"
clock["t"] += 0.2
third = ns2["_health_state"]()
assert len(calls) == 2 and third is not second, "a call past five seconds did not recompute"
assert "VERSION" not in wrapper, "the health wrapper started reporting the version from the cache"
print("PASS: one connection per host reused and replaced only when dropped, the store uses it, "
      "health is memoised inside five seconds and recomputed after, version untouched (9 checks)")
