import ast
import hashlib
from pathlib import Path
import sys

p=Path(sys.argv[1]); raw=p.read_bytes()
assert (len(raw),hashlib.md5(raw).hexdigest())==(3579630,'4d9ed59e82feee83af63718f670e2b06'), 'wrong release base'
src=raw.decode(); s=src

def once(old,new):
    global s
    assert s.count(old)==1, f'anchor count {s.count(old)}: {old[:90]}'
    s=s.replace(old,new,1)

once('VERSION = "3.5.482"','VERSION = "3.5.483"')
once('await _run_budgeted(_budget, _core_answer, msg, history, want_search, _planned, file_text, file_name, _me_sub)',
     'await _run_budgeted(_budget, _core_answer, msg, history, want_search, _planned, file_text, file_name, _me_sub, _req_t0)')
once('def _core_answer_pre(msg, history=None, want_search=False, planned=None, file_text="", file_name="", sub=""):',
     'def _core_answer_pre(msg, history=None, want_search=False, planned=None, file_text="", file_name="", sub="", turn_started_at=None):')
once('def _core_answer(msg, history=None, want_search=False, planned=None, file_text="", file_name="", sub=""):\n    logging.getLogger("omega.core").info("core_answer copy 3 running")',
     'def _core_answer(msg, history=None, want_search=False, planned=None, file_text="", file_name="", sub="", turn_started_at=None):\n    logging.getLogger("omega.core").info("core_answer copy 3 running")')
once('_core_answer_pre(msg, history, want_search, planned, file_text, file_name, sub)',
     '_core_answer_pre(msg, history, want_search, planned, file_text, file_name, sub, turn_started_at=turn_started_at)')
start=s.index('            _ans_s, _srcs_s = _core_answer_v1(msg, history, want_search, planned, file_text, file_name)\n',s.index('def _core_answer_pre('))
end=s.index('    # 3.4.281: arithmetic, the date and the weather',start)
old=s[start:end]; assert old.count('_guard_err("_core_answer:search_room")')==1 and old.count('_guard_err("_core_answer:search_delegate")')==1
s=s[:start]+'''            _ans_s, _srcs_s = _core_answer_v1(msg, history, want_search, planned, file_text, file_name)
            _fin = _final_clean(_ans_s, msg, _srcs_s)
            _fin_ans = _fin[0] if isinstance(_fin, (tuple, list)) else _fin
        except Exception as exc:  # noqa: BLE001 - a search crash falls through, and says so
            logging.getLogger("omega.search").error(
                "search delegate raised %s; falling through to the pool %s",
                type(exc).__name__, _evt("search_delegate_error", "SR010"), exc_info=True)
            _guard_err("_core_answer:search_delegate")
        else:
            if not _dead_answer(_fin_ans):
                return _fin
            # 3.5.483: enforce the original request's deadline, outside the search exception
            # handler. Direct non-web callers start their budget at entry to this function.
            _search_start = _t_pre0 if turn_started_at is None else turn_started_at
            _rem = (_search_start + _TURN_SEARCH) - _time.time()
            _down = str(_SEARCH_DOWN.get("why") or "") if isinstance(_SEARCH_DOWN, dict) else ""
            if _rem < 6.0 or _down == "providers_unavailable":
                logging.getLogger("omega.search").warning(
                    "search dead (%s, %.1fs left); honest line instead of a model detour %s",
                    _down or "unknown", _rem, _evt("search_dead_no_room", "SR009"))
                return (_NO_SOURCE_LINE, [])
            logging.getLogger("omega.search").warning(
                "search branch came back dead; falling through to the pool %s",
                _evt("search_dead", "SR007"))
            _td2 = _TURN.get()
            if isinstance(_td2, dict):
                _td2["search_dead"] = True
            want_search = False
            planned = dict(_CHAT_PLAN)
'''+s[end:]
ast.parse(s)
p.write_text(s,encoding='utf-8');print('release api.py',len(p.read_bytes()),hashlib.md5(p.read_bytes()).hexdigest())
