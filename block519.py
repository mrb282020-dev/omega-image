# --- 3.5.519 agent memory begin ---
# The legacy agent path (WhatsApp "wa:<number>", Telegram "tg:<id>", /v1/chat) keeps its chat
# history and its remembered notes in ./data/omega.db, which a free instance loses at every
# restart. This mirrors them to Neon omega_kv, one key per user, the same write-through and
# reload shape the reminders and the jobs store already use. SQLite stays the read path; the
# store is only the durability. A failed read or write is logged and counted, never raised into
# the reply, and a user whose stored copy could not be read is never written over it.
from . import memory as _agent_memory
from .db import run as _am_db_run

_AM_MAX_MESSAGES = 200   # newest turns kept per user in the store; the agent reads the last 40
_AM_MAX_NOTES = 300      # newest notes kept per user in the store
_AM_MAX_BYTES = 900000   # one key stays under a megabyte; the oldest messages go first
_AM = {"loaded": set(), "last": {}, "lock": threading.RLock(), "flush_lock": threading.Lock(),
       "restored": 0, "persisted": 0, "skipped_same": 0, "skipped_unloaded": 0,
       "read_failed": 0, "write_failed": 0, "bad_blob": 0, "trimmed_messages": 0,
       "trimmed_notes": 0, "last_thread": None}
_AM_ORIG = {}
for _am_name in ("add_message", "recent_messages", "clear_history", "add_note",
                 "search_notes", "all_notes"):
    _AM_ORIG[_am_name] = getattr(_agent_memory, _am_name)


def _am_key(uid) -> str:
    return "agentmem:" + str(uid)[:200]


def _am_read(uid):
    """(blob, ok). ok is False when the store did not answer; a missing key is ok with ''."""
    reply = _neon_sql("SELECT v FROM omega_kv WHERE k = $1", [_am_key(uid)])
    if reply is None:
        return "", False
    rows = reply.get("rows") or []
    return (str(rows[0].get("v") or "") if rows else ""), True


def _am_local(uid):
    msgs = [[r["role"], r["content"], r["created_at"]] for r in execute(
        "SELECT role,content,created_at FROM messages WHERE user_id=? ORDER BY id", (uid,))]
    notes = [[r["content"], r["created_at"]] for r in execute(
        "SELECT content,created_at FROM notes WHERE user_id=? ORDER BY id", (uid,))]
    return msgs, notes


def _am_ensure(uid) -> bool:
    """Bring this user's stored copy into SQLite once per process. False means do not write."""
    uid = str(uid)
    if uid in _AM["loaded"]:
        return True
    log = logging.getLogger("omega.agentmem")
    try:
        blob, ok = _am_read(uid)   # the network read happens outside the lock
        if not ok:
            _AM["read_failed"] += 1
            log.warning("agent memory read failed, this user's copy is not written over")
            return False
        remote_m, remote_n = [], []
        if blob:
            try:
                data = json.loads(blob)
                remote_m = [list(x) for x in data.get("m", [])]
                remote_n = [list(x) for x in data.get("n", [])]
            except (ValueError, AttributeError, TypeError) as exc:
                _AM["bad_blob"] += 1
                log.error("agent memory blob unreadable (%s), left untouched", type(exc).__name__)
                return False
        with _AM["lock"]:
            if uid in _AM["loaded"]:
                return True
            if blob:
                local_m, local_n = _am_local(uid)
                seen_m = {tuple(x) for x in local_m}
                seen_n = {tuple(x) for x in local_n}
                add_m = [x for x in remote_m if tuple(x) not in seen_m]
                add_n = [x for x in remote_n if tuple(x) not in seen_n]
                if add_m or add_n:
                    # Older stored rows go first so the ids keep the real order.
                    _am_db_run("DELETE FROM messages WHERE user_id=?", (uid,))
                    _am_db_run("DELETE FROM notes WHERE user_id=?", (uid,))
                    for role, content, created in add_m + local_m:
                        _am_db_run("INSERT INTO messages(user_id,role,content,created_at) "
                                   "VALUES(?,?,?,?)", (uid, role, content, created))
                    for content, created in add_n + local_n:
                        _am_db_run("INSERT INTO notes(user_id,content,created_at) VALUES(?,?,?)",
                                   (uid, content, created))
                    _AM["restored"] += 1
                _AM["last"][uid] = blob
            _AM["loaded"].add(uid)
            return True
    except Exception as exc:  # noqa: BLE001 - the reply must not depend on the store
        _AM["read_failed"] += 1
        log.warning("agent memory restore failed: %r", exc)
        return False


def _am_blob(uid) -> str:
    log = logging.getLogger("omega.agentmem")
    msgs, notes = _am_local(uid)
    if len(msgs) > _AM_MAX_MESSAGES:
        drop = len(msgs) - _AM_MAX_MESSAGES
        _AM["trimmed_messages"] += drop
        log.info("agent memory trim: %d oldest messages not stored (cap %d)", drop, _AM_MAX_MESSAGES)
        msgs = msgs[drop:]
    if len(notes) > _AM_MAX_NOTES:
        drop = len(notes) - _AM_MAX_NOTES
        _AM["trimmed_notes"] += drop
        log.info("agent memory trim: %d oldest notes not stored (cap %d)", drop, _AM_MAX_NOTES)
        notes = notes[drop:]
    blob = json.dumps({"m": msgs, "n": notes}, ensure_ascii=False)
    while len(blob) > _AM_MAX_BYTES and msgs:
        step = min(10, len(msgs))
        _AM["trimmed_messages"] += step
        log.info("agent memory trim: %d oldest messages not stored (size cap)", step)
        msgs = msgs[step:]
        blob = json.dumps({"m": msgs, "n": notes}, ensure_ascii=False)
    return blob


def _am_flush(uid) -> bool:
    """Write this user's rows to the store if they changed. Never raises."""
    uid = str(uid)
    log = logging.getLogger("omega.agentmem")
    try:
        with _AM["flush_lock"]:
            if uid not in _AM["loaded"]:
                _AM["skipped_unloaded"] += 1
                return False
            blob = _am_blob(uid)
            if _AM["last"].get(uid) == blob:
                _AM["skipped_same"] += 1
                return False
            if _kv_set(_am_key(uid), blob):
                _AM["last"][uid] = blob
                _AM["persisted"] += 1
                return True
            _AM["write_failed"] += 1
            log.warning("agent memory write failed, will retry on the next change")
            return False
    except Exception as exc:  # noqa: BLE001 - the reply is already on its way
        _AM["write_failed"] += 1
        log.warning("agent memory flush failed: %r", exc)
        return False


def _am_flush_async(uid) -> None:
    t = threading.Thread(target=_am_flush, args=(uid,), daemon=True)
    _AM["last_thread"] = t
    t.start()


def _am_add_message(user_id, role, content):
    _am_ensure(user_id)
    _AM_ORIG["add_message"](user_id, role, content)
    if role == "assistant":
        _am_flush_async(user_id)


def _am_recent_messages(user_id, limit=0):
    _am_ensure(user_id)
    return _AM_ORIG["recent_messages"](user_id, limit)


def _am_clear_history(user_id):
    _am_ensure(user_id)
    _AM_ORIG["clear_history"](user_id)
    _am_flush_async(user_id)


def _am_add_note(user_id, content):
    _am_ensure(user_id)
    out = _AM_ORIG["add_note"](user_id, content)
    _am_flush_async(user_id)
    return out


def _am_search_notes(user_id, query, limit=10):
    _am_ensure(user_id)
    return _AM_ORIG["search_notes"](user_id, query, limit)


def _am_all_notes(user_id, limit=20):
    _am_ensure(user_id)
    return _AM_ORIG["all_notes"](user_id, limit)


_agent_memory.add_message = _am_add_message
_agent_memory.recent_messages = _am_recent_messages
_agent_memory.clear_history = _am_clear_history
_agent_memory.add_note = _am_add_note
_agent_memory.search_notes = _am_search_notes
_agent_memory.all_notes = _am_all_notes


@app.get("/api/agentmem")
def api_agentmem(request: Request):
    """Owner only: counters for the agent memory mirror. Numbers only, never a user or a row."""
    if not _owner_ok(request):
        return JSONResponse({"error": "owner only"}, status_code=403)
    out = {k: v for k, v in _AM.items() if isinstance(v, int)}
    out["users_loaded"] = len(_AM["loaded"])
    out.update({"cap_messages": _AM_MAX_MESSAGES, "cap_notes": _AM_MAX_NOTES})
    return out
# --- 3.5.519 agent memory end ---

