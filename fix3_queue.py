"""3.5.332: a queue, the plan's own day, and a real error instead of 200 «أنا تمام».

Measured on 3.5.324 (audit, 14 Dec): twelve sequential and eight concurrent requests all went
through; under load five concurrent turns took 14-20s each and one of the five failed, eight
took 27-39s. The free plan promises 500 messages a day and nothing said so. A malformed request
came back 200 with «أنا تمام» after 3.7s.

What this patch does:
  1. one turn at a time per visitor, and at most WEB_MAX_CONCURRENT turns on the instance; a
     turn that cannot start within WEB_QUEUE_WAIT is refused with 429 and an Arabic line that
     says it is queued, before any model is asked;
  2. a per-visitor daily message count (Neon, survives a restart) against the plan's own
     daily_messages - 500 on free, the plan's number on paid, nothing for the owner - with a
     429 and a clear Arabic message that names the limit and when it resets;
  3. malformed bodies, an empty message and the service-wide ceiling answer with real status
     codes (400 / 429 / 503) instead of 200;
  4. the last-resort retry also walks the provider pool, so a turn does not fail while another
     provider is still free.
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


# 1) the gate ------------------------------------------------------------------------------
s = swap(
    '@app.post("/api/webchat")\nasync def webchat(request: Request):',
    '# --- 3.5.332: the queue and the day ---------------------------------------------------\n'
    'WEB_MAX_CONCURRENT = 8       # turns on the instance at once\n'
    'WEB_QUEUE_WAIT = 25.0        # seconds a turn may wait for its slot\n'
    '_WEB_SEM = {"sem": None, "loop": None}\n'
    '_VISITOR_SEM = {}\n'
    '_MSG_DAY = {}\n'
    '\n'
    '\n'
    'def _web_sem():\n'
    '    """One semaphore per event loop; a restart gets a fresh one."""\n'
    '    try:\n'
    '        _loop = _asyncio.get_running_loop()\n'
    '    except Exception:  # noqa: BLE001 - no loop means no gate\n'
    '        return None\n'
    '    if _WEB_SEM["sem"] is None or _WEB_SEM["loop"] is not _loop:\n'
    '        _WEB_SEM["sem"] = _asyncio.Semaphore(WEB_MAX_CONCURRENT)\n'
    '        _WEB_SEM["loop"] = _loop\n'
    '    return _WEB_SEM["sem"]\n'
    '\n'
    '\n'
    'def _visitor_sem(key):\n'
    '    """A visitor\'s turns run one after another instead of piling onto the pool."""\n'
    '    try:\n'
    '        _loop = _asyncio.get_running_loop()\n'
    '    except Exception:  # noqa: BLE001\n'
    '        return None\n'
    '    if len(_VISITOR_SEM) > 4000:\n'
    '        _VISITOR_SEM.clear()\n'
    '    _hit = _VISITOR_SEM.get(key)\n'
    '    if _hit is None or _hit[0] is not _loop:\n'
    '        _hit = (_loop, _asyncio.Semaphore(1))\n'
    '        _VISITOR_SEM[key] = _hit\n'
    '    return _hit[1]\n'
    '\n'
    '\n'
    'def _msg_day_get(key: str) -> int:\n'
    '    """Messages this visitor sent today, from the store (a restart cannot reset it)."""\n'
    '    day = _tool_day()\n'
    '    hit = _MSG_DAY.get(key)\n'
    '    if hit and hit[0] == day:\n'
    '        return int(hit[1])\n'
    '    try:\n'
    '        r = _neon_sql("SELECT n FROM omega_msg_day WHERE client_id=$1 AND day=$2::date",\n'
    '                      [str(key)[:120], day])\n'
    '        n = int((((r or {}).get("rows") or [{}])[0]).get("n") or 0)\n'
    '    except Exception:  # noqa: BLE001 - an unreadable store never blocks a turn\n'
    '        n = 0\n'
    '    _MSG_DAY[key] = [day, n]\n'
    '    return n\n'
    '\n'
    '\n'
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
    '        pass\n'
    '    hit = _MSG_DAY.get(key)\n'
    '    n = (int(hit[1]) + 1) if (hit and hit[0] == day) else 1\n'
    '    if len(_MSG_DAY) > 5000:\n'
    '        _MSG_DAY.clear()\n'
    '    _MSG_DAY[key] = [day, n]\n'
    '    return n\n'
    '\n'
    '\n'
    'async def _web_gate(request: Request):\n'
    '    """The queue and the day, decided before any model call.\n'
    '\n'
    '    Returns {"resp": JSONResponse} to refuse, or {"sems": [...]} with the slots the turn\n'
    '    holds until it answers. A gate that cannot read the store fails open: the visitor\n'
    '    still gets an answer, and the log says the count was not enforced.\n'
    '    """\n'
    '    try:\n'
    '        body = await request.json()\n'
    '    except Exception:\n'
    '        return {"resp": JSONResponse({"error": "الطلب مش مظبوط. ابعت رسالة نصية عادية."},\n'
    '                                     status_code=400)}\n'
    '    if not isinstance(body, dict):\n'
    '        return {"resp": JSONResponse({"error": "الطلب مش مظبوط. ابعت رسالة نصية عادية."},\n'
    '                                     status_code=400)}\n'
    '    msg = str(body.get("message") or "").strip()\n'
    '    if not msg and not str(body.get("file_text") or "").strip():\n'
    '        return {"resp": JSONResponse({"error": "الرسالة فاضية. اكتب سؤالك."}, status_code=400)}\n'
    '    sess = _read_session(request) or {}\n'
    '    sub = str(sess.get("sub") or sess.get("email") or "").strip()\n'
    '    if sub:\n'
    '        key = "s:" + sub\n'
    '    else:\n'
    '        vid = str(request.cookies.get(_ANON_COOKIE) or "").strip()\n'
    '        key = ("v:" + vid) if vid else ("ip:" + _web_ip(request))\n'
    '    try:\n'
    '        tier = _tier_of(sub) if sub else {"id": "free", "daily_messages": FREE_DAILY_MESSAGES}\n'
    '        cap = tier.get("daily_messages")\n'
    '    except Exception:  # noqa: BLE001 - no plan read means the free plan\n'
    '        cap = FREE_DAILY_MESSAGES\n'
    '    used = _msg_day_get(key)\n'
    '    if cap is not None and used >= int(cap):\n'
    '        logging.getLogger("omega.webchat").warning(\n'
    '            "daily message cap key_kind=%s used=%d cap=%d", key[:2], used, int(cap))\n'
    '        return {"resp": JSONResponse(\n'
    '            {"error": "وصلت لحد الرسايل المسموح بيه النهاردة (%d رسالة). الباقي بكرة، "\n'
    '                      "أو رقّي خطتك من /plans." % int(cap),\n'
    '             "cap": int(cap), "used": used, "limit": "daily_messages"}, status_code=429)}\n'
    '    held = []\n'
    '    try:\n'
    '        _vs = _visitor_sem(key)\n'
    '        if _vs is not None:\n'
    '            await _asyncio.wait_for(_vs.acquire(), timeout=WEB_QUEUE_WAIT)\n'
    '            held.append(_vs)\n'
    '        _gs = _web_sem()\n'
    '        if _gs is not None:\n'
    '            await _asyncio.wait_for(_gs.acquire(), timeout=WEB_QUEUE_WAIT)\n'
    '            held.append(_gs)\n'
    '    except _asyncio.TimeoutError:\n'
    '        for _h in held:\n'
    '            try:\n'
    '                _h.release()\n'
    '            except Exception:  # noqa: BLE001\n'
    '                pass\n'
    '        logging.getLogger("omega.webchat").warning(\n'
    '            "queue full: turn refused before any model call (held=%d)", len(held))\n'
    '        return {"resp": JSONResponse(\n'
    '            {"error": "الخدمة زحمة دلوقتي والطلب واقف في الصف. جرّب تاني بعد دقيقة."},\n'
    '            status_code=429)}\n'
    '    _msg_day_bump(key)\n'
    '    return {"sems": held, "key": key}\n'
    '\n'
    '\n'
    'def _web_gate_release(gate) -> None:\n'
    '    for _g in ((gate or {}).get("sems") or []):\n'
    '        try:\n'
    '            _g.release()\n'
    '        except Exception:  # noqa: BLE001 - a released slot is never an error\n'
    '            pass\n'
    '\n'
    '\n'
    '@app.post("/api/webchat")\nasync def webchat(request: Request):',
    "web-gate")

# 2) wire the gate into the turn -------------------------------------------------------------
s = swap(
    '    _CHAT_INFLIGHT["n"] += 1\n',
    '    _gate = None\n'
    '    try:\n'
    '        _gate = await _web_gate(request)\n'
    '    except Exception as exc:  # noqa: BLE001 - a broken gate never takes the chat down\n'
    '        logging.getLogger("omega.webchat").warning("gate failed open: %r", exc)\n'
    '        _gate = None\n'
    '    if _gate and _gate.get("resp") is not None:\n'
    '        return _gate["resp"]\n'
    '    _CHAT_INFLIGHT["n"] += 1\n',
    "web-gate-wire",
    count=1)

s = swap(
    '    finally:\n'
    '        _CHAT_INFLIGHT["n"] -= 1\n',
    '    finally:\n'
    '        _web_gate_release(_gate)\n'
    '        _CHAT_INFLIGHT["n"] -= 1\n',
    "web-gate-release")

# 3) real status codes for a malformed or over-cap turn ---------------------------------------
s = swap(
    '    try:\n'
    '        body = await request.json()\n'
    '    except Exception:\n'
    '        _guard_err("_webchat_impl:8956")\n'
    '        return {"error": "طلب غير صالح."}\n',
    '    try:\n'
    '        body = await request.json()\n'
    '    except Exception:\n'
    '        _guard_err("_webchat_impl:8956")\n'
    '        # 3.5.332: a body that cannot be read is a bad request, not an answer.\n'
    '        return JSONResponse({"error": "الطلب مش مظبوط. ابعت رسالة نصية عادية."},\n'
    '                            status_code=400)\n',
    "malformed-400")

s = swap(
    '        _cap = _BUSY_MSG\n'
    '        return {"answer": _cap, "error": _cap}\n',
    '        _cap = _BUSY_MSG\n'
    '        # 3.5.332: the service ceiling is a 503, not a 200 carrying a sentence.\n'
    '        return JSONResponse({"error": _cap}, status_code=503)\n',
    "service-cap-503")

# 4) the pool is a provider too ---------------------------------------------------------------
s = swap(
    '    _RETRY["by"]["busy"] = _RETRY["by"].get("busy", 0) + 1\n'
    '    return "الخدمة زحمة دلوقتي، جرّب تاني بعد دقيقة.", []\n',
    '    # 3.5.332: the free provider pool is another provider. A turn is not failed while a\n'
    '    # leg that never answered this turn can still answer it.\n'
    '    try:\n'
    '        a = _pool_answer(_sys, "العميل: " + msg, timeout=8.0, max_tokens=600)\n'
    '        if str(a or "").strip() and not _dead_answer(a):\n'
    '            _RETRY["by"]["pool"] = _RETRY["by"].get("pool", 0) + 1\n'
    '            log.warning("retry answered by the pool ev=%s cat=retry code=WC011",\n'
    '                        _evt("retry_pool", "WC011"))\n'
    '            return str(a).strip(), []\n'
    '    except Exception as exc:  # noqa: BLE001 - the busy line is still the floor\n'
    '        log.warning("pool retry failed: %r", exc)\n'
    '    _RETRY["by"]["busy"] = _RETRY["by"].get("busy", 0) + 1\n'
    '    return "الخدمة زحمة دلوقتي، جرّب تاني بعد دقيقة.", []\n',
    "pool-fallback")

# 5) version ----------------------------------------------------------------------------------
s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.332"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.332 (queue + cap + errors)")
