"""3.5.374: an address is not a person, so strangers do not queue behind each other.

Measured on 3.5.371: six concurrent turns, six separate cookie jars, six different visitor
ids — and every one of them waited 11 to 33 seconds for a two-word answer, with the last
refused by the queue after 25 seconds. The cause is the visitor queue's key: on a first turn
the visitor has no id yet, so the key falls back to the request's address, and every stranger
behind that address shares one semaphore of size one. Egypt's mobile carriers put thousands of
people behind one address, so the second customer arriving slows the first.

A real identity keeps one turn at a time, which is what that queue is for. An address gets a
small pool instead: enough that strangers do not wait on each other, small enough that one
address cannot flood the instance. The instance-wide ceiling is untouched.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.374"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '    _hit = _VISITOR_SEM.get(key)\n'
    '    if _hit is None or _hit[0] is not _loop:\n'
    '        _hit = (_loop, _asyncio.Semaphore(1))\n'
    '        _VISITOR_SEM[key] = _hit\n',
    '    _hit = _VISITOR_SEM.get(key)\n'
    '    if _hit is None or _hit[0] is not _loop:\n'
    '        # 3.5.374 (Main 17:54): an address is not a person. A first turn has no visitor\n'
    '        # id yet, so its key is the address, and a lock of one made every stranger\n'
    '        # behind the same carrier NAT wait for the one in front. An identity keeps one\n'
    '        # turn at a time; an address gets a small pool. The instance ceiling is unchanged.\n'
    '        _n = WEB_ADDR_CONCURRENT if str(key).startswith("ip:") else 1\n'
    '        _hit = (_loop, _asyncio.Semaphore(_n))\n'
    '        _VISITOR_SEM[key] = _hit\n',
    "addr-pool",
)

s = swap(
    'WEB_QUEUE_WAIT = 25.0        # seconds a turn may wait for its slot\n',
    'WEB_QUEUE_WAIT = 25.0        # seconds a turn may wait for its slot\n'
    'WEB_ADDR_CONCURRENT = 4      # 3.5.374: turns at once for one address that has no visitor id yet\n',
    "addr-const",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.374 (an address gets a pool, not a lock)")
