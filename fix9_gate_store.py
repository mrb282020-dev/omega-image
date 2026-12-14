"""3.5.339: the queue/cap gate stops paying Neon on every turn, and fails open when it is slow.

Two things this fixes, both introduced by the 14 Dec queue/cap patch (3.5.332):

1. _msg_day_bump ran CREATE TABLE IF NOT EXISTS before every INSERT, so every single message
   paid a DDL round trip to Neon (a schema check plus a lock) before the answer leg started.
   The table is created once per process now.
2. The gate's store work had no ceiling: a slow or unreachable Neon held the turn for as long
   as the driver waited, before any answer work began. The count and the bump now have a wall
   clock (GATE_STORE_BUDGET, 1.5s); a store that misses it is skipped for GATE_STORE_COOL
   seconds (300) and the turn runs uncounted - the daily cap is a fairness limit, never a
   reason to make a visitor wait or to fail a turn.

Also adds the stage markers that isolate the gate: gate_in (request -> gate), gate_out (gate
done), so the next probe says exactly what the gate cost.

Applies after 3.5.338 (fix8_stage_markers.py).
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %s matched %d times, expected %d" % (tag, n, count))
    return s.replace(old, new)


# 1) one DDL per process, a wall clock on the store, and a circuit breaker -------------------
s = swap(
    'def _msg_day_bump(key: str) -> int:\n'
    '    """Count this turn. One statement, so two workers cannot lose a message."""\n'
    '    day = _tool_day()\n'
    '    try:\n'
    '        _neon_sql("CREATE TABLE IF NOT EXISTS omega_msg_day (client_id text NOT NULL, "\n'
    '                  "day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day))",\n'
    '                  [])\n'
    '        _neon_sql("INSERT INTO omega_msg_day(client_id,day,n) VALUES($1,$2::date,1) "\n'
    '                  "ON CONFLICT (client_id,day) DO UPDATE SET n=omega_msg_day.n+1",\n'
    '                  [str(key)[:120], day])\n'
    '    except Exception:  # noqa: BLE001 - the count is best effort, the turn is not\n'
    '        pass\n',
    'GATE_STORE_BUDGET = 1.5     # seconds the gate may spend on the store\n'
    'GATE_STORE_COOL = 300.0     # seconds the store is skipped after it misses that budget\n'
    '_MSG_DDL = {"done": False}\n'
    '_MSG_STORE = {"slow_until": 0.0, "last_ms": 0}\n'
    '\n'
    '\n'
    'def _msg_ddl_once() -> None:\n'
    '    """3.5.339: the table is created once per process, not once per message.\n'
    '\n'
    '    The bump ran CREATE TABLE IF NOT EXISTS before every INSERT, so every message paid a\n'
    '    DDL round trip (schema check plus lock) to Neon before the answer leg started.\n'
    '    """\n'
    '    if _MSG_DDL["done"]:\n'
    '        return\n'
    '    _neon_sql("CREATE TABLE IF NOT EXISTS omega_msg_day (client_id text NOT NULL, "\n'
    '              "day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day))",\n'
    '              [])\n'
    '    _MSG_DDL["done"] = True\n'
    '\n'
    '\n'
    'def _gate_store_call(fn, *args, **kwargs):\n'
    '    """Run one store call under a wall clock. None means "too slow, run uncounted".\n'
    '\n'
    '    3.5.339: a slow Neon used to hold the whole turn before any answer work began. A\n'
    '    fairness counter is never a reason to make a visitor wait, so a store that misses\n'
    '    GATE_STORE_BUDGET is skipped for GATE_STORE_COOL seconds and the turn goes through.\n'
    '    """\n'
    '    _now = _time.time()\n'
    '    if float(_MSG_STORE.get("slow_until") or 0.0) > _now:\n'
    '        return None\n'
    '    _t0 = _now\n'
    '    try:\n'
    '        import concurrent.futures as _cf  # noqa: PLC0415\n'
    '        with _cf.ThreadPoolExecutor(max_workers=1) as _ex:\n'
    '            _fut = _ex.submit(fn, *args, **kwargs)\n'
    '            _res = _fut.result(timeout=GATE_STORE_BUDGET)\n'
    '        _MSG_STORE["last_ms"] = int((_time.time() - _t0) * 1000)\n'
    '        return _res\n'
    '    except Exception as exc:  # noqa: BLE001 - a slow or dead store fails open\n'
    '        _MSG_STORE["slow_until"] = _time.time() + GATE_STORE_COOL\n'
    '        _MSG_STORE["last_ms"] = int((_time.time() - _t0) * 1000)\n'
    '        try:\n'
    '            logging.getLogger("omega.webchat").warning(\n'
    '                "gate store skipped for %.0fs after %dms: %r",\n'
    '                GATE_STORE_COOL, _MSG_STORE["last_ms"], exc)\n'
    '        except Exception:  # noqa: BLE001 - a log line never fails a turn\n'
    '            pass\n'
    '        return None\n'
    '\n'
    '\n'
    'def _msg_day_bump(key: str) -> int:\n'
    '    """Count this turn. One statement, so two workers cannot lose a message."""\n'
    '    day = _tool_day()\n'
    '    try:\n'
    '        _gate_store_call(_msg_ddl_once)\n'
    '        _gate_store_call(\n'
    '            _neon_sql,\n'
    '            "INSERT INTO omega_msg_day(client_id,day,n) VALUES($1,$2::date,1) "\n'
    '            "ON CONFLICT (client_id,day) DO UPDATE SET n=omega_msg_day.n+1",\n'
    '            [str(key)[:120], day])\n'
    '    except Exception:  # noqa: BLE001 - the count is best effort, the turn is not\n'
    '        pass\n',
    "gate-store")

# 2) the count read goes through the same wall clock ------------------------------------------
s = swap(
    '    try:\n'
    '        r = _neon_sql("SELECT n FROM omega_msg_day WHERE client_id=$1 AND day=$2::date",\n'
    '                      [str(key)[:120], day])\n'
    '        n = int((((r or {}).get("rows") or [{}])[0]).get("n") or 0)\n'
    '    except Exception:  # noqa: BLE001 - an unreadable store never blocks a turn\n'
    '        n = 0\n',
    '    try:\n'
    '        r = _gate_store_call(\n'
    '            _neon_sql, "SELECT n FROM omega_msg_day WHERE client_id=$1 AND day=$2::date",\n'
    '            [str(key)[:120], day])\n'
    '        n = int((((r or {}).get("rows") or [{}])[0]).get("n") or 0)\n'
    '    except Exception:  # noqa: BLE001 - an unreadable store never blocks a turn\n'
    '        n = 0\n',
    "gate-count")

# 3) the gate, isolated in the stage timeline -------------------------------------------------
s = swap(
    '    _gate = None\n'
    '    try:\n'
    '        _gate = await _web_gate(request)\n',
    '    _stage("gate_in")\n'
    '    _gate = None\n'
    '    try:\n'
    '        _gate = await _web_gate(request)\n',
    "gate-in")

s = swap(
    '    if _gate and _gate.get("resp") is not None:\n'
    '        return _gate["resp"]\n',
    '    _stage("gate_out")\n'
    '    if _gate and _gate.get("resp") is not None:\n'
    '        return _gate["resp"]\n',
    "gate-out")

s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.339"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.339 (gate: one DDL, wall clock, fail open)")
