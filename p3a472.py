"""3.5.472: a per-user daily counter on the Judge0/Paiza path, owner exempt.

Main 08:42. Path B (api._run_code -> ce.judge0.com, then api.paiza.io with api_key=guest) is
session-gated but uncounted: any signed-in user can run snippets, and neither free runner publishes
a daily quota, so the ceiling is somebody else's undocumented per-IP throttle. A person asking for a
calculation will not reach 20 a day; a script in a loop reaches it in seconds.

The counter is the existing store-backed tool gate (omega_tool_usage, survives restarts, refuses
when the store cannot be read), with run_code added at 20 a day. The owner and every paid plan stay
exempt through the same code that exempts them from every other per-tool cap. Refusals are logged
with an identity class - owner, signed-in, anonymous - so the number can be judged after a week.
No approval is added: an approval on a calculation would make the gate meaningless.

Path A (the sandbox) is untouched: it is already approval-gated in tools.t_run_code.
"""
import hashlib
import os

APP = "/app" if os.path.isdir("/app/omega") else os.getcwd()
API = os.path.join(APP, "omega", "api.py")

src = open(API, encoding="utf-8").read()

old = '_TOOL_DAILY_PER_TOOL = {"jobs": 50, "agent": 10, "secret": 20, "google": 60, "browser": 20}'
new = ('_TOOL_DAILY_PER_TOOL = {"jobs": 50, "agent": 10, "secret": 20, "google": 60, "browser": 20,\n'
       '                        "run_code": 20}')
assert src.count(old) == 1, "per-tool caps anchor"
src = src.replace(old, new)

old = '_TOOL_BUSY_MSG = "الخدمة مشغولة شوية دلوقتي، جرّب تاني بعد دقيقة."'
new = ('_TOOL_BUSY_MSG = "الخدمة مشغولة شوية دلوقتي، جرّب تاني بعد دقيقة."\n'
       '# 3.5.472 (Main 08:42): running a snippet on the free runner has its own daily number, and\n'
       '# the line says which one and when it comes back. No generic error, no silent stop.\n'
       '_CODE_CAP_MSG = "وصلت لحد تشغيل الكود النهاردة (20 مرة). الحد يرجع بكرة."')
assert src.count(old) == 1, "busy message anchor"
src = src.replace(old, new)

old = '''def _run_code(code: str, lang: str) -> dict:
    """Try each free runner until one answers; Judge0 blocks datacenter IPs."""
    log = logging.getLogger("omega.code")'''
new = '''def _run_code(code: str, lang: str) -> dict:
    """Try each free runner until one answers; Judge0 blocks datacenter IPs."""
    log = logging.getLogger("omega.code")
    # 3.5.472 (Main 08:42): the free runners publish no daily quota, so we keep our own. The store
    # is the counter, the owner and paid plans are exempt through _tool_gate, and a refusal names
    # the limit in one Arabic line instead of failing quietly.
    _cid = _quota_cid()
    _gate = _tool_gate(_cid, "run_code")
    if _gate is not None:
        try:
            _cls = ("owner" if str(_cid) in _OWNER_SUBS else
                    ("anonymous" if (not _cid or str(_cid).startswith("anon")) else "signed-in"))
            log.warning("code refused: class=%s cap=%s id=%s", _cls,
                        _TOOL_DAILY_PER_TOOL.get("run_code"),
                        hashlib.sha256(str(_cid).encode()).hexdigest()[:8])
        except Exception:  # noqa: BLE001 - logging never blocks a refusal
            _cls = "unknown"
        return {"stdout": "", "stderr": "", "status": "cap", "provider": "none",
                "error": _CODE_CAP_MSG, "blocked": "run_code_daily_cap"}'''
assert src.count(old) == 1, "run_code head anchor"
src = src.replace(old, new)

old = '''    return {"stdout": d.get("stdout") or "", "stderr": d.get("stderr") or "",
            "status": d.get("status") or "", "time": d.get("time"),
            "provider": d.get("provider") or ""}'''
new = '''    if d.get("error"):
        # 3.5.472: a capped or failed run answers with its own sentence, in both fields, so no
        # client shows an empty result or a generic error instead.
        return {"stdout": "", "stderr": "", "error": d["error"], "answer": d["error"],
                "status": d.get("status") or "", "provider": d.get("provider") or ""}
    return {"stdout": d.get("stdout") or "", "stderr": d.get("stderr") or "",
            "status": d.get("status") or "", "time": d.get("time"),
            "provider": d.get("provider") or ""}'''
assert src.count(old) == 1, "api_run return anchor"
src = src.replace(old, new)

old = '''                res = _run_code(val, "python")
                out = (res.get("stdout") or "").strip() or (res.get("stderr") or "").strip()'''
new = '''                res = _run_code(val, "python")
                out = ((res.get("stdout") or "").strip() or (res.get("stderr") or "").strip()
                       or (res.get("error") or "").strip())'''
assert src.count(old) == 1, "api_task code step anchor"
src = src.replace(old, new)

assert src.count('VERSION = "3.5.471"') == 1, "version anchor"
src = src.replace('VERSION = "3.5.471"', 'VERSION = "3.5.472"')

open(API, "w", encoding="utf-8").write(src)
print("applied: run_code 20/day through the store gate, identity-class log, Arabic line, VERSION 3.5.472")
b = open(API, "rb").read()
print("api.py md5 %s bytes %d" % (hashlib.md5(b).hexdigest(), len(b)))
