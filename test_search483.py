import ast
import contextvars
import logging
from pathlib import Path
import re
import sys
import types

source=Path(sys.argv[1]).read_text(); tree=ast.parse(source)
pre=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_core_answer_pre')
core=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_core_answer'][-1]
web=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='_webchat_impl_inner')
no_source=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(getattr(k,'id','')=='_NO_SOURCE_LINE' for k in n.targets))


class _Capture(logging.Handler):
    def __init__(self, sink):
        logging.Handler.__init__(self)
        self.sink=sink
        self.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))

    def emit(self, record):
        self.sink.append(self.format(record))


def simulate(seconds_left, *, initial='DEAD', down='', use_turn_start=True, error=None):
    calls, faults, logs = [], [], []
    def leg(msg,hist,search,plan,file_text,file_name):
        calls.append(search)
        if search and error is not None and len(calls)==1: raise error
        return (initial if search and error is None else 'MODEL_DETOUR', [])
    no=lambda *a: None
    ns={k:no for k in '''_studio_ask_cheap _voice_ask_cheap _curated_fact _fact_live_answer
        _fx_answer _scan_answer _self_price_answer _services_answer _datetime_answer
        _islamic_answer _weather_answer _math_answer _capital_answer _hstat_ok
        _read_aloud_answer _image_studio_answer _audio_studio_answer _video_studio_answer
        _plan_answer _mem_turn_block _checkin_line _howto_ask _short_no_search
        _is_write_request _fake_listing_answer _srm_kind'''.split()}
    ns.update(_time=types.SimpleNamespace(time=lambda:1000.+40.-seconds_left),_TURN_SEARCH=40.,
       _SEARCH_DOWN={'why':down},_PERSONAL_ASK=re.compile(r'(?!)'),_FILE_MAKE_RE=re.compile(r'(?!)'),
       _NO_SRC_REFUSAL=re.compile(r'(?!)'),_CHAT_PLAN={},_TURN=contextvars.ContextVar('t',default=None),
       _NO_SOURCE_LINE=no_source,_LIVE_WRITER_OFF=False,_MODEL_LIMIT_MSG='model cap',_TOOL_LIMIT_MSG='tool cap',
       _TOOL_BUSY_MSG='tool busy',_core_answer_v1=leg,_mem_prompt=lambda m:m,
       _final_clean=lambda a,m,s:(a,s),_dead_answer=lambda a:a=='DEAD',
       _evt=lambda *a:'TEST',_guard_err=faults.append,logging=logging)
    exec(compile(ast.Module(body=[pre,core],type_ignores=[]),'served-answer-functions','exec'),ns)
    kwargs={'turn_started_at':1000.} if use_turn_start and any(a.arg=='turn_started_at' for a in core.args.args) else {}
    sink=_Capture(logs); log=logging.getLogger("omega.search")
    log.addHandler(sink); log.setLevel(logging.DEBUG)
    try:
        result=ns['_core_answer']('fixture question',want_search=True,**kwargs)
    finally:
        log.removeHandler(sink)
    return result,calls,faults,logs


def outcome(seconds_left, **kw):
    out, calls, faults, logs = simulate(seconds_left, **kw)
    return out, calls, faults

if '--baseline' in sys.argv:
    out,calls,faults=outcome(5.5)
    assert out==('MODEL_DETOUR',[]) and calls==[True,False] and '_core_answer:search_room' in faults, (out,calls,faults)
    print('BASELINE FAIL reproduced: 5.5s left, wrong model detour, search_room guard fault')
    sys.exit(0)

assert outcome(5.5)==((no_source,[]),[True],[])
assert outcome(6)==(('MODEL_DETOUR',[]),[True,False],[])
assert outcome(15,down='providers_unavailable')==((no_source,[]),[True],[])
assert outcome(5.5,initial='SUCCESS')==(('SUCCESS',[]),[True],[])
assert outcome(5.5,use_turn_start=False)==(('MODEL_DETOUR',[]),[True,False],[])
out,calls,faults,logs=simulate(5.5,error=OSError('fixture network'))
assert (out,calls,faults)==(('MODEL_DETOUR',[]),[True,True],['_core_answer:search_delegate'])
assert any('OSError' in l for l in logs), logs
out,calls,faults,logs=simulate(5.5,error=NameError('fixture bug'))
assert (out,calls,faults)==(('MODEL_DETOUR',[]),[True,True],['_core_answer:search_delegate']), (out,calls,faults)
assert any('NameError' in l and 'Traceback' in l and 'ERROR' in l for l in logs), logs
assert any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='_run_budgeted' and any(isinstance(a,ast.Name) and a.id=='_core_answer' for a in c.args) and isinstance(c.args[-1],ast.Name) and c.args[-1].id=='_req_t0' for c in ast.walk(web))
assert not any(isinstance(n,ast.Name) and n.id=='_req_t0' for n in ast.walk(pre))
# the room guard must sit in the else of the search try, not inside its except arm
_guard_lines=[n.lineno for n in ast.walk(pre) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='_evt' and len(n.args)>1 and isinstance(n.args[1],ast.Constant) and n.args[1].value=='SR009']
_handler_span=[(h.lineno,getattr(h,'end_lineno',h.lineno)) for t in ast.walk(pre) if isinstance(t,ast.Try) for h in t.handlers]
assert _guard_lines and not any(a<=_guard_lines[0]<=b for a,b in _handler_span), (_guard_lines,_handler_span)
print('PASS: 5.5s dead search -> honest no-source without a model detour; boundary, success, legacy caller, crash policy, NameError visibility, call plumbing and guard placement pass (10 checks)')
