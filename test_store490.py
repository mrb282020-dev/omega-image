import ast
import logging
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
tree = ast.parse(source)


def seg(name):
    hits = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    assert hits, "no function %s" % name
    return ast.get_source_segment(source, hits[-1])


if "--baseline" in sys.argv:
    assert "_store_time" not in source, "baseline already times statements"
    assert "boot=%s" not in source, "baseline already carries a boot id"
    print("BASELINE FAIL reproduced: no per-statement timing, and the slow line cannot say which container served it")
    sys.exit(0)

captured = []


class Capture(logging.Handler):
    def emit(self, record):
        captured.append(record.getMessage())


handler = Capture()
log = logging.getLogger("omega.mem")
log.addHandler(handler)
log.setLevel(logging.DEBUG)
try:
    diag = {"ops": 0}
    ns = {"_STORE_DIAG": diag, "_evt": lambda *a: "TEST", "logging": logging}
    exec(compile(ast.parse(seg("_store_time")), "store-time", "exec"), ns)
    store_time = ns["_store_time"]

    captured.clear()
    store_time("SELECT", 40.0, True)
    assert diag.get("n") == 1 and abs(float(diag.get("ms")) - 40.0) < 0.01, "the counters did not move"
    assert not captured, "a fast statement logged a line"

    captured.clear()
    store_time("INSERT", 512.0, True)
    assert diag.get("n") == 2 and abs(float(diag.get("ms")) - 552.0) < 0.01, "the total did not add up"
    assert len(captured) == 1 and "kind=INSERT" in captured[0] and "ms=512" in captured[0], captured

    captured.clear()
    store_time("SELECT", 7.0, False)
    assert len(captured) == 1 and "ok=False" in captured[0], "a failed statement did not log"
finally:
    log.removeHandler(handler)

store = seg("_neon_sql")
assert "_q0 = _time.time()" in store, "the statement clock is missing"
assert "_kind = " in store, "the statement kind is not read"
assert store.count("_store_time(_kind,") == 2, "both the success and the failure path must be timed"
assert "_store_time(_kind, (_time.time() - _q0) * 1000.0, True)" in store, "the success path is not timed"
assert "_store_time(_kind, (_time.time() - _q0) * 1000.0, False)" in store, "the failure path is not timed"

assert "_PROC_T0" not in source, "the old eager process clock is still there and it crashes at import"
assert '_BOOT_T0 = {"at": 0.0}' in source, "no lazy process start time for the boot id"
assert '_BOOT_T0["at"] = _time.time()' in source, "the boot time is never filled"
assert source.index('_BOOT_T0 = {"at": 0.0}') < source.index('import time as _time'), "the boot clock is defined below the import again"
assert "boot=%s" in source, "the slow line does not carry the boot id"
assert 'HOSTNAME' in source and 'getpid()' in source, "the boot id is not built from the container name and pid"
print("PASS: fast statements stay quiet, slow and failed ones log kind and duration, the total adds up, "
      "both store paths are timed, and the slow line names the container that served it, with a boot time that cannot crash at import (12 checks)")
