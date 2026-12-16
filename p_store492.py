#!/usr/bin/env python3
"""3.5.492: hold the store's connection for the whole request-and-read cycle.

3.5.489 shared one HTTPSConnection per host, but the lock it used (_NEON_LOCK) only covered
choosing the connection. Two statements could therefore interleave on one socket, and the
second one met http.client's ResponseNotReady('Idle') - a healthy store reported as
unreachable, which is exactly what /ready showed (503, "store unreachable:
ResponseNotReady('Idle')"). The whole cycle now runs under _NEON_CYCLE, the response is drained
inside that lock, and the existing single retry (drop the connection, open a fresh one) stays
so a stale socket costs one round trip instead of a false not-ready.
"""
import hashlib
import sys

BASE_MD5 = "87e1b0e2d7001c5068142d3df0201f48"  # served 3.5.491
FROM_VERSION = 'VERSION = "3.5.491"'
TO_VERSION = 'VERSION = "3.5.492"'

LOCK_ANCHOR = '''_NEON_LOCK = threading.Lock()
_NEON_CONN = {"host": "", "conn": None}
'''
LOCK_NEW = '''_NEON_LOCK = threading.Lock()
_NEON_CONN = {"host": "", "conn": None}
# 3.5.492 (Main 12:56): the cycle lock. _NEON_LOCK guards which connection we hold; this one
# guards using it. Without it two statements interleave on one socket and the second gets
# http.client's ResponseNotReady('Idle') - a healthy store reported as unreachable.
_NEON_CYCLE = threading.Lock()
'''

CYCLE_ANCHOR = '''            try:
                _conn.request("POST", "/sql", body=body, headers=headers)
                _resp = _conn.getresponse()
                _raw = _resp.read()
                if _resp.status >= 400:
                    raise RuntimeError("store HTTP %s" % _resp.status)
'''

CYCLE_NEW = '''            try:
                # 3.5.492: request, response and read all inside one lock, so a socket is
                # never handed back with an unread body and two statements never share a
                # cycle. _resp.read() is inside the lock on purpose: it drains the body.
                with _NEON_CYCLE:
                    _conn.request("POST", "/sql", body=body, headers=headers)
                    _resp = _conn.getresponse()
                    _raw = _resp.read()
                if _resp.status >= 400:
                    raise RuntimeError("store HTTP %s" % _resp.status)
'''


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.491 bytes (%s)" % (path, md5))
        return 2
    for anchor, name in ((LOCK_ANCHOR, "connection block"), (CYCLE_ANCHOR, "cycle block"),
                         (FROM_VERSION, "version")):
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR %s appears %d times, expected 1" % (name, n))
            return 3
    out = src.replace(LOCK_ANCHOR, LOCK_NEW).replace(CYCLE_ANCHOR, CYCLE_NEW)
    out = out.replace(FROM_VERSION, TO_VERSION)
    if out.count("_NEON_CYCLE") != 2:
        print("unexpected _NEON_CYCLE count: %d" % out.count("_NEON_CYCLE"))
        return 4
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: cycle lock in place, version 3.5.492, md5 %s"
          % (path, hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
