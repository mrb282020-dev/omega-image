# -*- coding: utf-8 -*-
"""3.5.389: the public tools get the aggregate ceilings the chat tools already have.

Run inside /app after omega/api.py is in place, in any order relative to tools_387 (they touch
different functions):
    cd /app && python /tmp/tools_cap_389.py

Why: /tools is free, anonymous and per visitor - measured, not assumed: a fresh IP got
left_today 8 after two runs. But 28 tools times 10 runs is 280 model calls a day from one IP,
and the counter behind that number is a dict in memory, so every deploy resets it. One
scripted visitor can spend a real provider budget, and the owner has no card and no budget.

What it does, using the numbers already in force rather than new ones:
  * _TOOL_DAILY_PER_CLIENT (200) and _TOOL_DAILY_GLOBAL (20000) now bound the public tools too.
  * The counter is the Neon table the chat tools already use, so it survives a deploy.
  * The public tools keep their own pool ("pub:" keys), so a scripted visitor cannot exhaust
    the allowance that free signed-in clients use inside the chat.
  * The per-tool cap (10 free, from the tool's own daily dict) is unchanged, and the page still
    says 10.
  * When a ceiling trips the visitor gets a plain sentence, not a silent failure.
  * If the store cannot be read, the run goes ahead on the in-memory per-tool cap and logs it:
    a database blip must not close the acquisition surface on every visitor.
"""
import io

P = "omega/api.py"
s = io.open(P, encoding="utf-8").read()
n = 0

HELPERS = '''# --- 3.5.389: the public tools get the same aggregate ceilings the chat tools already have ---
_PUB_TOOL_PREFIX = "pub:"
_PUB_TOOL_LIMIT_MSG = ("وصلت لحد الاستخدام النهاردة في الأدوات المجانية. الحد بيرجع بكرة، "
                       "والحساب المجاني بيدي حدود أعلى.")


def _pub_tool_counts(key: str):
    """(mine, total) calls today for one public-tool caller and for all of them.

    The public tools are anonymous, so they get their own pool: a scripted visitor must not be
    able to spend the allowance that free signed-in clients use inside the chat. None when the
    store cannot be read, and the caller then keeps the in-memory per-tool cap rather than
    refusing every visitor during a store blip.
    """
    try:
        if not _tool_ddl():
            return None
        day = _tool_day()
        r = _neon_sql("SELECT COALESCE(SUM(calls),0) AS n FROM omega_tool_usage "
                      "WHERE day=$1::date AND client_id=$2", [day, str(key)[:120]])
        if r is None:
            return None
        mine = int((((r.get("rows") or [{}])[0]) or {}).get("n") or 0)
        g = _neon_sql("SELECT COALESCE(SUM(calls),0) AS n FROM omega_tool_usage "
                      "WHERE day=$1::date AND client_id LIKE 'pub:%'", [day])
        if g is None:
            return None
        total = int((((g.get("rows") or [{}])[0]) or {}).get("n") or 0)
        return (mine, total)
    except Exception:  # noqa: BLE001 - a counter that cannot be read is not a refusal
        _guard_err("pub_tool_counts")
        return None


def _pub_tool_gate(who: str):
    """None when the run may go ahead, otherwise (body, status) to answer with."""
    c = _pub_tool_counts(_PUB_TOOL_PREFIX + str(who or "anon"))
    if c is None:
        try:
            logging.getLogger("omega.tools").warning(
                "public tool counter unreadable; per-tool cap only")
        except Exception:  # noqa: BLE001
            pass
        return None
    mine, total = c
    if total >= _TOOL_DAILY_GLOBAL:
        return ({"error": _TOOL_BUSY_MSG}, 429)
    if mine >= _TOOL_DAILY_PER_CLIENT:
        return ({"error": _PUB_TOOL_LIMIT_MSG}, 429)
    return None


'''

OLD = '''    who = sub or ("ip:" + str(getattr(request.client, "host", "") or "anon"))
    cap = _tool_cap(t, plan)
    if not _tool_run_ok(tid, who, plan, cap):
        return JSONResponse({"error": "\u0648\u0635\u0644\u062a \u062d\u062f \u0627\u0644\u0623\u062f\u0627\u0629 \u0627\u0644\u0646\u0647\u0627\u0631\u062f\u0629 (%d). \u062c\u0631\u0651\u0628 \u0628\u0643\u0631\u0629\u060c \u0623\u0648 \u0627\u0639\u0645\u0644 \u062d\u0633\u0627\u0628 \u0644\u0644\u062d\u062f \u0627\u0644\u0623\u0639\u0644\u0649." % cap},
                            status_code=429)
'''
NEW = '''    who = sub or ("ip:" + str(getattr(request.client, "host", "") or "anon"))
    cap = _tool_cap(t, plan)
    _blocked = _pub_tool_gate(who)
    if _blocked is not None:
        return JSONResponse(_blocked[0], status_code=_blocked[1])
    if not _tool_run_ok(tid, who, plan, cap):
        return JSONResponse({"error": "\u0648\u0635\u0644\u062a \u062d\u062f \u0627\u0644\u0623\u062f\u0627\u0629 \u0627\u0644\u0646\u0647\u0627\u0631\u062f\u0629 (%d). \u062c\u0631\u0651\u0628 \u0628\u0643\u0631\u0629\u060c \u0623\u0648 \u0627\u0639\u0645\u0644 \u062d\u0633\u0627\u0628 \u0644\u0644\u062d\u062f \u0627\u0644\u0623\u0639\u0644\u0649." % cap},
                            status_code=429)
    # 3.5.389: the store is the counter for the aggregate ceilings, so the number survives a
    # deploy. The per-tool number above stays in memory because it is the fast path, and both
    # move together: a run that is charged a per-tool use is charged an aggregate one.
    _tool_note_call(_PUB_TOOL_PREFIX + who, tid)
'''

got = s.count(OLD)
assert got == 1, "anchor tool_run cap block: expected 1, found %d" % got
s = s.replace(OLD, NEW)
n += 1

anchor = '@app.post("/api/tools/{tid}")'
got = s.count(anchor)
assert got == 1, "anchor api/tools route: expected 1, found %d" % got
s = s.replace(anchor, HELPERS + anchor)
n += 1

io.open(P, "w", encoding="utf-8").write(s)
print("tools_cap_389: %d edits applied" % n)
