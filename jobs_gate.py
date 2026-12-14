"""3.5.363: a plain question is never refused because a jobs cap was spent.

Main (14 Dec 16:02): a fresh visitor with no cookies asked «امتى امتحان الكيمياء؟» and got
«وصلت لحد البحث والأدوات المسموح بيه النهاردة» with tool: jobs, in 24 seconds. The cap line
was standing in front of the model for a question that never involved a job.

The cause is placement, not the cap. The jobs branch of the tool dispatcher called
`_tool_gate(cid, "jobs")` at the top of the branch, before anything checked whether the
message was a jobs request at all. Every message that reached the dispatcher was therefore
judged against the jobs bucket, and a spent bucket answered every question with the cap.

This moves the gate to the three places where a jobs action really runs - cancel, list and
create - so a message that touches no job falls through to the normal answer path, and the
cap keeps its full force where a job is actually created or listed. The cap line for jobs now
names what is capped, in words a visitor understands.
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


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.363"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times" % _vn)

s = swap(
    '_TOOL_BUSY_MSG = "الخدمة مشغولة شوية دلوقتي، جرّب تاني بعد دقيقة."\n',
    '_TOOL_BUSY_MSG = "الخدمة مشغولة شوية دلوقتي، جرّب تاني بعد دقيقة."\n'
    '# 3.5.363 (Main 16:02): name what is capped, and never let a cap answer a plain question.\n'
    '_JOBS_CAP_MSG = ("وصلت لحد المهام والمراقبة المسموح بيه النهاردة. "\n'
    '                 "أي سؤال عادي أقدر أجاوبك عليه عادي، والمهام ترجع بكرة.")\n',
    "jobs-cap-msg",
)

s = swap(
    '    if "jobs" not in _TOOLS_ON:\n'
    '        return None\n'
    '    _g = _tool_gate(cid, "jobs")\n'
    '    if _g:\n'
    '        return _g\n'
    '    if jid_m := _TOOL_JOB_ID_RE.search(low):\n',
    '    if "jobs" not in _TOOLS_ON:\n'
    '        return None\n'
    '    # 3.5.363 (Main 16:02): the jobs cap used to be checked here, before anyone knew\n'
    '    # whether this message was a jobs request, so a spent jobs bucket answered a plain\n'
    '    # question with the cap line. It is asked for at the moment a jobs action runs.\n'
    '    _jg = {"done": False, "reply": None}\n'
    '\n'
    '    def _jobs_gate_once():\n'
    '        if not _jg["done"]:\n'
    '            _jg["done"] = True\n'
    '            _r = _tool_gate(cid, "jobs")\n'
    '            if _r:\n'
    '                _why = str(((_r.get("tool_result") or {}).get("blocked")) or "")\n'
    '                if _why in ("tool_daily_cap", "client_daily_cap", "global_daily_cap"):\n'
    '                    _r = dict(_r)\n'
    '                    _r["answer"] = _JOBS_CAP_MSG\n'
    '            _jg["reply"] = _r\n'
    '        return _jg["reply"]\n'
    '\n'
    '    if jid_m := _TOOL_JOB_ID_RE.search(low):\n'
    '        _g = _jobs_gate_once()\n'
    '        if _g:\n'
    '            return _g\n',
    "jobs-gate-move",
)

s = swap(
    '    if _jobs_question(msg) and any(w in low for w in _TOOL_LIST):\n'
    '        res = j.call_tool(cid, chat_id, "background_job_list", {})\n',
    '    if _jobs_question(msg) and any(w in low for w in _TOOL_LIST):\n'
    '        _g = _jobs_gate_once()\n'
    '        if _g:\n'
    '            return _g\n'
    '        res = j.call_tool(cid, chat_id, "background_job_list", {})\n',
    "jobs-gate-list",
)

s = swap(
    '    if u and any(w in low for w in _TOOL_WATCH):\n'
    '        url = u.group(0).rstrip(".,،)")\n',
    '    if u and any(w in low for w in _TOOL_WATCH):\n'
    '        _g = _jobs_gate_once()\n'
    '        if _g:\n'
    '            return _g\n'
    '        url = u.group(0).rstrip(".,،)")\n',
    "jobs-gate-create",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.363 (jobs cap asked for at the action, never before a plain question)")
