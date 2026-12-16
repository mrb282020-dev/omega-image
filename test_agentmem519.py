"""3.5.519: the agent's history and notes survive a restart. Exits 1 on api.py that lacks the mirror.

Static checks on the source, then the mirror block itself is run against the repo's real
omega.memory and omega.db with a fake store: written, restarted with the file deleted, restored.
"""
import importlib
import io
import json
import os
import sys
import tempfile
import threading
import logging

src = io.open(sys.argv[1], encoding="utf-8").read()
fails = []
BEGIN = "# --- 3.5.519 agent memory begin ---"
END = "# --- 3.5.519 agent memory end ---"

if src.count(BEGIN) != 1 or src.count(END) != 1:
    print("FAIL")
    print(" - the agent memory block is not there exactly once")
    sys.exit(1)
if src.count('VERSION = "3.5.519"') != 1 or 'VERSION = "3.5.518"' in src:
    fails.append("version is not 3.5.519")
block = src[src.index(BEGIN):src.index(END) + len(END)]
for hook in ("add_message", "recent_messages", "clear_history", "add_note", "search_notes", "all_notes"):
    if "_agent_memory.%s = " % hook not in block:
        fails.append("memory.%s is not wrapped" % hook)
if "except Exception:  # noqa: BLE001\n        pass" in block or "except Exception:\n        pass" in block:
    fails.append("the mirror swallows a failure")
if "DELETE FROM omega_kv" in block:
    fails.append("the mirror deletes from the store")

# --- behaviour ------------------------------------------------------------------------------
sys.path.insert(0, os.environ.get("OMEGA_APP_DIR", "/app"))
tmp = tempfile.mkdtemp(prefix="am519-")
STORE = {"fail_read": False, "fail_write": False, "kv": {}, "sets": 0}


def fake_neon(query, params=None):
    if STORE["fail_read"]:
        return None
    k = params[0]
    if k in STORE["kv"]:
        return {"rows": [{"v": STORE["kv"][k]}]}
    return {"rows": []}


def fake_kv_set(k, v):
    if STORE["fail_write"]:
        return False
    STORE["kv"][k] = v
    STORE["sets"] += 1
    return True


class FakeApp:
    def get(self, *a, **k):
        return lambda f: f


def boot(db_name):
    """A fresh process: new database file, memory module reloaded, block executed."""
    os.environ["DATABASE_PATH"] = os.path.join(tmp, db_name)
    from omega import config, db, memory
    config.get_settings.cache_clear()
    db._initialised.clear()
    importlib.reload(memory)
    ns = {"__name__": "omega.api", "__package__": "omega", "json": json, "threading": threading,
          "logging": logging, "execute": db.execute, "_neon_sql": fake_neon, "_kv_set": fake_kv_set,
          "app": FakeApp(), "Request": object, "JSONResponse": dict, "_owner_ok": lambda r: True}
    exec(compile(block, "api_block", "exec"), ns)
    return ns, memory


def settle(ns):
    t = ns["_AM"]["last_thread"]
    if t is not None:
        t.join(5)
    ns["_AM"]["last_thread"] = None


def check(cond, what):
    if not cond:
        fails.append(what)


U = "wa:201000000001"
KEY = "agentmem:" + U

# 1. written
ns, mem = boot("one.db")
mem.add_message(U, "user", "ازيك")
mem.add_message(U, "assistant", "تمام الحمد لله")
settle(ns)
mem.add_note(U, "بيحب الشاي")
settle(ns)
check(KEY in STORE["kv"], "nothing was written to the store")
stored = json.loads(STORE["kv"].get(KEY, "{}"))
check(len(stored.get("m", [])) == 2 and len(stored.get("n", [])) == 1, "the stored copy is missing rows")

# 2. restarted with the file gone
sets_before = STORE["sets"]
ns, mem = boot("two.db")
hist = mem.recent_messages(U)
check([h["content"] for h in hist] == ["ازيك", "تمام الحمد لله"], "history did not come back after a restart")
check([n["content"] for n in mem.all_notes(U, 10)] == ["بيحب الشاي"], "the note did not come back")
check(mem.search_notes(U, "الشاي") != [], "search_notes does not see the restored note")

# 3. a turn that adds nothing writes nothing
check(ns["_am_flush"](U) is False, "an unchanged user was written again")
settle(ns)
check(STORE["sets"] == sets_before, "the store was written with no new facts")
check(ns["_am_flush"]("wa:never-seen") is False and "agentmem:wa:never-seen" not in STORE["kv"],
      "a user never loaded was written")

# 4. a real new turn after the restore is added to, not replacing, the stored copy
mem.add_message(U, "user", "فكرني بالمعاد")
mem.add_message(U, "assistant", "حاضر")
settle(ns)
stored = json.loads(STORE["kv"][KEY])
check(len(stored["m"]) == 4 and stored["m"][0][1] == "ازيك", "the new turn replaced older history")

# 5. store unreachable at first sight: the reply path works, the stored copy is not touched
before = STORE["kv"][KEY]
STORE["fail_read"] = True
ns, mem = boot("three.db")
try:
    mem.recent_messages(U)
    mem.add_message(U, "user", "سؤال والمخزن واقع")
    mem.add_message(U, "assistant", "رد برضه")
except Exception as exc:  # the reply must not depend on the store
    fails.append("a dead store broke the turn: %r" % exc)
settle(ns)
check(STORE["kv"][KEY] == before, "a user whose copy could not be read was written over it")
check(ns["_AM"]["read_failed"] >= 1, "the failed read was not counted")
STORE["fail_read"] = False
mem.add_message(U, "user", "المخزن رجع")
mem.add_message(U, "assistant", "تمام")
settle(ns)
stored = json.loads(STORE["kv"][KEY])
texts = [m[1] for m in stored["m"]]
check(texts[:4] == ["ازيك", "تمام الحمد لله", "فكرني بالمعاد", "حاضر"] and "المخزن رجع" in texts
      and "سؤال والمخزن واقع" in texts, "the stored history and the turns made while it was down were not both kept")

# 6. a failed write is logged, counted, and never raised
STORE["fail_write"] = True
try:
    mem.add_message(U, "user", "x")
    mem.add_message(U, "assistant", "y")
except Exception as exc:
    fails.append("a failed write broke the turn: %r" % exc)
settle(ns)
check(ns["_AM"]["write_failed"] >= 1, "the failed write was not counted")
STORE["fail_write"] = False

# 7. trim is explicit and keeps the newest
V = "tg:777"
ns, mem = boot("four.db")
for i in range(130):
    mem.add_message(V, "user", "q%d" % i)
    mem.add_message(V, "assistant", "a%d" % i)
settle(ns)
stored = json.loads(STORE["kv"]["agentmem:" + V])
check(len(stored["m"]) == 200, "the cap is not 200 messages: %d" % len(stored["m"]))
check(stored["m"][-1][1] == "a129", "the newest turn was dropped")
check(ns["_AM"]["trimmed_messages"] > 0, "the trim was silent")

# 8. clearing the history is stored too
mem.clear_history(V)
settle(ns)
check(json.loads(STORE["kv"]["agentmem:" + V])["m"] == [], "a cleared history came back")

# 9. an unreadable stored copy is left alone
STORE["kv"]["agentmem:bad"] = "{not json"
ns, mem = boot("five.db")
mem.add_message("bad", "user", "a")
mem.add_message("bad", "assistant", "b")
settle(ns)
check(STORE["kv"]["agentmem:bad"] == "{not json", "an unreadable copy was overwritten")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: history and notes are written through, restored after a restart with the file gone, "
      "and never written over an unread copy")
