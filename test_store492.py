#!/usr/bin/env python3
"""3.5.492 test: the store connection is held for the whole request-and-read cycle.

Why this test exists: a serial loop passed against 3.5.491 and would pass again while the bug
was still there, because the bug only appears when two statements overlap on the one kept-alive
socket. So this test runs real threads against a fake HTTPSConnection that behaves like the
real one under concurrency: if a second statement is inside the cycle when the first asks for
its response, the response call raises http.client.ResponseNotReady('Idle') - the exact error
/ready reported as "store unreachable".

Usage:
  python test_store492.py omega/api.py --baseline   # must FAIL (overlap is reachable)
  python test_store492.py omega/api.py              # must PASS (one cycle at a time, no failures)
"""
import contextvars
import hashlib
import http.client
import re
import sys
import threading
import time

BASE_MD5 = "87e1b0e2d7001c5068142d3df0201f48"
VERSION = 'VERSION = "3.5.492"'
THREADS = 16
STATEMENTS = 8


def grab_def(src, name):
    m = re.search(r"^def %s\(.*?(?=^def |\Z)" % re.escape(name), src, re.S | re.M)
    if not m:
        raise AssertionError("function %s is missing from the shipped file" % name)
    return m.group(0)


def grab_const(src, name):
    m = re.search(r"^%s = .*$" % re.escape(name), src, re.M)
    return m.group(0) if m else ""


class FakeResp:
    def __init__(self, conn):
        self.conn = conn
        self.status = 200

    def read(self):
        time.sleep(0.003)  # a cross-region body does not arrive instantly
        self.conn.leave()
        return b'{"rows": [], "rowCount": 0}'


class FakeConn:
    """One socket. Two statements inside it at once confuse the response state, as they do on a
    real http.client connection: the second getresponse() raises ResponseNotReady('Idle')."""

    every = []

    def __init__(self, host, timeout=None):
        FakeConn.every.append(self)
        self.host = host
        self.timeout = timeout
        self.active = 0
        self.peak = 0
        self.closed = False
        self.guard = threading.Lock()

    def enter(self):
        with self.guard:
            self.active += 1
            self.peak = max(self.peak, self.active)

    def leave(self):
        with self.guard:
            self.active = max(0, self.active - 1)

    def request(self, method, url, body=None, headers=None):
        if self.closed:
            raise http.client.CannotSendRequest("closed")
        self.enter()
        time.sleep(0.002)  # the write itself takes time on a real socket

    def getresponse(self):
        with self.guard:
            overlapping = self.active > 1
        if overlapping:
            self.leave()
            raise http.client.ResponseNotReady("Idle")
        return FakeResp(self)

    def close(self):
        with self.guard:
            self.closed = True
            self.active = 0


def load(source):
    """Exec the shipped connection code in a namespace with only what it touches."""
    src = "\n".join([
        grab_const(source, "_KV"),
        grab_const(source, "_NEON_LOCK"),
        grab_const(source, "_NEON_CONN"),
        grab_const(source, "_NEON_CYCLE"),
        grab_def(source, "_neon_conn"),
        grab_def(source, "_neon_drop"),
        grab_def(source, "_neon_sql"),
    ])
    import json
    import logging
    import os
    ns = {"json": json, "logging": logging, "os": os, "threading": threading, "time": time,
          "_ctxvars": contextvars, "_time": time, "_store_time": lambda *a, **k: None,
          "_sd_note": lambda *a, **k: None, "_evt": lambda *a, **k: ""}
    os.environ["DATABASE_URL"] = "postgresql://u:p@fake.neon.tech/db"
    exec(compile(src, "<shipped>", "exec"), ns)  # noqa: S102 - the file under test
    return ns


def hammer(ns):
    """Run overlapping statements on the pooled connection and count dead-store reports."""
    errors = []
    start = threading.Barrier(THREADS)

    def worker():
        start.wait()
        for _ in range(STATEMENTS):
            try:
                # _neon_sql swallows its own failures and returns None, which is exactly what
                # /ready reads as "store unreachable". A raised exception is not the signal.
                if ns["_neon_sql"]("SELECT 1") is None:
                    errors.append(str(ns["_KV"].get("err") or "None returned"))
            except Exception as exc:  # noqa: BLE001 - the failure is the measurement
                errors.append(repr(exc))

    ts = [threading.Thread(target=worker) for _ in range(THREADS)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    peak = 0
    for conn in FakeConn.every:
        peak = max(peak, conn.peak)
    return errors, peak


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    source = open(path, encoding="utf-8").read()
    http.client.HTTPSConnection = FakeConn
    FakeConn.every.clear()
    total = THREADS * STATEMENTS

    if baseline:
        errors, peak = hammer(load(source))
        if peak < 2:
            print("BASELINE DID NOT FAIL: only %d cycle(s) ever overlapped in %d statements, so "
                  "this test cannot prove the fix" % (peak, total))
            return 1
        print("BASELINE FAIL reproduced: %d statements inside one connection at once (peak %d), "
              "%d of %d reported a dead store%s"
              % (peak, peak, len(errors), total,
                 (", first: " + errors[0][:90]) if errors else ""))
        return 0

    md5 = hashlib.md5(source.encode("utf-8")).hexdigest()
    assert VERSION in source, "version is not 3.5.492"
    assert "_NEON_CYCLE = threading.Lock()" in source, "no cycle lock"
    assert "with _NEON_CYCLE:" in source, "the cycle is not under the lock"
    block = source[source.index("with _NEON_CYCLE:"):]
    end = block.find("\n            if _resp.status")
    block = block[:end] if end > 0 else block[:400]
    for need in ('_conn.request("POST"', "_conn.getresponse()", "_resp.read()"):
        assert need in block, "%s is outside the cycle lock" % need
    assert "for _attempt in (1, 2):" in source, "the single retry is gone"
    assert "_neon_drop(host, _conn)" in source, "a failed connection is not dropped"
    assert md5 != BASE_MD5, "this is still the 3.5.491 bytes"

    errors, peak = hammer(load(source))
    assert not errors, ("%d of %d overlapping statements reported a dead store on the new code, "
                        "first: %s" % (len(errors), total, errors[0][:120]))
    assert peak == 1, ("%d statements were inside the connection cycle at once; the lock does not "
                       "cover the whole cycle" % peak)
    print("PASS: the cycle lock covers request, response and read, the single retry and the drop "
          "are intact, and %d overlapping statements on one socket never had two cycles open at "
          "once (peak %d, 0 dead-store reports, md5 %s)" % (total, peak, md5))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
