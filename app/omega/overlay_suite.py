"""overlay_suite.py - the four company surfaces that were still missing.

1. Subscriptions: a paying client, what they get, and until when. A manual transfer is
   confirmed by the owner on /subs; the plan record it writes is the same one the chat
   reads, so the plan applies the moment it is saved and lapses by itself at the end date.
2. Support bot for a client's own site: a keyed embed script, an FAQ the client controls,
   a lead form, and an honest "I don't know, talk to a human" instead of an invented answer.
   No WhatsApp, no Meta verification, no model call per question.
3. SEO: robots.txt, a sitemap built from the routes that are actually public, meta and
   JSON-LD on the pages we serve, SEO on the pages we publish, and a crawler check that
   reads a page the way a search engine does.
4. Leakwatch delivery: the scan already finds keys; this mails the report to the person
   who asked for it and records that it went, so "notified" is a fact and not a claim.

Everything here takes the app's own session reader, SQL helper, escaper and mailer, so it is
the same identity, the same database and the same sender as the rest of the site. It never
imports overlay_api, so a failure in this file cannot stop the site booting.
"""
import contextvars
import heapq
import json
import logging
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

VERSION = "1.0.0"
_LOG = logging.getLogger("omega.suite")

_T = {"read_session": None, "neon_sql": None, "esc": None, "owner_ok": None,
      "send_mail": None, "tiers": (), "tier_row": None, "kv_get": None, "kv_set": None,
      "base_url": None, "web_ip": None}
_SCHEMA = {"ready": False}
_SCHEMA_LOCK = threading.Lock()


def _e(t) -> str:
    fn = _T.get("esc")
    if fn:
        try:
            return fn(t)
        except Exception:  # noqa: BLE001
            pass
    s = str(t if t is not None else "")
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&#39;"))


def _sql(query, params=None):
    fn = _T.get("neon_sql")
    if not fn:
        return None
    try:
        return fn(query, params or [])
    except Exception as exc:  # noqa: BLE001 - a store that is down is reported, never raised
        _LOG.warning("sql failed: %r", exc)
        return None


def _rows(reply):
    if not reply:
        return []
    try:
        return reply.get("rows") or []
    except Exception:  # noqa: BLE001
        return []


def _one(reply):
    r = _rows(reply)
    return r[0] if r else {}


_SCHEMA_SQL = (
    """CREATE TABLE IF NOT EXISTS sub_client(
         id text PRIMARY KEY, cid text, email text, name text, plan text, price_egp bigint,
         months int, started_on text, ends_on text, status text, ref text, note text,
         created_at text)""",
    """CREATE TABLE IF NOT EXISTS sub_event(
         id text PRIMARY KEY, sub_id text, kind text, amount_egp bigint, at text, note text)""",
    """CREATE TABLE IF NOT EXISTS bot_site(
         key text PRIMARY KEY, owner_sub text, name text, lang text, greeting text,
         hours text, handoff text, faq_json text, created_at text, active int,
         items_json text, updated_at text)""",
    """CREATE TABLE IF NOT EXISTS bot_lead(
         id text PRIMARY KEY, key text, name text, phone text, question text, answer text,
         at text, ip text)""",
    """CREATE INDEX IF NOT EXISTS sub_client_email_idx ON sub_client(email)""",
    """CREATE INDEX IF NOT EXISTS bot_lead_key_idx ON bot_lead(key)""",
)


def _ensure_schema() -> bool:
    if _SCHEMA["ready"]:
        return True
    with _SCHEMA_LOCK:
        if _SCHEMA["ready"]:
            return True
        ok = True
        for q in _SCHEMA_SQL:
            if _sql(q) is None:
                ok = False
        # 3.5.203: the catalog (items with prices) and the edit time are new columns on a table
        # that already exists in production, so they are added in place. A column that is
        # already there makes the ALTER fail, which is the normal case after the first boot.
        for col in ("items_json", "updated_at"):
            if _sql("SELECT %s FROM bot_site LIMIT 1" % col) is None:
                _sql("ALTER TABLE bot_site ADD COLUMN %s text" % col)
        _SCHEMA["ready"] = ok
        if not ok:
            _LOG.warning("suite schema not ready: no database answer")
        return ok


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(8)


def _days_left(ends_on: str) -> int:
    try:
        y, m, d = [int(x) for x in str(ends_on or "").split("-")[:3]]
        end = time.mktime((y, m, d, 23, 59, 59, 0, 0, 0))
        return max(0, int(round((end - time.time()) / 86400.0)))
    except Exception:  # noqa: BLE001
        return 0


def _add_months(iso: str, months: int) -> str:
    """Calendar months, not 30-day blocks: a client who pays on the 10th ends on the 10th."""
    try:
        y, m, d = [int(x) for x in str(iso or "").split("-")[:3]]
    except Exception:  # noqa: BLE001
        y, m, d = [int(x) for x in _today().split("-")]
    m += max(1, int(months))
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    dim = (31, 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28, 31, 30, 31, 30,
           31, 31, 30, 31, 30, 31)[m - 1]
    return "%04d-%02d-%02d" % (y, m, min(d, dim))


def _session(request) -> dict:
    fn = _T.get("read_session")
    if not fn:
        return {}
    try:
        return fn(request) or {}
    except Exception:  # noqa: BLE001
        return {}


def _is_owner(request) -> bool:
    fn = _T.get("owner_ok")
    if not fn:
        return False
    try:
        return bool(fn(request))
    except Exception:  # noqa: BLE001
        return False


def _base(request) -> str:
    fn = _T.get("base_url")
    if fn:
        try:
            return str(fn(request)).rstrip("/")
        except Exception:  # noqa: BLE001
            pass
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host")
            or "omega-ai-z5fx.onrender.com")
    return "https://" + host


_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0a0d14;color:#eef1f7;
 font:16px/1.7 "Cairo",system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:#b79bff}
.wrap{max-width:920px;margin:0 auto;padding:18px 16px 64px}
.top{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px}
.top h1{font-size:1.35rem;margin:0}
.top .sp{margin-inline-start:auto}
.btn{display:inline-block;padding:9px 15px;border:0;border-radius:11px;background:#6d4bff;
 color:#fff;font:inherit;font-weight:700;text-decoration:none;cursor:pointer}
.btn.ghost{background:transparent;border:1px solid #3a3f52;color:#cfd4e3}
.btn.sm{padding:6px 11px;font-size:.9rem}
.card{background:#121724;border:1px solid #232a3c;border-radius:16px;padding:16px;margin:12px 0}
.card h2{font-size:1.05rem;margin:0 0 10px}
.mut{color:#98a0b6}
.grid{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.kpi{background:#0f1420;border:1px solid #202839;border-radius:13px;padding:12px}
.kpi b{display:block;font-size:1.5rem}
table{width:100%;border-collapse:collapse;font-size:.94rem}
th,td{padding:8px 6px;text-align:start;border-bottom:1px solid #1e2536;vertical-align:top}
th{color:#98a0b6;font-weight:600;font-size:.85rem}
input,select,textarea{width:100%;padding:9px 11px;border-radius:10px;border:1px solid #2b3348;
 background:#0e1320;color:#eef1f7;font:inherit}
label{display:block;margin:8px 0 4px;font-size:.9rem;color:#b9c0d2}
.row{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(160px,1fr))}
.ok{color:#5fe0a6}.bad{color:#ff8a8a}.pill{display:inline-block;padding:2px 9px;border-radius:999px;
 background:#1d2540;font-size:.8rem}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.86rem}
pre{background:#0b0f19;border:1px solid #202839;border-radius:12px;padding:11px;overflow:auto}
"""


def _page(title: str, body: str, sub: str = "") -> str:
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"robots\" content=\"noindex\">"
            "<title>" + _e(title) + " | OMEGA AI</title>"
            "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>"
            "<link href=\"https://fonts.googleapis.com/css2?family=Cairo:wght@400;700&display=swap\" rel=\"stylesheet\">"
            "<style>" + _CSS + "</style></head><body><div class=\"wrap\">"
            "<div class=\"top\"><h1>" + _e(title) + "</h1>"
            "<span class=\"sp\"></span><a class=\"btn ghost sm\" href=\"/\">المحادثة</a>"
            "<a class=\"btn ghost sm\" href=\"/plans\">الخطط</a></div>"
            + (("<p class=\"mut\">" + sub + "</p>") if sub else "") + body +
            "</div></body></html>")


def _login_redirect(next_url=""):
    """Sign-in redirect that remembers where the visitor was going.

    3.5.197 (Main 18:23): /bot and /subs sent a signed-in visitor to /login with no message and
    no way back, so the page looked broken. The bounce now carries ?next=, and a visitor who is
    already signed in is told what the page needs instead of being bounced at all.
    """
    loc = "/login"
    try:
        nxt = str(next_url or "").strip()
        if nxt.startswith("/") and not nxt.startswith("//"):
            loc += "?next=" + urllib.parse.quote(nxt[:200])
    except Exception:  # noqa: BLE001 - a plain /login is still a sign-in page
        loc = "/login"
    return Response(status_code=302, headers={"location": loc, "cache-control": "no-store"})


def _owner_gate(request):
    """None when the page may render, else the response the visitor should see.

    3.5.197: a signed-in account that is not the owner gets a page that says so - never a
    silent 302 to a login screen it is already past.
    """
    try:
        if _is_owner(request):
            return None
    except Exception:  # noqa: BLE001
        pass
    sess = {}
    try:
        sess = _session(request) or {}
    except Exception:  # noqa: BLE001
        sess = {}
    if sess:
        who = str(sess.get("email") or sess.get("name") or "").strip()
        try:
            body = ("<div class=\"card\"><h2>الصفحة دي على حساب صاحب الشغل</h2>"
                    "<p class=\"mut\">انت داخل%s، والحساب ده مفيهوش الصلاحية دي. "
                    "الصفحة مش عطلانة ولا محتاجة تسجيل دخول تاني.</p>"
                    "<p><a class=\"btn\" href=\"/\">ارجع للرئيسية</a> "
                    "<a class=\"btn ghost\" href=\"/plans\">شوف الخطط</a></p></div>"
                    % ((" بحساب " + _e(who)) if who else " بالفعل"))
            return HTMLResponse(_page("الصلاحية مش على حسابك", body), status_code=403,
                                headers={"cache-control": "no-store"})
        except Exception:  # noqa: BLE001
            return PlainTextResponse("الصفحة دي على حساب صاحب الشغل، وحسابك مفيهوش الصلاحية دي.",
                                     status_code=403, headers={"cache-control": "no-store"})
    try:
        path = str(request.url.path or "/")
    except Exception:  # noqa: BLE001
        path = "/"
    return _login_redirect(path)


# =====================================================================================
# 1. subscriptions
# =====================================================================================
_TOOL_AR = {
    "search": "بحث في الويب بمصادر", "currency": "تحويل عملات", "hijri": "تاريخ هجري",
    "near_me": "أقرب حاجة ليك", "files_pdf": "قراءة ملفات و PDF و صور",
    "word_excel_export": "تصدير Word و Excel", "secret_link": "لينك سري لملف",
    "memory": "ذاكرة بتفضل معاك", "voice_in_out": "كلام صوتي داخل وخارج",
    "priority": "أولوية في الطابور", "build": "بناء صفحات وتطبيقات",
    "leakwatch": "فحص الثغرات", "direct_support": "دعم مباشر", "codeaudit": "مراجعة كود",
    "monitor": "مراقبة الصفحات",
    # 3.5.205 (Main 19:00): the bot is part of the plan; the counts are the ones _BOT_LIMITS
    # enforces, so the card cannot print a number the server does not apply.
    "bot1": "بوت خدمة عملاء لموقعك: بوت واحد و٢٠ منتج في الكتالوج",
    "bot3": "بوت خدمة عملاء لموقعك: ٣ بوتات و١٠٠ منتج في الكتالوج",
    "bot10": "بوت خدمة عملاء لموقعك: ١٠ بوتات و٥٠٠ منتج في الكتالوج",
    "build_preview": "بناء صفحتك ومعاينتها مجانًا، والنشر من برو",
    "publish_site": "نشر صفحتك على لينك مباشر، مضمون في الخطة",
}
_PLAN_AR = {"pro": "برو", "business": "أعمال", "free": "مجاني", "owner": "المالك"}


def _plan_row(plan: str) -> dict:
    fn = _T.get("tier_row")
    if fn:
        try:
            return fn(plan) or {}
        except Exception:  # noqa: BLE001
            pass
    return {"id": plan, "name": _PLAN_AR.get(plan, plan), "price_egp": 0, "tools": ()}


def _entitlements(plan: str) -> list:
    row = _plan_row(plan)
    out = []
    for t in (row.get("tools") or ()):
        out.append(_TOOL_AR.get(str(t), str(t)))
    dm = row.get("daily_messages")
    if dm:
        out.append("%s رسالة في اليوم" % format(int(dm), ","))
    else:
        out.append("من غير سقف رسائل")
    return out


def _write_tier(cid: str, plan: str, start: float, end: float, email: str = "") -> bool:
    """The one record the chat reads. Written here and nowhere else in this module, and only
    for a client the owner has confirmed, so no screen can hand out a plan."""
    fn = _T.get("kv_set")
    if not fn or not cid:
        return False
    rec = {"tier": plan, "start": int(start), "end": int(end), "set_by": "subs",
           "set_at": int(time.time()), "email": str(email or "")[:120]}
    try:
        return bool(fn("tier:" + str(cid)[:120], json.dumps(rec, ensure_ascii=False)))
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("tier write failed: %r", exc)
        return False


def _clear_tier(cid: str) -> bool:
    fn = _T.get("kv_set")
    if not fn or not cid:
        return False
    rec = {"tier": "free", "start": 0, "end": 0, "set_by": "subs",
           "set_at": int(time.time()), "email": ""}
    try:
        return bool(fn("tier:" + str(cid)[:120], json.dumps(rec, ensure_ascii=False)))
    except Exception:  # noqa: BLE001
        return False


def _resolve_cid(email: str) -> str:
    """Who this client is in the session namespace. The account store is the authority; the
    plan requests are the fallback, because a client who asked for a plan left a cid there."""
    email = str(email or "").strip().lower()
    if not email:
        return ""
    r = _one(_sql("SELECT * FROM omega_auth_users WHERE lower(email) = $1 LIMIT 1", [email]))
    for k in ("sub", "user_id", "id", "uid"):
        v = str(r.get(k) or "").strip()
        if v:
            return v[:120]
    for row in (_plan_reqs(200) if callable(_T.get("plan_reqs")) else []):
        if str(row.get("email") or "").strip().lower() == email and row.get("cid"):
            return str(row.get("cid"))[:120]
    return ""


def _sub_by_id(sid: str) -> dict:
    return _one(_sql("SELECT * FROM sub_client WHERE id = $1 LIMIT 1", [str(sid or "")]))


def _sub_for_cid(cid: str) -> dict:
    return _one(_sql("SELECT * FROM sub_client WHERE cid = $1 AND status = 'active' "
                     "ORDER BY ends_on DESC LIMIT 1", [str(cid or "")]))


def _subs_all(limit: int = 300) -> list:
    return _rows(_sql("SELECT * FROM sub_client ORDER BY created_at DESC LIMIT $1", [int(limit)]))


def _log_event(sid: str, kind: str, amount: int = 0, note: str = "") -> None:
    _sql("INSERT INTO sub_event(id, sub_id, kind, amount_egp, at, note) VALUES ($1,$2,$3,$4,$5,$6)",
         [_new_id("se_"), str(sid), str(kind), int(amount), _now(), str(note or "")[:400]])


def _sub_add(email: str, name: str, plan: str, months: int, price: int, ref: str, note: str) -> dict:
    """Owner-confirmed activation. It writes the subscription row and the plan record together:
    a row with no plan record would be a client who paid and got nothing."""
    email = str(email or "").strip().lower()[:160]
    plan = str(plan or "").strip().lower()
    if plan not in ("pro", "business"):
        return {"ok": False, "error": "plan must be pro or business"}
    if "@" not in email:
        return {"ok": False, "error": "need the client's email"}
    months = max(1, min(24, int(months or 1)))
    cid = _resolve_cid(email)
    if not cid:
        return {"ok": False, "error": "no account for %s yet: the client has to sign in once, "
                                      "then this works" % email}
    row = _sub_for_cid(cid)
    today = _today()
    if row and str(row.get("ends_on") or "") >= today:
        # a renewal of a live plan extends from its own end, never from today
        start = str(row.get("started_on") or today)
        ends = _add_months(str(row.get("ends_on") or today), months)
        sid = str(row.get("id"))
        _sql("UPDATE sub_client SET plan=$1, price_egp=$2, months=$3, ends_on=$4, status='active',"
             " ref=$5, note=$6 WHERE id=$7",
             [plan, int(price), int(months), ends, str(ref or "")[:80], str(note or "")[:400], sid])
        _log_event(sid, "renew", int(price), "extended %d month(s) to %s" % (months, ends))
    else:
        sid = _new_id("sub_")
        start, ends = today, _add_months(today, months)
        _sql("INSERT INTO sub_client(id,cid,email,name,plan,price_egp,months,started_on,ends_on,"
             "status,ref,note,created_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,'active',$10,$11,$12)",
             [sid, cid, email, str(name or "")[:120], plan, int(price), int(months), start, ends,
              str(ref or "")[:80], str(note or "")[:400], _now()])
        _log_event(sid, "start", int(price), "first %d month(s)" % months)
    wrote = _write_tier(cid, plan, time.mktime(time.strptime(start, "%Y-%m-%d")),
                        time.mktime(time.strptime(ends, "%Y-%m-%d")) + 86399, email)
    return {"ok": True, "id": sid, "cid": cid, "plan": plan, "started_on": start,
            "ends_on": ends, "plan_record_written": bool(wrote)}


def _own_subs(cid: str, email: str = "") -> list:
    """The rows that belong to this account and no other: by cid, and by the address the row
    was written with when the cid was not known yet."""
    out, seen = [], set()
    for row in _rows(_sql("SELECT * FROM sub_client WHERE cid=$1 ORDER BY created_at DESC LIMIT 20",
                          [str(cid or "")])):
        seen.add(str(row.get("id")))
        out.append(row)
    email = str(email or "").strip().lower()
    if email:
        for row in _rows(_sql("SELECT * FROM sub_client WHERE lower(email)=$1 ORDER BY created_at "
                              "DESC LIMIT 20", [email])):
            if str(row.get("id")) not in seen:
                seen.add(str(row.get("id")))
                out.append(row)
    return out


def _my_subs_page(request) -> Response:
    """A client's own subscription: its dates, its status, and nothing about anyone else."""
    acct = _account(request)
    if not acct:
        return _login_redirect("/subs")
    cid, email = acct["cid"], acct.get("email") or ""
    rows = _own_subs(cid, email)
    # the live subscription row is the truth on this page, so the header never says «مجاني»
    # over a card that says «برو»
    plan = _plan_for_account(cid, email)
    saved = str(request.query_params.get("saved") or "")
    err = str(request.query_params.get("err") or "")
    body = []
    if saved:
        body.append("<div class=\"card ok\"><b>تم.</b> %s</div>" % _e(saved))
    if err:
        body.append("<div class=\"card bad\"><b>مش اتعمل:</b> %s</div>" % _e(err))
    body.append("<div class=\"card\"><h2>خطتك دلوقتي: %s</h2><p class=\"mut\">%s</p></div>"
                % (_e(_PLAN_LABEL.get(plan, plan)),
                   "الاشتراك بيتمدد من تاريخ النهاية، وبيتنتهي لوحده في آخره."))
    if rows:
        for r in rows:
            left = _days_left(r.get("ends_on"))
            st = str(r.get("status") or "")
            if st == "active" and left <= 0:
                st = "منتهي"
            pill = ("<span class=\"pill ok\">%s</span>" % _e(st) if st == "active"
                    else "<span class=\"pill\">%s</span>" % _e(st))
            cancel = ""
            if st == "active":
                cancel = ("<form method=\"post\" action=\"/subs/%s/cancel\" style=\"display:inline\">"
                          "<button class=\"btn ghost sm\" type=\"submit\">إلغاء الاشتراك</button>"
                          "</form>" % _e(r.get("id")))
            body.append("<div class=\"card\"><h2>%s %s</h2><div class=\"grid\">"
                        "<div class=\"kpi\"><span class=\"mut\">بدأ</span><b style=\"font-size:1.1rem\">%s</b></div>"
                        "<div class=\"kpi\"><span class=\"mut\">بينتهي</span><b style=\"font-size:1.1rem\">%s</b></div>"
                        "<div class=\"kpi\"><span class=\"mut\">باقي</span><b>%d</b><span class=\"mut\">يوم</span></div>"
                        "<div class=\"kpi\"><span class=\"mut\">السعر</span><b>%s</b><span class=\"mut\">جنيه</span></div>"
                        "</div><p class=\"mut\">%s</p><p>%s</p></div>"
                        % (_e(_PLAN_AR.get(str(r.get("plan")), r.get("plan"))), pill,
                           _e(r.get("started_on")), _e(r.get("ends_on")), left,
                           format(int(r.get("price_egp") or 0), ","),
                           _e("الحالة: " + st), cancel))
    else:
        body.append("<div class=\"card\"><h2>مفيش اشتراك على الحساب ده</h2>"
                    "<p class=\"mut\">انت على الخطة المجانية. لو عايز تفتح أكتر، شوف الخطط.</p>"
                    "<p><a class=\"btn\" href=\"/plans\">شوف الخطط</a></p></div>")
    return HTMLResponse(_page("اشتراكي", "".join(body)), headers={"cache-control": "no-store"})


def _admin_page(request) -> Response:
    """The owner's view of every account: their bots and their subscriptions, separate from
    his own. The forms that activate or extend a plan live here and nowhere else."""
    saved = str(request.query_params.get("saved") or "")
    err = str(request.query_params.get("err") or "")
    bots = _rows(_sql("SELECT key,owner_sub,name,active,created_at FROM bot_site ORDER BY "
                      "created_at DESC LIMIT 200", []))
    rows = []
    for r in bots:
        n_items = len(_bot_items(_bot_get(str(r.get("key")))))
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td></tr>"
                    % (_e(r.get("name") or "-"), _e(r.get("owner_sub") or "-"),
                       _e("شغال" if int(r.get("active") or 0) else "موقوف"), n_items,
                       _e(r.get("created_at"))))
    bots_html = ("<div class=\"card\"><h2>بوتات كل الحسابات (%d)</h2>" % len(bots)
                 + ("<table><tr><th>البوت</th><th>الحساب</th><th>الحالة</th><th>منتجات</th>"
                    "<th>اتعمل</th></tr>" + "".join(rows) + "</table>"
                    if bots else "<p class=\"mut\">مفيش بوتات لسه.</p>") + "</div>")
    return HTMLResponse(_page("لوحة صاحب الشغل",
                              _subs_body(saved, err) + bots_html),
                        headers={"cache-control": "no-store"})


def _subs_body(saved: str = "", err: str = "") -> str:
    rows = _subs_all()
    active = [r for r in rows if str(r.get("status")) == "active" and _days_left(r.get("ends_on")) > 0]
    mrr = 0
    for r in active:
        try:
            mrr += int(r.get("price_egp") or 0) / max(1, int(r.get("months") or 1))
        except Exception:  # noqa: BLE001
            pass
    kpi = ("<div class=\"grid\">"
           "<div class=\"kpi\"><span class=\"mut\">مشتركين شغالين</span><b>%d</b></div>"
           "<div class=\"kpi\"><span class=\"mut\">إيراد شهري</span><b>%s</b><span class=\"mut\">جنيه</span></div>"
           "<div class=\"kpi\"><span class=\"mut\">كل السجلات</span><b>%d</b></div></div>"
           % (len(active), format(int(round(mrr)), ","), len(rows)))
    body = ["<div class=\"card\"><h2>تفعيل اشتراك بعد تحويل اتأكد</h2>"
            "<p class=\"mut\">الخطة بتشتغل في المحادثة فورًا بعد الحفظ، وبتنتهي لوحدها في تاريخ النهاية.</p>"
            "<form method=\"post\" action=\"/subs/add\">"
            "<div class=\"row\"><div><label>إيميل العميل</label>"
            "<input name=\"email\" type=\"email\" required placeholder=\"client@mail.com\"></div>"
            "<div><label>الاسم</label><input name=\"name\" placeholder=\"اسم العميل\"></div></div>"
            "<div class=\"row\"><div><label>الخطة</label><select name=\"plan\">"
            "<option value=\"pro\">برو - 299</option><option value=\"business\">أعمال - 999</option>"
            "</select></div><div><label>عدد الشهور</label><input name=\"months\" type=\"number\" "
            "value=\"1\" min=\"1\" max=\"24\"></div>"
            "<div><label>المبلغ المحوّل (جنيه)</label><input name=\"price\" type=\"number\" "
            "value=\"299\" min=\"0\"></div>"
            "<div><label>مرجع التحويل</label><input name=\"ref\" placeholder=\"آخر ٤ أرقام أو رقم العملية\"></div></div>"
            "<label>ملاحظة</label><input name=\"note\" placeholder=\"اتفاق خاص، خصم، أي حاجة\">"
            "<p><button class=\"btn\" type=\"submit\">فعّل الاشتراك</button></p></form></div>"]
    if saved:
        body.insert(0, "<div class=\"card ok\"><b>تم.</b> الاشتراك متسجل والخطة شغالة: %s</div>" % _e(saved))
    if err:
        body.insert(0, "<div class=\"card bad\"><b>مش اتعمل:</b> %s</div>" % _e(err))
    body.append(kpi)
    if rows:
        tr = []
        for r in rows:
            left = _days_left(r.get("ends_on"))
            st = str(r.get("status") or "")
            if st == "active" and left <= 0:
                st = "منتهي"
            pill = ("<span class=\"pill ok\">%s</span>" % _e(st) if st == "active"
                    else "<span class=\"pill\">%s</span>" % _e(st))
            tr.append("<tr><td>%s<br><span class=\"mut\">%s</span></td><td>%s</td><td>%s</td>"
                      "<td>%s</td><td>%s<br><span class=\"mut\">%s يوم</span></td><td>%s</td>"
                      "<td><form method=\"post\" action=\"/subs/%s/extend\" style=\"display:inline\">"
                      "<input type=\"hidden\" name=\"months\" value=\"1\">"
                      "<button class=\"btn ghost sm\" type=\"submit\">+شهر</button></form> "
                      "<form method=\"post\" action=\"/subs/%s/cancel\" style=\"display:inline\">"
                      "<button class=\"btn ghost sm\" type=\"submit\">إلغاء</button></form></td></tr>"
                      % (_e(r.get("email")), _e(r.get("name") or ""), _e(_PLAN_AR.get(str(r.get("plan")),
                         r.get("plan"))), _e(r.get("started_on")), _e(r.get("ends_on")),
                         format(int(r.get("price_egp") or 0), ","), left, pill,
                         _e(r.get("id")), _e(r.get("id"))))
        body.append("<div class=\"card\"><h2>الاشتراكات</h2><table><tr><th>العميل</th><th>الخطة</th>"
                    "<th>بدأ</th><th>ينتهي</th><th>المبلغ</th><th>الحالة</th><th></th></tr>"
                    + "".join(tr) + "</table></div>")
    else:
        body.append("<div class=\"card mut\">مفيش اشتراكات لسه. أول تحويل تأكده يظهر هنا.</div>")
    body.append("<p class=\"mut\">الخطة اللي بتتفعّل هنا هي نفسها اللي المحادثة بتقراها، "
                "والسعر والمدة من السجل.</p>")
    return "".join(body)


def _my_plan_page(request) -> Response:
    sess = _session(request)
    if not sess:
        return _login_redirect()
    cid = str(sess.get("sub") or sess.get("email") or "")[:120]
    email = str(sess.get("email") or "").strip().lower()
    row = _sub_for_cid(cid)
    if not row and email:
        row = _one(_sql("SELECT * FROM sub_client WHERE email = $1 AND status = 'active' "
                        "ORDER BY ends_on DESC LIMIT 1", [email]))
        if row and not row.get("cid"):
            _sql("UPDATE sub_client SET cid = $1 WHERE id = $2", [cid, str(row.get("id"))])
    if not row:
        body = ("<div class=\"card\"><h2>مفيش اشتراك شغال على الحساب ده</h2>"
                "<p class=\"mut\">الخطط المتاحة دلوقتي:</p><table>"
                "<tr><th>الخطة</th><th>السعر</th><th>بتاخد إيه</th></tr>"
                "<tr><td>مجاني</td><td>0</td><td>%s</td></tr>"
                "<tr><td>برو</td><td>299 شهريًا</td><td>%s</td></tr>"
                "<tr><td>أعمال</td><td>999 شهريًا</td><td>%s</td></tr></table>"
                "<p><a class=\"btn\" href=\"/plans\">اختار خطة</a></p></div>"
                % (_e("، ".join(_entitlements("free"))), _e("، ".join(_entitlements("pro"))),
                   _e("، ".join(_entitlements("business")))))
        return HTMLResponse(_page("اشتراكي", body), headers={"cache-control": "no-store"})
    left = _days_left(row.get("ends_on"))
    plan = str(row.get("plan") or "")
    ent = "".join("<li>%s</li>" % _e(x) for x in _entitlements(plan))
    body = ("<div class=\"card\"><h2>%s</h2>"
            "<div class=\"grid\">"
            "<div class=\"kpi\"><span class=\"mut\">الخطة</span><b>%s</b></div>"
            "<div class=\"kpi\"><span class=\"mut\">باقي</span><b>%d</b><span class=\"mut\">يوم</span></div>"
            "<div class=\"kpi\"><span class=\"mut\">بتنتهي</span><b style=\"font-size:1.1rem\">%s</b></div>"
            "<div class=\"kpi\"><span class=\"mut\">السعر</span><b>%s</b><span class=\"mut\">جنيه</span></div>"
            "</div><h2 style=\"margin-top:16px\">بتاخد إيه في الخطة دي</h2><ul>%s</ul>"
            "<p class=\"mut\">التجديد تحويل يدوي. حوّل %s جنيه وابعتلنا صورة التحويل، والاشتراك "
            "بيتمدد من تاريخ النهاية الحالي.</p></div>"
            % (_e(str(sess.get("name") or sess.get("email") or "")), _e(_PLAN_AR.get(plan, plan)),
               left, _e(row.get("ends_on")), format(int(row.get("price_egp") or 0), ","), ent,
               format(int(row.get("price_egp") or 0), ",")))
    return HTMLResponse(_page("اشتراكي", body), headers={"cache-control": "no-store"})


# =====================================================================================
# 2. support bot for a client's own site
# =====================================================================================
_AR_DIAC = dict.fromkeys([0x064B, 0x064C, 0x064D, 0x064E, 0x064F, 0x0650, 0x0651, 0x0652,
                          0x0670, 0x0640, 0x200c, 0x200d, 0x200e, 0x200f])
_AR_MAP = {0x0623: 0x0627, 0x0625: 0x0627, 0x0622: 0x0627, 0x0649: 0x064A, 0x0629: 0x0647}
_STOP = set("من في على عن الى إلى مع هل هو هي ان أن او أو ثم كل بعد قبل يا لو مش ما لا ازاي إزاي".split())


def _norm_ar(s) -> str:
    t = str(s or "").translate(_AR_DIAC).translate(_AR_MAP).lower()
    t = re.sub(r"[\u060c\u061b\u061f\u066a\u066b\u066c\u066d\u06d4\u00ab\u00bb]", " ", t)
    t = re.sub(r"[^\w\u0600-\u06ff\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_PREFIX = ("وال", "بال", "كال", "فال", "لل", "ال")
_SUFFIX = ("ات", "ين", "ون", "ها", "هم", "كم", "نا", "ه", "ي")


def _stem(w: str) -> str:
    """A light Arabic stem: the article, the conjunction and the common endings carry no
    meaning for matching, and without this «التوصيل» never meets «توصيل»."""
    for p in _PREFIX:
        if len(w) - len(p) >= 3 and w.startswith(p):
            w = w[len(p):]
            break
    for suf in _SUFFIX:
        if len(w) - len(suf) >= 3 and w.endswith(suf):
            w = w[:-len(suf)]
            break
    return w


def _tokens(s) -> list:
    return [_stem(w) for w in _norm_ar(s).split() if w and w not in _STOP and len(w) > 1]


def parse_faq(text: str) -> list:
    """Question then answer, one pair per blank-line block. The first line is the question and
    everything under it is the answer, which is how a shop owner actually writes a FAQ."""
    out = []
    for block in re.split(r"\n\s*\n", str(text or "").replace("\r", "")):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue
        q = re.sub(r"^(س|سؤال|q|Q)\s*[:.\-]\s*", "", lines[0]).strip()
        a = " ".join(re.sub(r"^(ج|جواب|a|A)\s*[:.\-]\s*", "", l).strip() for l in lines[1:])
        if q and a:
            out.append({"q": q[:200], "a": a[:900]})
    return out[:80]


def match_faq(faq: list, question: str) -> dict:
    """The best FAQ pair for a question, or none. Deterministic and free: no model call, so a
    client's site can take questions all day without spending the model pool."""
    qt = _tokens(question)
    if not qt or not faq:
        return {}
    nq = _norm_ar(question)
    # 3.5.202 (Main 19:00): one shared word is not a match. «عندكم فرع في اسكندرية؟» was answered
    # with the delivery price because both questions carry «عندكم», so a bot invented an answer
    # to a question nobody wrote. A longer question now needs two shared words, or the written
    # question appearing inside it.
    _qlen = len(set(qt))
    _need = 2 if _qlen >= 3 else 1
    best, best_score = {}, 0.0
    for item in faq:
        fq = _tokens(item.get("q") or "")
        if not fq:
            continue
        inter = len(set(qt) & set(fq))
        if not inter:
            continue
        _inside = bool(_norm_ar(item.get("q"))) and _norm_ar(item.get("q")) in nq
        if inter < _need and not _inside:
            continue
        score = inter / float(len(set(fq))) * 0.6 + inter / float(len(set(qt))) * 0.4
        if _inside:
            score = max(score, 0.95)
        if score > best_score:
            best, best_score = item, score
    if best_score < 0.34:
        return {}
    return {"answer": best["a"], "matched": best["q"], "score": round(best_score, 3)}


_BOT_RL = {"hour": "", "by": {}}


def _bot_allow(key: str, ip: str) -> bool:
    try:
        hour = time.strftime("%Y-%m-%dT%H", time.gmtime())
        if _BOT_RL.get("hour") != hour:
            _BOT_RL["hour"] = hour
            _BOT_RL["by"] = {}
        by = _BOT_RL["by"]
        k1 = "k:" + key
        k2 = "ip:" + (ip or "?")
        if int(by.get(k1, 0)) >= 400 or int(by.get(k2, 0)) >= 60:
            return False
        by[k1] = int(by.get(k1, 0)) + 1
        by[k2] = int(by.get(k2, 0)) + 1
        if len(by) > 5000:
            _BOT_RL["by"] = {}
        return True
    except Exception:  # noqa: BLE001 - a counter that errors refuses, never opens
        return False


def _bot_get(key: str) -> dict:
    row = _one(_sql("SELECT * FROM bot_site WHERE key = $1 LIMIT 1", [str(key or "")]))
    if not row:
        return {}
    try:
        row["faq"] = json.loads(row.get("faq_json") or "[]")
    except Exception:  # noqa: BLE001
        row["faq"] = []
    return row


# --- who owns what: the account boundary on both screens -------------------------------
# 3.5.203 (Main 18:42): every shop owner runs their own bot from their own account, so the
# screens are keyed on the session's cid and nothing on them is shared.
_BOT_LIMITS = {"free": (1, 20), "pro": (3, 100), "business": (10, 500), "owner": (50, 500)}
_PLAN_LABEL = {"free": "المجاني", "pro": "برو", "business": "أعمال", "owner": "المالك"}


def _account(request) -> dict:
    """The signed-in account, or {} - the one identity both screens are keyed on."""
    sess = _session(request) or {}
    if not sess:
        return {}
    cid = str(sess.get("sub") or sess.get("email") or "").strip()[:120]
    if not cid:
        return {}
    return {"cid": cid, "email": str(sess.get("email") or "").strip().lower()[:160]}


def _account_plan(cid: str) -> str:
    fn = _T.get("tier_of")
    if not fn or not cid:
        return "free"
    try:
        plan = str((fn(cid) or {}).get("id") or "free")
    except Exception:  # noqa: BLE001 - no answer means the free plan, never a wider one
        return "free"
    return plan if plan in _BOT_LIMITS else "free"


def _plan_for_account(cid: str, email: str = "") -> str:
    """The plan this account is on: a live subscription row wins, the tier record is the
    fallback. Both are written only by the owner, so neither can hand out a plan."""
    for r in _own_subs(cid, email):
        if str(r.get("status")) == "active" and _days_left(r.get("ends_on")) > 0:
            p = str(r.get("plan") or "")
            if p in _BOT_LIMITS:
                return p
    return _account_plan(cid)


def _bot_limits(cid: str, email: str = ""):
    return _BOT_LIMITS.get(_plan_for_account(cid, email), _BOT_LIMITS["free"])


def _my_bots(cid: str, limit: int = 50) -> list:
    return _rows(_sql("SELECT * FROM bot_site WHERE owner_sub=$1 ORDER BY created_at DESC "
                      "LIMIT $2", [str(cid or ""), int(limit)]))


def _bot_owned(key: str, cid: str) -> dict:
    """The row only when this account owns it. Anyone else gets {} - never a 403 that confirms
    the key exists."""
    row = _bot_get(key)
    if not row or str(row.get("owner_sub") or "") != str(cid or ""):
        return {}
    return row


def _bot_items(row: dict) -> list:
    try:
        got = json.loads(row.get("items_json") or "[]")
        return got if isinstance(got, list) else []
    except Exception:  # noqa: BLE001
        return []


def parse_items(text: str) -> list:
    """One item a line: the name, then a price. «قهوة - 45» or «قهوة 45» or «قهوة: 45»."""
    out = []
    for line in str(text or "").replace("\r", "").split("\n"):
        s = line.strip().lstrip("-•*").strip()
        if not s:
            continue
        name, price = s, ""
        for sep in ("\t", " - ", "–", "-", ":", "="):
            if sep in s:
                name, price = s.split(sep, 1)
                break
        else:
            parts = s.split()
            if len(parts) > 1 and re.search(r"\d", parts[-1]):
                name, price = " ".join(parts[:-1]), parts[-1]
        name, price = name.strip(), price.strip()[:20]
        if not name:
            continue
        out.append({"n": name[:60], "p": price})
    return out[:500]


def match_item(items: list, question: str) -> dict:
    """A price straight from the owner's catalog: every word of the item name has to be in the
    question, so «القهوة بكام؟» meets «قهوة» and «عندكم فرع؟» meets nothing."""
    qt = set(_tokens(question))
    if not qt or not items:
        return {}
    best, best_n = {}, 0
    for it in items:
        nt = set(_tokens(it.get("n") or ""))
        if not nt or not nt <= qt:
            continue
        if len(nt) > best_n:
            best, best_n = it, len(nt)
    if not best:
        return {}
    price = str(best.get("p") or "").strip()
    if not price:
        return {"answer": "%s موجود عندنا." % best.get("n"), "matched": best.get("n")}
    return {"answer": "%s بـ %s جنيه." % (best.get("n"), price), "matched": best.get("n")}


def _bot_save(key: str, owner_sub: str, name: str, greeting: str, hours: str, handoff: str,
              faq_text: str, lang: str = "ar", items_text: str = "") -> dict:
    faq = parse_faq(faq_text)
    items = parse_items(items_text)
    if not key:
        key = "b_" + secrets.token_hex(9)
        _sql("INSERT INTO bot_site(key,owner_sub,name,lang,greeting,hours,handoff,faq_json,"
             "created_at,active,items_json,updated_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,1,$10,$11)",
             [key, str(owner_sub)[:120], str(name or "")[:80], str(lang or "ar"),
              str(greeting or "")[:300], str(hours or "")[:160], str(handoff or "")[:40],
              json.dumps(faq, ensure_ascii=False), _now(),
              json.dumps(items, ensure_ascii=False), _now()])
    else:
        _sql("UPDATE bot_site SET name=$1, greeting=$2, hours=$3, handoff=$4, faq_json=$5, "
             "lang=$6, items_json=$7, updated_at=$8 WHERE key=$9",
             [str(name or "")[:80], str(greeting or "")[:300], str(hours or "")[:160],
              str(handoff or "")[:40], json.dumps(faq, ensure_ascii=False), str(lang or "ar"),
              json.dumps(items, ensure_ascii=False), _now(), key])
    return {"key": key, "faq": faq, "items": items}


_BOT_JS = r"""(function(){
var K=__KEY__,B=__BASE__;
if(!K||window.__omegaBot){return}window.__omegaBot=1;
var d=document.createElement('div');d.setAttribute('data-omega-bot','');
d.style.cssText='position:fixed;inset-inline-end:16px;bottom:16px;z-index:2147483000;font:15px/1.5 system-ui,sans-serif;direction:rtl';
d.innerHTML='<button id="ob-b" aria-label="اسألنا" style="border:0;border-radius:999px;background:#6d4bff;color:#fff;padding:12px 18px;font:inherit;font-weight:700;box-shadow:0 8px 24px rgba(0,0,0,.28);cursor:pointer">اسألنا</button>'
+'<div id="ob-p" style="display:none;width:min(320px,92vw);max-height:70vh;overflow:auto;background:#121724;color:#eef1f7;border:1px solid #2b3348;border-radius:16px;padding:12px;box-shadow:0 14px 40px rgba(0,0,0,.45)">'
+'<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><b id="ob-n"></b>'
+'<button id="ob-x" aria-label="اقفل" style="margin-inline-start:auto;border:0;background:none;color:#9aa3ba;font:20px/1 system-ui;cursor:pointer">&times;</button></div>'
+'<div id="ob-g" style="color:#b9c0d2;font-size:.9rem;margin-bottom:8px"></div>'
+'<div id="ob-l" style="max-height:38vh;overflow:auto;margin-bottom:8px"></div>'
+'<div style="display:flex;gap:6px"><input id="ob-q" placeholder="اكتب سؤالك" autocomplete="off" style="flex:1;min-width:0;padding:8px 10px;border-radius:10px;border:1px solid #2b3348;background:#0e1320;color:#eef1f7;font:inherit">'
+'<button id="ob-s" style="border:0;border-radius:10px;background:#6d4bff;color:#fff;padding:8px 13px;font:inherit">اسأل</button></div>'
+'<div id="ob-h" style="display:none;margin-top:8px"></div></div>';
document.body.appendChild(d);
var p=document.getElementById('ob-p'),l=document.getElementById('ob-l');
function say(who,t){var e=document.createElement('div');e.style.cssText='margin:6px 0;padding:8px 10px;border-radius:10px;'+(who==='me'?'background:#1d2540;text-align:start':'background:#0e1320;border:1px solid #232a3c');e.textContent=t;l.appendChild(e);l.scrollTop=l.scrollHeight;}
function cfg(){fetch(B+'/api/bot/config?k='+encodeURIComponent(K)).then(function(r){return r.json()}).then(function(j){
if(!j||!j.ok){return}document.getElementById('ob-n').textContent=j.name||'الدعم';document.getElementById('ob-g').textContent=j.greeting||'';}).catch(function(){});}
function ask(){var q=document.getElementById('ob-q'),t=(q.value||'').trim();if(!t){return}q.value='';say('me',t);
var b=document.getElementById('ob-s');b.disabled=true;
fetch(B+'/api/bot/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({k:K,q:t})})
.then(function(r){return r.json()}).then(function(j){b.disabled=false;
if(!j||!j.ok){say('bot','مش قادر أرد دلوقتي. جرّب تاني بعد لحظة.');return}
say('bot',j.answer);
if(!j.matched){var h=document.getElementById('ob-h');h.style.display='block';
h.innerHTML=j.handoff?'<a href="https://wa.me/'+j.handoff+'" target="_blank" rel="noopener" style="display:inline-block;padding:8px 12px;border-radius:10px;background:#25D366;color:#062b16;text-decoration:none;font-weight:700">كلّم حد من الفريق</a>':'';
}
}).catch(function(){b.disabled=false;say('bot','النت قطع. جرّب تاني.');});}
document.getElementById('ob-b').onclick=function(){p.style.display=(p.style.display==='none'?'block':'none');if(p.style.display==='block'){cfg();document.getElementById('ob-q').focus();}};
document.getElementById('ob-x').onclick=function(){p.style.display='none'};
document.getElementById('ob-s').onclick=ask;
document.getElementById('ob-q').addEventListener('keydown',function(e){if(e.key==='Enter'){ask();}});
})();"""


def _not_found() -> Response:
    return HTMLResponse(_page("مش موجود",
                              "<div class=\"card\"><h2>مفيش حاجة بالاسم ده على حسابك</h2>"
                              "<p class=\"mut\">لو البوت بتاعك، هتلاقيه في صفحة بوتاتي.</p>"
                              "<p><a class=\"btn\" href=\"/bot\">بوتاتي</a></p></div>"),
                        status_code=404, headers={"cache-control": "no-store"})


def _bot_page(request) -> Response:
    """The owner's own bots: create, edit, delete, the widget line, and the leads. Keyed on the
    signed-in account, so a shop owner only ever sees their own."""
    acct = _account(request)
    if not acct:
        return _login_redirect("/bot")
    cid = acct["cid"]
    plan = _plan_for_account(cid, acct.get("email") or "")
    max_bots, max_items = _bot_limits(cid, acct.get("email") or "")
    saved = str(request.query_params.get("saved") or "")
    err = str(request.query_params.get("err") or "")
    edit_key = str(request.query_params.get("k") or "")
    cur = {}
    if edit_key:
        cur = _bot_owned(edit_key, cid)
        if not cur:
            return _not_found()
    rows = _my_bots(cid)
    base = _base(request)
    body = []
    if saved:
        body.append("<div class=\"card ok\"><b>تم.</b> %s</div>" % _e(saved))
    if err:
        body.append("<div class=\"card bad\"><b>مش اتعمل:</b> %s</div>" % _e(err))
    body.append("<div class=\"card\"><h2>خطتك: %s</h2><p class=\"mut\">%d بوت من %d · "
                "الكتالوج لحد %d منتج في البوت. <a href=\"/plans\">خطط أعلى</a></p></div>"
                % (_e(_PLAN_LABEL.get(plan, plan)), len(rows), max_bots, max_items))
    # the form: create a new one, or edit the one asked for
    faq_text = "\n\n".join((it.get("q", "") + "\n" + it.get("a", "")) for it in (cur.get("faq") or []))
    items_text = "\n".join((str(it.get("n") or "") + " - " + str(it.get("p") or "")).strip(" -")
                           for it in _bot_items(cur))
    if not edit_key and len(rows) >= max_bots:
        body.append("<div class=\"card\"><h2>وصلت لحد البوتات في خطة %s</h2>"
                    "<p class=\"mut\">خطتك فيها %d بوت، وده الحد. عشان تفتح بوت تاني، احذف واحد "
                    "أو ارفع الخطة.</p><p><a class=\"btn\" href=\"/plans\">شوف الخطط</a></p></div>"
                    % (_e(_PLAN_LABEL.get(plan, plan)), max_bots))
    else:
        body.append("<div class=\"card\"><h2>"
                    + ("تعديل البوت" if edit_key else "بوت جديد") +
                    "</h2>"
                    "<p class=\"mut\">البوت بيرد من الكتالوج والأسئلة اللي انت كاتبها، من غير أي "
                    "مكالمة موديل. لو السؤال مش موجود بيقول كده وبيحوّل لواتساب.</p>"
                    "<form method=\"post\" action=\"/bot/save\">"
                    "<input type=\"hidden\" name=\"key\" value=\"" + _e(edit_key) + "\">"
                    "<div class=\"row\"><div><label>اسم البوت / المحل</label>"
                    "<input name=\"name\" required value=\"" + _e(cur.get("name") or "") + "\"></div>"
                    "<div><label>رقم واتساب للتحويل (٢٠١٠...)</label>"
                    "<input name=\"handoff\" value=\"" + _e(cur.get("handoff") or "") + "\"></div></div>"
                    "<label>أول رسالة</label><input name=\"greeting\" value=\""
                    + _e(cur.get("greeting") or "اسأل عن أي حاجة عندنا") + "\">"
                    "<label>مواعيد العمل</label><input name=\"hours\" value=\""
                    + _e(cur.get("hours") or "") + "\">"
                    "<label>الكتالوج: منتج في كل سطر، الاسم بعده السعر (لحد %d منتج)</label>"
                    "<textarea name=\"items\" rows=\"8\" placeholder=\"قهوة - 45\nتوصيل - 30\">"
                    % max_items
                    + _e(items_text) + "</textarea>"
                    "<label>أسئلة وأجوبة تانية: سؤال في سطر، وجوابه في السطر اللي بعده، وسيب سطر "
                    "فاضي بين كل واحد</label>"
                    "<textarea name=\"faq\" rows=\"8\" placeholder=\"عندكم توصيل؟\nايوه، التوصيل ٣٠ "
                    "جنيه داخل المدينة.\">" + _e(faq_text) + "</textarea>"
                    "<p><button class=\"btn\" type=\"submit\">%s</button></p></form></div>"
                    % ("احفظ التعديل" if edit_key else "اعمل البوت"))
    # the bots this account has
    if rows:
        for r in rows:
            k = str(r.get("key"))
            n_leads = int((_one(_sql("SELECT count(*) AS n FROM bot_lead WHERE key=$1", [k]))
                           or {}).get("n") or 0)
            snippet = ("&lt;script src=\"%s/bot.js?k=%s\" defer&gt;&lt;/script&gt;"
                       % (_e(base), _e(k)))
            body.append("<div class=\"card\"><h2>%s <span class=\"pill\">%s</span></h2>"
                        "<p class=\"mut\">%d منتج في الكتالوج · %d سؤال · %d رسالة محفوظة · "
                        "واتساب: %s</p>"
                        "<p>حط السطر ده قبل &lt;/body&gt; في موقعك:</p><pre>%s</pre>"
                        "<p><a class=\"btn sm\" href=\"/bot/demo?k=%s\" target=\"_blank\">جرّبه</a> "
                        "<a class=\"btn ghost sm\" href=\"/bot?k=%s\">تعديل</a> "
                        "<form method=\"post\" action=\"/bot/%s/delete\" style=\"display:inline\">"
                        "<button class=\"btn ghost sm\" type=\"submit\">احذف</button></form></p></div>"
                        % (_e(r.get("name") or k), "شغال" if int(r.get("active") or 0) else "موقوف",
                           len(_bot_items(r)), len(_bot_get(k).get("faq") or []), n_leads,
                           _e(r.get("handoff") or "-"), snippet, _e(k), _e(k), _e(k)))
    else:
        body.append("<div class=\"card mut\">مفيش بوت على الحساب ده لسه. اعمل واحد من الفورم فوق."
                    "</div>")
    # this account's leads only
    leads = []
    for r in rows[:10]:
        leads.extend(_rows(_sql("SELECT key,name,phone,question,at FROM bot_lead WHERE key=$1 "
                                "ORDER BY at DESC LIMIT 8", [str(r.get("key"))])))
    body.append("<div class=\"card\"><h2>آخر الرسائل</h2>")
    if leads:
        body.append("<table><tr><th>البوت</th><th>الاسم</th><th>التليفون</th><th>السؤال</th>"
                    "<th>الوقت</th></tr>")
        for r in leads[:25]:
            body.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                        % (_e(r.get("key")), _e(r.get("name") or ""), _e(r.get("phone") or ""),
                           _e(str(r.get("question") or "")[:120]), _e(r.get("at"))))
        body.append("</table>")
    else:
        body.append("<p class=\"mut\">مفيش رسائل لسه.</p>")
    body.append("</div>")
    return HTMLResponse(_page("بوتاتي", "".join(body)), headers={"cache-control": "no-store"})


def _bot_demo_page(request, key: str) -> Response:
    row = _bot_get(key)
    if not row or not int(row.get("active") or 0):
        return HTMLResponse("<h1>404</h1>", status_code=404)
    html = ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"robots\" content=\"noindex\"><title>تجربة البوت</title></head>"
            "<body style=\"margin:0;background:#f6f4ef;color:#1b1b1b;font:17px/1.8 system-ui;"
            "direction:rtl\"><main style=\"max-width:640px;margin:0 auto;padding:28px 18px\">"
            "<h1 style=\"font-size:1.4rem\">%s</h1><p>دي صفحة تجربة. البوت تحت على الشمال.</p>"
            "<p class=\"mut\" style=\"color:#666\">أي سؤال يترد عليه من الأسئلة اللي انت كتبتها، "
            "ولو مش موجود بيقول كده.</p></main>"
            "<script src=\"%s/bot.js?k=%s\" defer></script></body></html>"
            % (_e(row.get("name") or "تجربة البوت"), _e(_base(request)), _e(key)))
    return HTMLResponse(html, headers={"cache-control": "no-store"})


# =====================================================================================
# 3. SEO for the pages we serve and the pages we publish
# =====================================================================================
PUBLIC_PAGES = (("/", 1.0, "daily"), ("/plans", 0.9, "weekly"), ("/services", 0.8, "weekly"),
                # 3.5.140: the free tools are the acquisition door, so they are meant to be found.
                ("/tools", 0.9, "weekly"),
                ("/contact", 0.6, "monthly"), ("/privacy", 0.3, "yearly"),
                ("/terms", 0.3, "yearly"))
_NOINDEX_PREFIX = ("/api/", "/selftest", "/subs", "/bot", "/admin", "/my-plan", "/build/", "/account",
                   "/login", "/signup", "/verify", "/reset", "/forgot", "/orders", "/v1/",
                   "/secret/", "/secrets/", "/auth/", "/leakwatch", "/company", "/prompt-lab")


def _seo_paths(app) -> list:
    """Every page a search engine is allowed to read: the fixed public pages, the client sites
    this build serves, and the pages published from the builder (recorded when they go up)."""
    out = [{"loc": p, "pri": pr, "freq": f} for p, pr, f in PUBLIC_PAGES]
    seen = set(x["loc"] for x in out)
    try:
        for r in getattr(app, "routes", ()):
            p = str(getattr(r, "path", "") or "")
            if not p.startswith("/sites/") or "{" in p:
                continue
            p = p.rstrip("/") or p
            if p in seen:
                continue
            seen.add(p)
            out.append({"loc": p, "pri": 0.7, "freq": "weekly"})
    except Exception:  # noqa: BLE001
        pass
    # 3.5.140: one entry per tool page, read from the factory's own table so a new tool is
    # in the sitemap the moment it is defined.
    try:
        from .api import TOOLS as _TOOLS  # noqa: PLC0415 - read at call time, not at import
        for _t in _TOOLS:
            _loc = "/tools/" + str(_t.get("id") or "")
            if _loc not in seen:
                seen.add(_loc)
                out.append({"loc": _loc, "pri": 0.8, "freq": "monthly"})
    except Exception:  # noqa: BLE001 - a sitemap never fails a page
        pass
    try:
        for row in _rows(_sql("SELECT v FROM omega_kv WHERE k LIKE 'seo:pub:%' LIMIT 200", [])):
            try:
                u = str(row.get("v") or "")
            except Exception:  # noqa: BLE001
                u = ""
            if u.startswith("http") and u not in seen:
                seen.add(u)
                out.append({"loc": u, "pri": 0.6, "freq": "monthly"})
    except Exception:  # noqa: BLE001
        pass
    # SEO (Main 14 Dec 15:04): the pages the builder published to our own domain are pages a
    # search engine has to find, and every one of them carries the moment it was published,
    # which is its lastmod. A page that was never published has no row here and is not listed.
    try:
        _seen_paths = set()
        for _x in out:
            _u = str(_x.get("loc") or "")
            _p = _u if _u.startswith("/") else "/" + _u.split("//", 1)[-1].split("/", 1)[-1]
            _seen_paths.add(_p)
        for row in _rows(_sql("SELECT k, v FROM omega_kv WHERE k LIKE 'pubpage:%' LIMIT 500", [])):
            _k = str(row.get("k") or "")
            _slug = _k.split("pubpage:", 1)[-1].strip()
            _loc = "/p/" + _slug
            if not _slug or _loc in _seen_paths:
                continue
            _seen_paths.add(_loc)
            seen.add(_loc)
            _item = {"loc": _loc, "pri": 0.7, "freq": "weekly"}
            try:
                _at = float(json.loads(str(row.get("v") or "{}")).get("at") or 0)
            except Exception:  # noqa: BLE001 - a page with no date is still a page
                _at = 0.0
            if _at > 0:
                _item["last"] = time.strftime("%Y-%m-%d", time.gmtime(_at))
            out.append(_item)
    except Exception:  # noqa: BLE001 - a sitemap never fails a page
        pass
    return out


def _sitemap_xml(app, base: str) -> str:
    parts = ["<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
             "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">"]
    for item in _seo_paths(app):
        loc = item["loc"]
        url = loc if loc.startswith("http") else base + loc
        _last = ("<lastmod>%s</lastmod>" % item["last"]) if item.get("last") else ""
        parts.append("<url><loc>%s</loc>%s<changefreq>%s</changefreq>"
                     "<priority>%.1f</priority></url>"
                     % (url.replace("&", "&amp;"), _last, item["freq"], item["pri"]))
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def _robots_txt(base: str) -> str:
    lines = ["User-agent: *", "Allow: /"]
    for p in ("/api/", "/selftest", "/subs", "/bot", "/admin", "/my-plan", "/build/", "/account",
              "/v1/", "/auth/", "/secret/", "/secrets/", "/login"):
        lines.append("Disallow: " + p)
    lines.append("")
    lines.append("Sitemap: %s/sitemap.xml" % base)
    return "\n".join(lines) + "\n"


def _plain_text(html: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", str(html or ""))
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;", " ", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _seo_inject(html: str, url: str, base: str) -> str:
    """Add the tags a crawler needs when the page does not carry them, and never replace a tag
    the page already has. Every built page gets a title, a description, a canonical, an og card
    and one JSON-LD block; a page that already has them is left exactly as it is."""
    if not isinstance(html, str) or "</head>" not in html:
        return html
    head = html.split("</head>", 1)[0]
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", head)
    title = _plain_text(m.group(1)) if m else ""
    low = head.lower()
    add = []
    desc = ""
    m2 = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', head)
    if m2:
        desc = _plain_text(m2.group(1))
    if not desc:
        body = html.split("</head>", 1)[1]
        desc = _plain_text(body)[:220] or title
        add.append('<meta name="description" content="%s">' % desc.replace('"', "&quot;"))
    if 'property="og:title"' not in low and "property='og:title'" not in low:
        add.append('<meta property="og:title" content="%s">' % (title or "OMEGA AI").replace('"', "&quot;"))
    if "og:description" not in low:
        add.append('<meta property="og:description" content="%s">' % desc.replace('"', "&quot;"))
    if "og:type" not in low:
        add.append('<meta property="og:type" content="website">')
    if "og:url" not in low:
        add.append('<meta property="og:url" content="%s">' % url)
    if "og:site_name" not in low:
        add.append('<meta property="og:site_name" content="OMEGA AI">')
    # 3.5.071 (Main 19:36): the card had a title and no picture. The logo is the only image we
    # actually own, so the card points at it instead of at an image nobody made.
    if "og:image" not in low:
        add.append('<meta property="og:image" content="%s/omega-logo.png">' % base.rstrip("/"))
    if "rel=\"canonical\"" not in low and "rel='canonical'" not in low:
        add.append('<link rel="canonical" href="%s">' % url)
    if "application/ld+json" not in low:
        org = {"@context": "https://schema.org", "@type": "Organization", "name": "OMEGA AI",
               "url": base, "areaServed": "EG", "inLanguage": "ar"}
        page = {"@context": "https://schema.org", "@type": "WebPage", "name": title or "OMEGA AI",
                "description": desc, "url": url, "inLanguage": "ar", "isPartOf": {"@type": "WebSite",
                "name": "OMEGA AI", "url": base}}
        add.append('<script type="application/ld+json">%s</script>'
                   % json.dumps([org, page], ensure_ascii=False))
    if not add:
        return html
    return html.replace("</head>", "".join(add) + "</head>", 1)


def _crawl_check(url: str) -> dict:
    """Read a page the way a crawler does and report what it actually finds."""
    out = {"url": url, "ok": False}
    if not str(url or "").startswith("http"):
        out["error"] = "need a full url"
        return out
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
            "Accept": "text/html,application/xhtml+xml"})
        with urllib.request.urlopen(req, timeout=25) as resp:  # noqa: S310 - the caller's url
            raw = resp.read(600000)
            out["status"] = int(getattr(resp, "status", 0) or 0)
            ctype = str(resp.headers.get("content-type") or "")
        out["content_type"] = ctype
        html = raw.decode("utf-8", "replace")
        out["ok"] = out["status"] == 200 and "html" in ctype
        m = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
        out["title"] = _plain_text(m.group(1)) if m else ""
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', html)
        out["description"] = _plain_text(m.group(1)) if m else ""
        m = re.search(r'(?is)<meta\s+name=["\']robots["\']\s+content=["\'](.*?)["\']', html)
        out["robots_meta"] = (m.group(1) if m else "").strip()
        m = re.search(r'(?is)<link\s+rel=["\']canonical["\']\s+href=["\'](.*?)["\']', html)
        out["canonical"] = m.group(1) if m else ""
        types = re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html)
        ld = []
        for t in types[:5]:
            try:
                v = json.loads(t)
                for item in (v if isinstance(v, list) else [v]):
                    if isinstance(item, dict) and item.get("@type"):
                        ld.append(str(item.get("@type")))
            except Exception:  # noqa: BLE001
                ld.append("invalid-json")
        out["structured_data"] = ld
        out["h1"] = len(re.findall(r"(?is)<h1[^>]*>", html))
        out["words"] = len(_plain_text(html).split())
        out["indexable"] = bool(out["title"]) and out["status"] == 200 and "noindex" not in out["robots_meta"].lower()
        out["missing"] = [k for k in ("title", "description", "canonical", "structured_data")
                          if not out.get(k)]
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:120])
    return out


# =====================================================================================
# 4. leakwatch delivery: the report reaches a person, and that is recorded
# =====================================================================================
def deliver_report(to_email: str, repo: str, count: int, findings: list = None,
                   by: str = "") -> dict:
    """Mail one scan report to the person who asked for it. Nothing here contacts a repository
    owner: that notice stays a draft the owner approves, as the product already decides. What
    this does is make "the client was told" a fact with a timestamp instead of a claim."""
    to_email = str(to_email or "").strip().lower()
    out = {"ok": False, "to": to_email, "repo": repo}
    if "@" not in to_email:
        out["error"] = "no email on the account"
        return out
    send = _T.get("send_mail")
    if not send:
        out["error"] = "no sender configured"
        return out
    rows = []
    for f in (findings or [])[:20]:
        if not isinstance(f, dict):
            continue
        rows.append("• %s — %s (%s)" % (str(f.get("path") or "?")[:120],
                                        str(f.get("label_ar") or f.get("kind") or "مفتاح")[:60],
                                        str(f.get("confidence") or "")))
    body = ("تقرير فحص الثغرات\n\nالمستودع: %s\nعدد النتائج: %d\n\n%s\n\n"
            "كل نتيجة بتقول مكان المفتاح ونوعه وخطوات تغييره. مفيش أي قيمة مفتاح في التقرير، "
            "ومحدش من صاحب المستودع اتبعتله حاجة.\n\nOMEGA AI" %
            (repo, int(count or 0), "\n".join(rows) if rows else "مفيش نتائج في آخر فحص."))
    html = ("<div dir=\"rtl\" style=\"font:16px/1.8 system-ui;color:#111\">"
            "<h2>تقرير فحص الثغرات</h2><p>المستودع: <b>%s</b><br>عدد النتائج: <b>%d</b></p>"
            "<pre style=\"white-space:pre-wrap\">%s</pre>"
            "<p style=\"color:#666;font-size:.9rem\">مفيش قيم مفاتيح في الرسالة دي. "
            "صاحب المستودع لسه محدش كلّمه.</p></div>"
            % (_e(repo), int(count or 0), _e("\n".join(rows) if rows else "مفيش نتائج.")))
    try:
        res = send(to_email, "تقرير فحص الثغرات: %s" % repo, body, html) or {}
    except Exception as exc:  # noqa: BLE001
        res = {"ok": False, "error": repr(exc)[:120]}
    out["provider"] = res.get("provider")
    out["ok"] = bool(res.get("ok"))
    if not out["ok"]:
        out["error"] = str(res.get("error") or "send failed")[:80]
    try:
        kv_set = _T.get("kv_set")
        if kv_set:
            kv_set("lw:deliv:" + time.strftime("%Y%m%d%H%M%S", time.gmtime()),
                   json.dumps({"to": to_email, "repo": repo, "count": int(count or 0),
                               "ok": out["ok"], "err": out.get("error") or "",
                               "by": str(by)[:60], "at": _now()}, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        pass
    _LOG.info("leakwatch report to=%s repo=%s ok=%s", to_email, repo, out["ok"])
    return out


# =====================================================================================
# 5. priority in the queue, read by the code that dispatches
# =====================================================================================
# A paying client is served before a free one when the site is busy, a higher plan before a
# lower one, and two clients on the same plan in the order they arrived. The rank travels with
# the request through a context variable, and the executor that runs the model calls reads it
# when the call is submitted: the ordering is in the dispatcher, not on the plan record.
PRIO = contextvars.ContextVar("omega_prio", default=(3, 0.0))
_RANK = {"owner": 0, "business": 1, "pro": 2, "free": 3, "": 4}
_QUEUE_STATS = {"served": 0, "waiting": 0, "by_rank": {}}


def rank_for_tier(tier_id: str) -> int:
    return int(_RANK.get(str(tier_id or ""), 3))


class PriorityExecutor(object):
    """A thread pool with a priority gate in front of it.

    submit() puts the work on a heap keyed by (rank, arrival time, sequence) and returns at
    once; one dispatcher thread hands work to the pool in that order. If the dispatcher ever
    dies, submit falls back to the pool directly, so a bug here costs ordering and never a
    stuck request.
    """
    def __init__(self, workers: int = 48, name: str = "omega-ask"):
        import concurrent.futures as _cf
        self._pool = _cf.ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)
        self._heap = []
        self._seq = 0
        self._cv = threading.Condition()
        self._alive = True
        self._t = threading.Thread(target=self._dispatch, name="omega-prio", daemon=True)
        self._t.start()

    def _dispatch(self):
        while True:
            try:
                with self._cv:
                    while not self._heap:
                        self._cv.wait(0.5)
                    rank, ts, seq, fn, args, kwargs, fut = heapq.heappop(self._heap)
                    _QUEUE_STATS["waiting"] = max(0, _QUEUE_STATS["waiting"] - 1)
                    _QUEUE_STATS["served"] = int(_QUEUE_STATS["served"]) + 1
                    _QUEUE_STATS["by_rank"][str(rank)] = int(_QUEUE_STATS["by_rank"].get(str(rank), 0)) + 1
                if not fut.set_running_or_notify_cancel():
                    continue
                self._pool.submit(self._run, fut, fn, args, kwargs)
            except Exception:  # noqa: BLE001 - the dispatcher never dies on one item
                continue

    @staticmethod
    def _run(fut, fn, args, kwargs):
        try:
            fut.set_result(fn(*args, **kwargs))
        except BaseException as exc:  # noqa: BLE001 - the future carries it, as a pool would
            fut.set_exception(exc)

    def submit(self, fn, *args, **kwargs):
        import concurrent.futures as _cf
        fut = _cf.Future()
        try:
            rank, ts = PRIO.get()
        except Exception:  # noqa: BLE001
            rank, ts = 3, time.time()
        try:
            with self._cv:
                self._seq += 1
                heapq.heappush(self._heap, (int(rank), float(ts or time.time()), self._seq,
                                            fn, args, kwargs, fut))
                _QUEUE_STATS["waiting"] = int(_QUEUE_STATS["waiting"]) + 1
                self._cv.notify()
            return fut
        except Exception:  # noqa: BLE001
            return self._pool.submit(fn, *args, **kwargs)

    def shutdown(self, wait=False):
        self._alive = False
        try:
            self._pool.shutdown(wait=wait)
        except Exception:  # noqa: BLE001
            pass


def queue_order_probe(n: int = 4) -> dict:
    """Prove the ordering with a one-worker queue: submit free first, then pro, then business,
    and report the order they actually ran in."""
    ex = PriorityExecutor(workers=1, name="omega-prio-probe")
    order = []
    done = []
    try:
        def job(tag):
            time.sleep(0.05)
            order.append(tag)
            return tag
        seq = [("free", 3), ("free2", 3), ("pro", 2), ("business", 1)]
        for tag, rank in seq:
            tok = PRIO.set((rank, time.time()))
            try:
                done.append(ex.submit(job, tag))
            finally:
                PRIO.reset(tok)
        for f in done:
            f.result(timeout=10)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": repr(exc)[:120], "ran": order}
    finally:
        ex.shutdown(wait=False)
    want = ["business", "pro", "free", "free2"]
    return {"ok": order == want, "ran": order, "want": want}


# =====================================================================================
# routes
# =====================================================================================
async def _form(request) -> dict:
    try:
        raw = await request.body()
    except Exception:  # noqa: BLE001
        return {}
    ctype = str(request.headers.get("content-type") or "").lower()
    try:
        if "application/json" in ctype:
            body = json.loads(raw or b"{}")
            return body if isinstance(body, dict) else {}
        return {k: (v[0] if isinstance(v, list) and v else "")
                for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
    except Exception:  # noqa: BLE001
        return {}


def _redirect(location: str) -> Response:
    return Response(status_code=303, headers={"location": location, "cache-control": "no-store"})


def install(app, *, read_session=None, neon_sql=None, esc=None, owner_ok=None, send_mail=None,
            tiers=(), tier_row=None, kv_get=None, kv_set=None, base_url=None, plan_reqs=None,
            tier_of=None, web_ip=None, api_globals=None):
    """Attach every surface above to the running app. Called once, at the end of overlay_api."""
    _T.update({"read_session": read_session, "neon_sql": neon_sql, "esc": esc,
               "owner_ok": owner_ok, "send_mail": send_mail, "tiers": tiers or (),
               "tier_row": tier_row, "kv_get": kv_get, "kv_set": kv_set, "base_url": base_url,
               "plan_reqs": plan_reqs, "tier_of": tier_of, "web_ip": web_ip})

    # --- the dispatcher: the model calls go through a queue that orders by plan -----------
    if api_globals is not None and api_globals.get("_EXEC") is not None:
        try:
            _old = api_globals.get("_EXEC")
            if not isinstance(_old, PriorityExecutor):
                api_globals["_EXEC"] = PriorityExecutor(
                    workers=int(getattr(_old, "_max_workers", 48) or 48))
                _LOG.warning("dispatcher replaced with the priority queue")
        except Exception as exc:  # noqa: BLE001 - a failed swap leaves the old pool working
            _LOG.warning("priority dispatcher not installed: %r", exc)

    @app.middleware("http")
    async def _suite_mw(request, call_next):
        path = str(request.url.path or "/")
        # the rank this request will be dispatched with
        try:
            if path in ("/api/webchat", "/v1/chat", "/api/run", "/api/task", "/api/speech",
                        "/api/tts", "/api/voice"):
                tier = "free"
                try:
                    sess = _session(request)
                    cid = str(sess.get("sub") or sess.get("email") or "")[:120]
                    if cid:
                        fn = _T.get("tier_of")
                        tier = str((fn(cid) or {}).get("id") or "free") if fn else "free"
                except Exception:  # noqa: BLE001
                    tier = "free"
                PRIO.set((rank_for_tier(tier), time.time()))
        except Exception:  # noqa: BLE001
            pass
        response = await call_next(request)
        # SEO on the pages a crawler may read, and only on those
        try:
            if (request.method == "GET" and not path.startswith(_NOINDEX_PREFIX)
                    and (path == "/" or path.rstrip("/") in [p for p, _a, _b in PUBLIC_PAGES]
                         or path.startswith("/sites/"))):
                ctype = str(response.headers.get("content-type") or "")
                body = getattr(response, "body", None)
                if "text/html" in ctype and body is None and hasattr(response, "body_iterator"):
                    chunks = []
                    async for chunk in response.body_iterator:
                        chunks.append(chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode())
                    body = b"".join(chunks)
                if "text/html" in ctype and isinstance(body, (bytes, bytearray)) and len(body) < 800000:
                    html = body.decode("utf-8", "replace")
                    url = _base(request) + path
                    new = _seo_inject(html, url, _base(request))
                    if new != html:
                        from starlette.responses import HTMLResponse as _HR
                        resp = _HR(content=new, status_code=response.status_code)
                        for k, v in response.headers.items():
                            if k.lower() not in ("content-length", "content-type"):
                                resp.headers[k] = v
                        return resp
        except Exception:  # noqa: BLE001 - a tag that fails must never cost the page
            pass
        return response

    # --- subscriptions -------------------------------------------------------------------
    @app.get("/subs")
    def subs_page(request: Request):
        _ensure_schema()
        return _my_subs_page(request)

    @app.get("/api/my/sub")
    def api_my_sub(request: Request):
        acct = _account(request)
        if not acct:
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        _ensure_schema()
        out = []
        for r in _own_subs(acct["cid"], acct.get("email")):
            out.append({"id": r.get("id"), "plan": r.get("plan"),
                        "started_on": r.get("started_on"), "ends_on": r.get("ends_on"),
                        "price_egp": r.get("price_egp"), "status": r.get("status"),
                        "days_left": _days_left(r.get("ends_on"))})
        return JSONResponse({"ok": True, "plan": _plan_for_account(acct["cid"], acct.get("email") or ""),
                             "count": len(out), "subs": out},
                            headers={"cache-control": "no-store"})

    @app.get("/admin")
    def admin_page(request: Request):
        _gate = _owner_gate(request)
        if _gate is not None:
            return _gate
        _ensure_schema()
        return _admin_page(request)

    @app.post("/subs/add")
    async def subs_add(request: Request):
        _gate = _owner_gate(request)
        if _gate is not None:
            return _gate
        _ensure_schema()
        f = await _form(request)
        res = _sub_add(f.get("email"), f.get("name"), f.get("plan"), f.get("months"),
                       f.get("price") or 0, f.get("ref"), f.get("note"))
        if not res.get("ok"):
            return _redirect("/admin?err=" + urllib.parse.quote(str(res.get("error"))[:160]))
        return _redirect("/admin?saved=" + urllib.parse.quote(
            "%s لحد %s" % (_PLAN_AR.get(str(res.get("plan")), res.get("plan")), res.get("ends_on"))))

    @app.post("/subs/{sid}/extend")
    async def subs_extend(sid: str, request: Request):
        _gate = _owner_gate(request)
        if _gate is not None:
            return _gate
        f = await _form(request)
        row = _sub_by_id(sid)
        if not row:
            return _redirect("/admin?err=" + urllib.parse.quote("الاشتراك مش موجود"))
        months = max(1, min(24, int(f.get("months") or 1)))
        base_day = str(row.get("ends_on") or _today())
        if base_day < _today():
            base_day = _today()
        ends = _add_months(base_day, months)
        _sql("UPDATE sub_client SET ends_on=$1, status='active' WHERE id=$2", [ends, str(sid)])
        _log_event(str(sid), "extend", 0, "to %s" % ends)
        if row.get("cid"):
            _write_tier(str(row.get("cid")), str(row.get("plan") or "pro"),
                        time.mktime(time.strptime(str(row.get("started_on") or _today()), "%Y-%m-%d")),
                        time.mktime(time.strptime(ends, "%Y-%m-%d")) + 86399,
                        str(row.get("email") or ""))
        return _redirect("/admin?saved=" + urllib.parse.quote("اتمدد لحد %s" % ends))

    @app.post("/subs/{sid}/cancel")
    async def subs_cancel(sid: str, request: Request):
        """The owner cancels any subscription from the admin page; a client cancels their own
        from /subs and nothing else."""
        acct = _account(request)
        if not acct:
            return _login_redirect("/subs")
        row = _sub_by_id(sid)
        is_owner = _is_owner(request)
        mine = bool(row) and (str(row.get("cid") or "") == acct["cid"] or
                              (acct.get("email") and
                               str(row.get("email") or "").strip().lower() == acct["email"]))
        if not row or not (is_owner or mine):
            return _not_found()
        _sql("UPDATE sub_client SET status='canceled' WHERE id=$1", [str(sid)])
        _log_event(str(sid), "cancel", 0, "by owner" if is_owner else "by client")
        if row.get("cid"):
            _clear_tier(str(row.get("cid")))
        back = "/admin?saved=" if is_owner else "/subs?saved="
        return _redirect(back + urllib.parse.quote("اتلغى ورجع للمجاني"))

    @app.get("/my-plan")
    def my_plan(request: Request):
        _ensure_schema()
        return _my_plan_page(request)

    @app.get("/api/subs/list")
    def api_subs_list(request: Request):
        if not _is_owner(request):
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        _ensure_schema()
        rows = _subs_all()
        out = []
        for r in rows:
            out.append({"id": r.get("id"), "email": r.get("email"), "plan": r.get("plan"),
                        "started_on": r.get("started_on"), "ends_on": r.get("ends_on"),
                        "price_egp": r.get("price_egp"), "status": r.get("status"),
                        "days_left": _days_left(r.get("ends_on"))})
        return JSONResponse({"ok": True, "count": len(out), "subs": out},
                            headers={"cache-control": "no-store"})

    # --- support bot ---------------------------------------------------------------------
    @app.get("/bot")
    def bot_page(request: Request):
        _ensure_schema()
        return _bot_page(request)

    @app.post("/bot/save")
    async def bot_save(request: Request):
        acct = _account(request)
        if not acct:
            return _login_redirect("/bot")
        _ensure_schema()
        f = await _form(request)
        cid = acct["cid"]
        key = str(f.get("key") or "")
        max_bots, max_items = _bot_limits(cid, acct.get("email") or "")
        if key:
            if not _bot_owned(key, cid):
                return _not_found()
        elif len(_my_bots(cid)) >= max_bots:
            return _redirect("/bot?err=" + urllib.parse.quote(
                "وصلت لحد البوتات في خطتك: %d بوت. احذف واحد أو ارفع الخطة." % max_bots))
        items = parse_items(f.get("items"))
        if len(items) > max_items:
            return _redirect("/bot?err=" + urllib.parse.quote(
                "الكتالوج في خطتك بياخد %d منتج، وانت كتبت %d. شيل الزيادة أو ارفع الخطة."
                % (max_items, len(items))))
        res = _bot_save(key, cid, f.get("name"), f.get("greeting"), f.get("hours"),
                        f.get("handoff"), f.get("faq"), f.get("lang") or "ar", f.get("items"))
        return _redirect("/bot?k=" + urllib.parse.quote(str(res.get("key"))) +
                         "&saved=" + urllib.parse.quote("اتحفظ. البوت شغال على المفتاح ده."))

    @app.post("/bot/{key}/delete")
    async def bot_delete(key: str, request: Request):
        acct = _account(request)
        if not acct:
            return _login_redirect("/bot")
        _ensure_schema()
        if not _bot_owned(key, acct["cid"]):
            return _not_found()
        _sql("DELETE FROM bot_site WHERE key=$1 AND owner_sub=$2", [str(key), acct["cid"]])
        _sql("DELETE FROM bot_lead WHERE key=$1", [str(key)])
        return _redirect("/bot?saved=" + urllib.parse.quote("البوت اتحذف هو ورسائله."))

    @app.get("/bot.js")
    def bot_js(request: Request, k: str = ""):
        js = _BOT_JS.replace("__KEY__", json.dumps(str(k or ""))).replace(
            "__BASE__", json.dumps(_base(request)))
        return Response(content=js, media_type="application/javascript",
                        headers={"cache-control": "public, max-age=300",
                                 "access-control-allow-origin": "*"})

    @app.get("/api/bot/config")
    def bot_config(request: Request, k: str = ""):
        _ensure_schema()
        row = _bot_get(k)
        cors = {"access-control-allow-origin": "*", "cache-control": "no-store"}
        if not row or not int(row.get("active") or 0):
            return JSONResponse({"ok": False}, status_code=404, headers=cors)
        return JSONResponse({"ok": True, "name": row.get("name") or "الدعم",
                             "greeting": row.get("greeting") or "",
                             "hours": row.get("hours") or "",
                             "handoff": row.get("handoff") or ""}, headers=cors)

    @app.options("/api/bot/ask")
    def bot_ask_pre(request: Request):
        return Response(status_code=204, headers={
            "access-control-allow-origin": "*", "access-control-allow-methods": "POST, OPTIONS",
            "access-control-allow-headers": "content-type", "access-control-max-age": "600"})

    @app.post("/api/bot/ask")
    async def bot_ask(request: Request):
        cors = {"access-control-allow-origin": "*", "cache-control": "no-store"}
        _ensure_schema()
        body = await _form(request)
        key = str(body.get("k") or "")[:40]
        q = str(body.get("q") or "")[:400]
        row = _bot_get(key)
        if not row or not int(row.get("active") or 0):
            return JSONResponse({"ok": False, "error": "unknown bot"}, status_code=404, headers=cors)
        ip = ""
        fn = _T.get("web_ip")
        if fn:
            try:
                ip = str(fn(request) or "")
            except Exception:  # noqa: BLE001
                ip = ""
        if not _bot_allow(key, ip):
            return JSONResponse({"ok": False, "answer": "الرسائل كتير دلوقتي. جرّب بعد شوية."},
                                status_code=429, headers=cors)
        hit = match_item(_bot_items(row), q) or match_faq(row.get("faq") or [], q)
        if hit:
            answer, matched = hit["answer"], True
        else:
            answer, matched = ("مش متأكد من الإجابة دي. اكتبلي سؤالك بشكل تاني، أو كلّم حد من الفريق "
                               "على واتساب.", False)
        phone = str(body.get("phone") or "")[:24]
        name = str(body.get("name") or "")[:60]
        if phone or not matched:
            try:
                _sql("INSERT INTO bot_lead(id,key,name,phone,question,answer,at,ip) "
                     "VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
                     [_new_id("bl_"), key, name, phone, q, answer[:400], _now(), ip[:60]])
            except Exception:  # noqa: BLE001
                pass
        return JSONResponse({"ok": True, "answer": answer, "matched": bool(matched),
                             "handoff": str(row.get("handoff") or ""),
                             "hours": str(row.get("hours") or "")}, headers=cors)

    @app.get("/bot/demo")
    def bot_demo(request: Request, k: str = ""):
        _ensure_schema()
        return _bot_demo_page(request, k)

    # --- SEO -----------------------------------------------------------------------------
    @app.get("/robots.txt")
    def robots(request: Request):
        return PlainTextResponse(_robots_txt(_base(request)),
                                 headers={"cache-control": "public, max-age=600"})

    @app.get("/sitemap.xml")
    def sitemap(request: Request):
        return Response(content=_sitemap_xml(app, _base(request)), media_type="application/xml",
                        headers={"cache-control": "public, max-age=600"})

    @app.get("/api/seo/check")
    def seo_check(request: Request, url: str = ""):
        if not _is_owner(request):
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        target = str(url or "").strip() or (_base(request) + "/")
        res = _crawl_check(target)
        res["in_sitemap"] = any((x["loc"] == urllib.parse.urlparse(target).path)
                                for x in _seo_paths(app))
        return JSONResponse(res, headers={"cache-control": "no-store"})

    @app.get("/seo")
    def seo_page(request: Request):
        if not _is_owner(request):
            return _login_redirect()
        base = _base(request)
        targets = [_base(request) + p for p, _a, _b in PUBLIC_PAGES]
        rows = []
        for t in targets:
            r = _crawl_check(t)
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                        % (_e(t.replace(base, "") or "/"),
                           "<span class=\"ok\">%s</span>" % _e(r.get("status")) if r.get("ok")
                           else "<span class=\"bad\">%s</span>" % _e(r.get("status") or r.get("error")),
                           _e(str(r.get("title") or "")[:60]),
                           "ايوه" if r.get("description") else "<span class=\"bad\">لأ</span>",
                           _e(", ".join(r.get("structured_data") or []) or "لأ")))
        body = ("<div class=\"card\"><h2>فحص اللي محركات البحث بتقراه</h2>"
                "<p class=\"mut\">كل سطر هو قراءة حقيقية للصفحة بوكيل جوجل: العنوان، الوصف، "
                "و البيانات المنظمة. الصفحات المتاحة: <a href=\"/sitemap.xml\">sitemap.xml</a> · "
                "<a href=\"/robots.txt\">robots.txt</a></p><table>"
                "<tr><th>الصفحة</th><th>الحالة</th><th>العنوان</th><th>وصف</th><th>بيانات منظمة</th></tr>"
                + "".join(rows) + "</table></div>")
        return HTMLResponse(_page("SEO", body), headers={"cache-control": "no-store"})

    # --- leakwatch delivery ---------------------------------------------------------------
    @app.post("/api/lw/email-report")
    async def lw_email(request: Request):
        sess = _session(request)
        if not sess:
            return JSONResponse({"ok": False, "error": "login_required"}, status_code=401)
        body = await _form(request)
        to = str(sess.get("email") or "").strip().lower()
        if _is_owner(request) and body.get("to"):
            to = str(body.get("to") or "").strip().lower()
        repo = str(body.get("repository") or "")[:140]
        try:
            count = int(body.get("count") or 0)
        except Exception:  # noqa: BLE001
            count = 0
        findings = body.get("findings") if isinstance(body.get("findings"), list) else []
        res = deliver_report(to, repo, count, findings, by=str(sess.get("sub") or ""))
        return JSONResponse(res, status_code=(200 if res.get("ok") else 422),
                            headers={"cache-control": "no-store"})

    # --- the bot's own reading, on our table, cleaned up after itself ---------------------
    @app.post("/selftest/bot-probe")
    async def selftest_bot_probe(request: Request):
        """3.5.071 (Main 19:36): create one probe bot, let a real question be asked against it
        through /api/bot/ask, then delete the row. Probe key only, and the delete is limited to
        rows this route created (owner_sub = probe:selftest), so it can never touch a client's."""
        pk = (api_globals or {}).get("_probe_ok")
        if not pk or not pk(request):
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        _ensure_schema()
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            body = {}
        body = body if isinstance(body, dict) else {}
        act = str(body.get("action") or "count")
        key = str(body.get("key") or "")

        def _count():
            r = _rows(_sql("SELECT count(*) AS n FROM bot_site"))
            try:
                return int((r[0] or {}).get("n") or 0) if r else -1
            except Exception:  # noqa: BLE001
                return -1

        def _calls():
            g = api_globals or {}
            d = g.get("_MODEL_CALLERS") or {}
            try:
                return int(sum(int(v) for v in d.values()))
            except Exception:  # noqa: BLE001
                return -1

        if act == "reset":
            d = (api_globals or {}).get("_MODEL_CALLERS")
            if isinstance(d, dict):
                d.clear()
            return JSONResponse({"ok": True, "calls": _calls(), "rows": _count()})
        if act == "count":
            return JSONResponse({"ok": True, "calls": _calls(), "rows": _count()})
        if act == "create":
            before = _count()
            res = _bot_save("", "probe:selftest", "OMEGA probe", "أهلاً",
                            "", "", "مواعيد العمل\nمن ٩ الصبح لـ ٦ المغرب.",
                            "ar")
            return JSONResponse({"ok": True, "key": str(res.get("key") or ""),
                                 "faq": len(res.get("faq") or []),
                                 "rows_before": before, "rows_after": _count()})
        if act == "delete" and key:
            before = _count()
            _sql("DELETE FROM bot_site WHERE key=$1 AND owner_sub=$2", [key, "probe:selftest"])
            left = _rows(_sql("SELECT count(*) AS n FROM bot_site WHERE key=$1", [key]))
            return JSONResponse({"ok": True, "rows_before": before, "rows_after": _count(),
                                 "row_gone": (int((left[0] or {}).get("n") or 0) if left else -1) == 0})
        return JSONResponse({"ok": False, "error": "bad_action"}, status_code=422)

    # --- one honest status read -----------------------------------------------------------
    @app.get("/selftest/suite")
    def selftest_suite(request: Request):
        if not _is_owner(request):
            return JSONResponse({"ok": False, "error": "not_found"}, status_code=404)
        ex = (api_globals or {}).get("_EXEC")
        return JSONResponse({
            "version": VERSION,
            "schema": _ensure_schema(),
            "dispatcher": type(ex).__name__,
            "queue": queue_order_probe(),
            "queue_stats": dict(_QUEUE_STATS),
            "seo_paths": [x["loc"] for x in _seo_paths(app)][:40],
            "mail": bool(_T.get("send_mail")),
            "routes": sorted([str(getattr(r, "path", "")) for r in getattr(app, "routes", ())
                              if str(getattr(r, "path", "")).startswith(
                                  ("/subs", "/bot", "/my-plan", "/seo", "/sitemap", "/robots"))]),
        }, headers={"cache-control": "no-store"})

    _LOG.warning("suite installed: subscriptions, bot, seo, leakwatch delivery, priority queue")
    return {"ok": True, "version": VERSION}
