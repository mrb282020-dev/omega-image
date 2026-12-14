"""3.5.331: the answer streams while the model writes it.

Measured on 3.5.324 (audit, 14 Dec): the reply arrived whole after generation finished and the
page then typed it out itself, so the first character waited 2 to 20 seconds and the typing was
a picture, not progress.

What this patch does:
  - the answer legs ask the provider for a stream and push each token to the request as it
    arrives (Gemini SSE first, Groq SSE second, the existing whole-answer chain after both);
  - a new POST /api/webchat/stream returns text/event-stream: "chunk" events as the text
    arrives, then one "final" event with the same object /api/webchat returns;
  - /api/webchat is untouched and remains the fallback, so a client that cannot stream, a
    proxy that buffers, or a provider that refuses to stream all end in the same answer;
  - the guards still own the final text: they run on the whole answer exactly as before, and
    the client replaces the streamed text with that final answer when it arrives.
"""
import os
import re
import re as _re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit("anchor %s matched %d times, expected %d" % (tag, n, count))
    return s.replace(old, new)


# 1) the per-request sink -----------------------------------------------------------------
s = swap(
    '_TURN = _ctxvars.ContextVar("omega_turn", default=None)',
    '_TURN = _ctxvars.ContextVar("omega_turn", default=None)\n'
    '# 3.5.331: the request that asked for a stream. The answer legs run in worker threads, so\n'
    '# the sink travels to them on _TL (see _budgeted_call); this is how it enters the turn.\n'
    '_STREAM_CTX = _ctxvars.ContextVar("omega_stream", default=None)\n'
    '\n'
    '\n'
    'def _stream_sink():\n'
    '    """The live stream for this request, or None. Never an error: no stream is no stream."""\n'
    '    try:\n'
    '        _s = getattr(_TL, "stream", None)\n'
    '    except Exception:  # noqa: BLE001\n'
    '        _s = None\n'
    '    if _s is None:\n'
    '        try:\n'
    '            _s = _STREAM_CTX.get()\n'
    '        except Exception:  # noqa: BLE001\n'
    '            _s = None\n'
    '    if not isinstance(_s, dict) or _s.get("q") is None:\n'
    '        return None\n'
    '    return _s\n'
    '\n'
    '\n'
    'def _sink_push(sink, text) -> None:\n'
    '    """One token to the waiting request. Called from a worker thread."""\n'
    '    try:\n'
    '        _q = (sink or {}).get("q")\n'
    '        _loop = (sink or {}).get("loop")\n'
    '        if _q is None or _loop is None or not text:\n'
    '            return\n'
    '        _loop.call_soon_threadsafe(_q.put_nowait, {"t": "chunk", "d": str(text)})\n'
    '    except Exception:  # noqa: BLE001 - a token that cannot be sent never fails the answer\n'
    '        pass',
    "stream-ctx")

# 2) the provider streaming calls ---------------------------------------------------------
s = swap(
    'def _gemini_answer_raw(system: str, prompt: str, timeout: float = 20.0, max_tokens: int = 400,\n'
    '                       wall: float = 0.0) -> str:',
    'def _gemini_stream_call(model, key, system, prompt, timeout, max_tokens, sink) -> str:\n'
    '    """3.5.331: the same call as _gemini_answer_raw, answered token by token.\n'
    '\n'
    '    Returns the whole text it managed to stream. Empty means nothing usable arrived and the\n'
    '    caller falls back to the ordinary chain, so a provider without streaming is not an outage.\n'
    '    """\n'
    '    url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:streamGenerateContent"\n'
    '           "?alt=sse" % urllib.parse.quote(str(model)))\n'
    '    body = json.dumps({\n'
    '        "systemInstruction": {"parts": [{"text": system}]},\n'
    '        "contents": [{"role": "user", "parts": [{"text": prompt}]}],\n'
    '        "generationConfig": {"temperature": _ans_temp(), "maxOutputTokens": max_tokens},\n'
    '    }).encode("utf-8")\n'
    '    req = urllib.request.Request(url, data=body, headers={\n'
    '        "Content-Type": "application/json", "x-goog-api-key": str(key),\n'
    '        "Accept": "text/event-stream"})\n'
    '    out = []\n'
    '    try:\n'
    '        with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:\n'
    '            for raw in r:\n'
    '                try:\n'
    '                    line = raw.decode("utf-8", "replace").strip()\n'
    '                except Exception:  # noqa: BLE001\n'
    '                    continue\n'
    '                if not line.startswith("data:"):\n'
    '                    continue\n'
    '                payload = line[5:].strip()\n'
    '                if not payload or payload == "[DONE]":\n'
    '                    continue\n'
    '                try:\n'
    '                    d = json.loads(payload)\n'
    '                except Exception:  # noqa: BLE001\n'
    '                    continue\n'
    '                for cand in (d.get("candidates") or [])[:1]:\n'
    '                    for part in ((cand.get("content") or {}).get("parts") or []):\n'
    '                        t = str(part.get("text") or "")\n'
    '                        if t:\n'
    '                            out.append(t)\n'
    '                            _sink_push(sink, t)\n'
    '    except Exception as exc:  # noqa: BLE001 - a cut stream keeps what arrived\n'
    '        logging.getLogger("omega.stream").warning("gemini stream cut: %r", exc)\n'
    '    return "".join(out)\n'
    '\n'
    '\n'
    'def _groq_stream_call(system, prompt, timeout, max_tokens, sink) -> str:\n'
    '    """3.5.331: the second provider, also streamed. First model that streams wins."""\n'
    '    if not _GROQ_KEY:\n'
    '        return ""\n'
    '    for model in _GROQ_MODELS:\n'
    '        body = json.dumps({\n'
    '            "model": model, "stream": True, "temperature": _ans_temp(),\n'
    '            "max_tokens": max_tokens, **_reasoning_low(model),\n'
    '            "messages": [{"role": "system", "content": system},\n'
    '                         {"role": "user", "content": prompt}],\n'
    '        }).encode("utf-8")\n'
    '        req = urllib.request.Request(\n'
    '            "https://api.groq.com/openai/v1/chat/completions", data=body,\n'
    '            headers={"Content-Type": "application/json",\n'
    '                     "Authorization": "Bearer " + _GROQ_KEY,\n'
    '                     "Accept": "text/event-stream",\n'
    '                     "User-Agent": "OmegaAI/3.5 (+https://omega-ai-z5fx.onrender.com)"})\n'
    '        out = []\n'
    '        try:\n'
    '            with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:\n'
    '                for raw in r:\n'
    '                    line = raw.decode("utf-8", "replace").strip()\n'
    '                    if not line.startswith("data:"):\n'
    '                        continue\n'
    '                    payload = line[5:].strip()\n'
    '                    if not payload or payload == "[DONE]":\n'
    '                        continue\n'
    '                    try:\n'
    '                        d = json.loads(payload)\n'
    '                    except Exception:  # noqa: BLE001\n'
    '                        continue\n'
    '                    t = str(((d.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")\n'
    '                    if t:\n'
    '                        out.append(t)\n'
    '                        _sink_push(sink, t)\n'
    '            if out:\n'
    '                return "".join(out)\n'
    '        except Exception as exc:  # noqa: BLE001 - next model, then the whole-answer chain\n'
    '            logging.getLogger("omega.stream").warning("groq stream %s cut: %r", model, exc)\n'
    '            if out:\n'
    '                return "".join(out)\n'
    '            continue\n'
    '    return ""\n'
    '\n'
    '\n'
    'def _gemini_answer_raw(system: str, prompt: str, timeout: float = 20.0, max_tokens: int = 400,\n'
    '                       wall: float = 0.0) -> str:',
    "stream-providers")

# 3) the first answer leg asks for a stream ------------------------------------------------
s = swap(
    '    log = logging.getLogger("omega.search")\n'
    '    _keys = _gkeys()\n',
    '    log = logging.getLogger("omega.search")\n'
    '    _keys = _gkeys()\n'
    '    # 3.5.331: one streaming attempt before the ordinary chain. It is the same model call,\n'
    '    # the same key order and the same charge; only the delivery differs. A refusal, a dry key\n'
    '    # or a provider that ignores streamGenerateContent falls straight through to the chain.\n'
    '    _sink = _stream_sink()\n'
    '    if _sink is not None and not _sink.get("used"):\n'
    '        _sink["used"] = True\n'
    '        try:\n'
    '            for _sm in list(_gemini_models_now())[:3]:\n'
    '                if any(_d in _sm for _d in _GEMINI_NEVER):\n'
    '                    continue\n'
    '                _sent = False\n'
    '                for _sk in _keys:\n'
    '                    if not _gemini_usable(_sm, _sk):\n'
    '                        continue\n'
    '                    _sent = True\n'
    '                    _st = _gemini_stream_call(_sm, _sk, system, prompt,\n'
    '                                              min(float(timeout), 12.0), max_tokens, _sink)\n'
    '                    if str(_st or "").strip():\n'
    '                        log.info("gemini streamed model=%s chars=%d", _sm, len(_st))\n'
    '                        return _st\n'
    '                    break\n'
    '                if _sent:\n'
    '                    break\n'
    '        except Exception as exc:  # noqa: BLE001 - streaming is a fast path, not a dependency\n'
    '            logging.getLogger("omega.stream").warning("gemini stream failed: %r", exc)\n',
    "gemini-stream-hook")

s = swap(
    '    if _PROV["groq_down_until"] > _time.time():\n'
    '        _PROV["skipped"] += 1\n'
    '        return ""\n'
    '    log = logging.getLogger("omega.llm")\n',
    '    if _PROV["groq_down_until"] > _time.time():\n'
    '        _PROV["skipped"] += 1\n'
    '        return ""\n'
    '    _sink = _stream_sink()\n'
    '    if _sink is not None and not _sink.get("used"):\n'
    '        _sink["used"] = True\n'
    '        try:\n'
    '            _gt = _groq_stream_call(system, prompt, min(float(timeout), 12.0), max_tokens, _sink)\n'
    '            if str(_gt or "").strip():\n'
    '                logging.getLogger("omega.stream").info("groq streamed chars=%d", len(_gt))\n'
    '                return _gt\n'
    '        except Exception as exc:  # noqa: BLE001 - the chain below still answers\n'
    '            logging.getLogger("omega.stream").warning("groq stream failed: %r", exc)\n'
    '    log = logging.getLogger("omega.llm")\n',
    "groq-stream-hook")

# 4) the turn carries the sink into the worker threads ------------------------------------
s = swap(
    '    _turn = {}\n'
    '    _CHAT_INFLIGHT["n"] += 1\n',
    '    _turn = {}\n'
    '    try:\n'
    '        _turn["stream"] = _stream_sink()\n'
    '    except Exception:  # noqa: BLE001 - a turn without a stream is the normal turn\n'
    '        _turn["stream"] = None\n'
    '    _CHAT_INFLIGHT["n"] += 1\n',
    "turn-stream")

def _add_budgeted_arg(src, pre_lines, arg, tag):
    """Append `arg` to the _budgeted_call(...) call, and compute it in the event loop.

    The value has to be read before the worker starts: a worker thread does not inherit the
    turn context, which is exactly why _budgeted_call takes these as arguments.
    """
    lines = src.split("\n")
    hit = None
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("_r = _budgeted_call(budget, fn, args"):
            hit = i
            break
    if hit is None:
        raise SystemExit("budgeted call site not found: " + tag)
    depth, j = 0, hit
    while j < len(lines):
        depth += lines[j].count("(") - lines[j].count(")")
        if depth <= 0:
            break
        j += 1
    if tag + "=" in "".join(lines[hit:j + 1]):
        raise SystemExit("budgeted call already carries " + tag)
    last = lines[j]
    k = last.rstrip().rfind(")")
    head = last[:k].rstrip()
    if not head.endswith(","):
        head += ","
    lines[j] = head + " " + arg + ")" + last[k + 1:]
    for i, ln in enumerate(lines):
        if ln.strip() == "_holder = []":
            indent = ln[:len(ln) - len(ln.lstrip())]
            lines[i:i] = [indent + p for p in pre_lines]
            return "\n".join(lines)
    raise SystemExit("_holder anchor not found: " + tag)


_m = _re.search(r"(def _budgeted_call\([^)]*?)\):", s, _re.S)
if not _m:
    raise SystemExit("budgeted-stream-sig anchor not found")
s = s[:_m.start()] + _m.group(1) + ", stream=None):" + s[_m.end():]

s = swap(
    '    _TL.instr = instr\n',
    '    _TL.instr = instr\n'
    '    _TL.stream = stream\n',
    "budgeted-stream-set")

s = swap(
    '    finally:\n'
    '        _TL.dl = None\n',
    '    finally:\n'
    '        _TL.dl = None\n'
    '        _TL.stream = None\n',
    "budgeted-stream-clear")

s = _add_budgeted_arg(s, ["_sk = None",
                          "try:",
                          "    _sk = (_TURN.get() or {}).get(\"stream\")",
                          "except Exception:  # noqa: BLE001 - no stream is the normal turn",
                          "    _sk = None"], "stream=_sk", "stream")

# 5) the endpoint -------------------------------------------------------------------------
s = swap(
    '@app.post("/api/webchat")\nasync def webchat(request: Request):',
    '@app.post("/api/webchat/stream")\n'
    'async def webchat_stream(request: Request):\n'
    '    """3.5.331: the same turn as /api/webchat, delivered while it is being written.\n'
    '\n'
    '    Events: "chunk" as the model produces text, then one "final" carrying exactly what\n'
    '    /api/webchat returns (answer, sources, job, deleted, error). A turn the guards answer\n'
    '    without a model call simply sends its one final event, so every path still works.\n'
    '    """\n'
    '    from starlette.responses import StreamingResponse  # noqa: PLC0415\n'
    '    try:\n'
    '        _b = await request.json()\n'
    '    except Exception:\n'
    '        return JSONResponse({"error": "الطلب مش مظبوط. ابعت رسالة نصية عادية."}, status_code=400)\n'
    '    if not isinstance(_b, dict):\n'
    '        return JSONResponse({"error": "الطلب مش مظبوط. ابعت رسالة نصية عادية."}, status_code=400)\n'
    '    _loop = _asyncio.get_running_loop()\n'
    '    _q = _asyncio.Queue()\n'
    '    _sink = {"q": _q, "loop": _loop, "used": False}\n'
    '\n'
    '    async def _run_turn():\n'
    '        _tok = _STREAM_CTX.set(_sink)\n'
    '        try:\n'
    '            return await webchat(request)\n'
    '        finally:\n'
    '            _STREAM_CTX.reset(_tok)\n'
    '\n'
    '    _task = _asyncio.create_task(_run_turn())\n'
    '\n'
    '    async def _events():\n'
    '        yield ": omega\\n\\n"\n'
    '        while True:\n'
    '            if _task.done() and _q.empty():\n'
    '                break\n'
    '            try:\n'
    '                _it = await _asyncio.wait_for(_q.get(), timeout=0.2)\n'
    '            except _asyncio.TimeoutError:\n'
    '                if _task.done():\n'
    '                    break\n'
    '                yield ": keep\\n\\n"\n'
    '                continue\n'
    '            yield "data: " + json.dumps(_it, ensure_ascii=False) + "\\n\\n"\n'
    '        try:\n'
    '            _res = await _task\n'
    '        except Exception as exc:  # noqa: BLE001 - the page gets a line, not a broken stream\n'
    '            logging.getLogger("omega.stream").warning("stream turn raised: %r", exc)\n'
    '            _res = {"answer": "حصلت مشكلة عندي في الرد على السؤال ده. ابعتها تاني بعد شوية.",\n'
    '                    "error": "internal"}\n'
    '        if isinstance(_res, JSONResponse):\n'
    '            try:\n'
    '                _pl = json.loads(bytes(_res.body).decode("utf-8", "replace"))\n'
    '            except Exception:  # noqa: BLE001\n'
    '                _pl = {"error": "حصلت مشكلة عندي. جرّب تاني."}\n'
    '            if not isinstance(_pl, dict):\n'
    '                _pl = {"error": "حصلت مشكلة عندي. جرّب تاني."}\n'
    '            _pl["t"] = "error"\n'
    '            _pl["status"] = int(_res.status_code)\n'
    '            yield "data: " + json.dumps(_pl, ensure_ascii=False) + "\\n\\n"\n'
    '        elif isinstance(_res, dict):\n'
    '            _out = dict(_res)\n'
    '            _out["t"] = "final"\n'
    '            yield "data: " + json.dumps(_out, ensure_ascii=False, default=str) + "\\n\\n"\n'
    '        else:\n'
    '            yield ("data: " + json.dumps({"t": "error", "status": 500,\n'
    '                                          "error": "حصلت مشكلة عندي. جرّب تاني."},\n'
    '                                         ensure_ascii=False) + "\\n\\n")\n'
    '\n'
    '    return StreamingResponse(_events(), media_type="text/event-stream",\n'
    '                             headers={"Cache-Control": "no-cache",\n'
    '                                      "X-Accel-Buffering": "no",\n'
    '                                      "Connection": "keep-alive"})\n'
    '\n'
    '\n'
    '@app.post("/api/webchat")\nasync def webchat(request: Request):',
    "stream-endpoint")

# 6) the page reads the stream --------------------------------------------------------------
s = swap(
    '  async function ask(text){',
    '  /* 3.5.331: the answer arrives as the model writes it. Before this the page fetched the\n'
    '     whole reply and typed it out afterwards, so the first character waited for the last\n'
    '     token. The final event still carries the guarded answer, and the bubble is set to it,\n'
    '     so what the guards decided is what stays on screen. */\n'
    '  function omegaAsk(opts, pending){\n'
    '    return new Promise(function(resolve){\n'
    '      var done=false, finish=function(v){ if(!done){ done=true; resolve(v); } };\n'
    '      var post=function(){\n'
    '        fetch(\'/api/webchat\', opts).then(function(r){\n'
    '          return r.json().catch(function(){ return {}; }).then(function(d){\n'
    '            finish({ok: !!(r && r.ok), status: (r && r.status) || 0, data: d || {}, streamed: false});\n'
    '          });\n'
    '        }).catch(function(){ finish({ok: false, status: 0, data: {}, streamed: false}); });\n'
    '      };\n'
    '      try{\n'
    '        fetch(\'/api/webchat/stream\', opts).then(function(r){\n'
    '          if(!r || !r.ok || !r.body || !r.body.getReader){ post(); return; }\n'
    '          var rd=r.body.getReader(), dec=new TextDecoder(), buf="", acc="", got=false, fin=null;\n'
    '          var paint=function(){\n'
    '            try{ pending.innerHTML = md(acc); thread.scrollTop = thread.scrollHeight; }catch(e){}\n'
    '          };\n'
    '          var settle=function(){\n'
    '            if(fin && fin.t === \'final\'){ finish({ok:true, status:200, data:fin, streamed:got}); return true; }\n'
    '            if(fin && fin.t === \'error\'){ finish({ok:false, status:fin.status||429, data:fin, streamed:got}); return true; }\n'
    '            return false;\n'
    '          };\n'
    '          var pump=function(){\n'
    '            rd.read().then(function(part){\n'
    '              if(part.done){ if(!settle()){ post(); } return; }\n'
    '              buf += dec.decode(part.value, {stream:true});\n'
    '              var idx;\n'
    '              while((idx = buf.indexOf("\\n\\n")) >= 0){\n'
    '                var ev=buf.slice(0,idx); buf=buf.slice(idx+2);\n'
    '                var line=null;\n'
    '                ev.split("\\n").forEach(function(l){ if(!line && l.indexOf("data:")===0){ line=l.slice(5).trim(); } });\n'
    '                if(!line){ continue; }\n'
    '                var o=null; try{ o=JSON.parse(line); }catch(e){ o=null; }\n'
    '                if(!o){ continue; }\n'
    '                if(o.t === \'chunk\' && typeof o.d === \'string\'){ got=true; acc += o.d; paint(); }\n'
    '                else if(o.t === \'final\' || o.t === \'error\'){ fin=o; }\n'
    '              }\n'
    '              pump();\n'
    '            }).catch(function(){ if(!settle()){ post(); } });\n'
    '          };\n'
    '          pump();\n'
    '        }).catch(function(){ post(); });\n'
    '      }catch(e){ post(); }\n'
    '    });\n'
    '  }\n'
    '\n'
    '  async function ask(text){',
    "client-helper")

s = swap(
    '      var r = null;\n'
    '      try{ r = await fetch(\'/api/webchat\', _opts); }catch(_e1){ r = null; }\n'
    '      if(!r || !r.ok){\n'
    '        // 3.4.132: a dropped connection or a deploy restart is not the client\'s problem.\n'
    '        // One automatic retry, silently, before any message is shown.\n'
    '        await new Promise(function(res){ setTimeout(res, 900); });\n'
    '        try{ r = await fetch(\'/api/webchat\', _opts); }catch(_e2){ r = null; }\n'
    '      }\n'
    '      var data = r ? await r.json().catch(function(){ return {}; }) : {};\n',
    '      // 3.5.331: stream first, whole answer second. A dropped connection or a deploy\n'
    '      // restart still gets one silent retry before the visitor sees anything.\n'
    '      var _sr = await omegaAsk(_opts, pending);\n'
    '      if(!_sr || !_sr.ok){\n'
    '        await new Promise(function(res){ setTimeout(res, 900); });\n'
    '        _sr = await omegaAsk(_opts, pending);\n'
    '      }\n'
    '      var r = (_sr && _sr.ok) ? {ok:true} : null;\n'
    '      var data = (_sr && _sr.data) ? _sr.data : {};\n',
    "client-call")

s = swap(
    '        typeInto(pending, data.answer, function(){\n'
    '          if(data.sources && data.sources.length){\n'
    '            var box=document.createElement(\'div\'); box.className=\'srcs\';\n'
    '            data.sources.forEach(function(src,i){ var a=document.createElement(\'a\');\n'
    '              a.href=src.url; a.target=\'_blank\'; a.rel=\'noopener noreferrer\';\n'
    '              a.textContent=\'[\'+(i+1)+\'] \'+src.title; box.appendChild(a); });\n'
    '            pending.appendChild(box);\n'
    '          }\n'
    '        });\n',
    '        var _paint = function(){\n'
    '          if(data.sources && data.sources.length){\n'
    '            var box=document.createElement(\'div\'); box.className=\'srcs\';\n'
    '            data.sources.forEach(function(src,i){ var a=document.createElement(\'a\');\n'
    '              a.href=src.url; a.target=\'_blank\'; a.rel=\'noopener noreferrer\';\n'
    '              a.textContent=\'[\'+(i+1)+\'] \'+src.title; box.appendChild(a); });\n'
    '            pending.appendChild(box);\n'
    '          }\n'
    '        };\n'
    '        if(_sr && _sr.streamed){\n'
    '          pending.innerHTML = md(data.answer); _paint();\n'
    '          thread.scrollTop = thread.scrollHeight;\n'
    '        } else {\n'
    '          typeInto(pending, data.answer, _paint);\n'
    '        }\n',
    "client-final")

# 6a) the provider layer streams too ----------------------------------------------------------
s = swap(
    '    _TL.instr = instr\n',
    '    _TL.instr = instr\n'
    '    try:\n'
    '        from . import providers as _pv2\n'
    '        _pv2.CONV.sink = stream\n'
    '    except Exception:  # noqa: BLE001 - no hook is the whole-answer call\n'
    '        pass\n',
    "providers-sink-set")

s = swap(
    '    finally:\n'
    '        _TL.dl = None\n',
    '    finally:\n'
    '        _TL.dl = None\n'
    '        try:\n'
    '            from . import providers as _pv3\n'
    '            _pv3.CONV.sink = None\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n',
    "providers-sink-clear")

_pp = os.environ.get("OMEGA_PROVIDERS", "/app/omega/providers.py")
_ps = open(_pp, encoding="utf-8").read()


def pswap(old, new, tag, count=1):
    n = _ps.count(old)
    if n != count:
        raise SystemExit("providers anchor %s matched %d times, expected %d" % (tag, n, count))
    return _ps.replace(old, new)


_ps = pswap(
    'def _conv_turns(limit: int = 16) -> list:\n',
    'def _sink_take():\n'
    '    """3.5.331: this turn\'s live stream, if it has one and nobody has used it yet."""\n'
    '    try:\n'
    '        sink = getattr(CONV, "sink", None)\n'
    '    except Exception:  # noqa: BLE001\n'
    '        return None\n'
    '    if not isinstance(sink, dict) or sink.get("q") is None or sink.get("used"):\n'
    '        return None\n'
    '    sink["used"] = True\n'
    '    return sink\n'
    '\n'
    '\n'
    'def _sink_push(sink, text) -> None:\n'
    '    try:\n'
    '        sink["loop"].call_soon_threadsafe(sink["q"].put_nowait, {"t": "chunk", "d": str(text)})\n'
    '    except Exception:  # noqa: BLE001 - a token that cannot be sent never fails the answer\n'
    '        pass\n'
    '\n'
    '\n'
    'def _stream_sse(url: str, payload: dict, headers: dict, timeout: int, sink) -> str:\n'
    '    """3.5.331: one streamed call, both wire shapes. Returns everything that arrived."""\n'
    '    hdrs = dict(headers or {})\n'
    '    hdrs["Accept"] = "text/event-stream"\n'
    '    hdrs["Content-Type"] = "application/json"\n'
    '    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=hdrs)\n'
    '    out = []\n'
    '    with urllib.request.urlopen(req, timeout=timeout) as r:\n'
    '        for raw in r:\n'
    '            try:\n'
    '                line = raw.decode("utf-8", "replace").strip()\n'
    '            except Exception:  # noqa: BLE001\n'
    '                continue\n'
    '            if not line.startswith("data:"):\n'
    '                continue\n'
    '            pay = line[5:].strip()\n'
    '            if not pay or pay == "[DONE]":\n'
    '                continue\n'
    '            try:\n'
    '                d = json.loads(pay)\n'
    '            except Exception:  # noqa: BLE001\n'
    '                continue\n'
    '            t = ""\n'
    '            try:\n'
    '                t = str(((d.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")\n'
    '            except Exception:  # noqa: BLE001\n'
    '                t = ""\n'
    '            if not t:\n'
    '                try:\n'
    '                    for cand in (d.get("candidates") or [])[:1]:\n'
    '                        for part in ((cand.get("content") or {}).get("parts") or []):\n'
    '                            t += str(part.get("text") or "")\n'
    '                except Exception:  # noqa: BLE001\n'
    '                    t = ""\n'
    '            if t:\n'
    '                out.append(t)\n'
    '                _sink_push(sink, t)\n'
    '    return "".join(out)\n'
    '\n'
    '\n'
    'def _conv_turns(limit: int = 16) -> list:\n',
    "stream-helpers")

_ps = pswap(
    '    def generate(self, system: str, transcript: str) -> str:\n'
    '        try:\n'
    '            data = _post_json(self._url,\n',
    '    def generate(self, system: str, transcript: str) -> str:\n'
    '        _sink = _sink_take()\n'
    '        if _sink is not None:\n'
    '            try:\n'
    '                _txt = _stream_sse(self._url,\n'
    '                                   {"model": self._model,\n'
    '                                    "messages": _messages(system, transcript),\n'
    '                                    "temperature": 0.7, "max_tokens": 2048, "stream": True},\n'
    '                                   {"Authorization": "Bearer " + self._key}, 30, _sink)\n'
    '                if str(_txt or "").strip():\n'
    '                    log.info("%s streamed %d chars", self.name, len(_txt))\n'
    '                    return _txt\n'
    '            except Exception as exc:  # noqa: BLE001 - the whole-answer call below still runs\n'
    '                log.warning("%s stream failed: %s", self.name, str(exc)[:160])\n'
    '        try:\n'
    '            data = _post_json(self._url,\n',
    "openai-stream")

_ps = pswap(
    '        for model in self._models:\n'
    '            for i, key in enumerate(self._keys):\n'
    '                url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"\n'
    '                       % model)\n',
    '        _sink = _sink_take()\n'
    '        if _sink is not None:\n'
    '            _sbody = {"systemInstruction": {"parts": [{"text": system}]},\n'
    '                      "contents": _gemini_contents(transcript),\n'
    '                      "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}}\n'
    '            for model in self._models:\n'
    '                for i, key in enumerate(self._keys):\n'
    '                    _surl = ("https://generativelanguage.googleapis.com/v1beta/models/"\n'
    '                             "%s:streamGenerateContent?alt=sse" % model)\n'
    '                    try:\n'
    '                        _txt = _stream_sse(_surl, _sbody, {"x-goog-api-key": key}, 30, _sink)\n'
    '                        if str(_txt or "").strip():\n'
    '                            log.info("gemini-pool streamed key%d %s", i + 1, model)\n'
    '                            return _txt\n'
    '                    except Exception as exc:  # noqa: BLE001 - next key, then the plain call\n'
    '                        errs.append("key%d %s stream %s" % (i + 1, model, str(exc)[:60]))\n'
    '        for model in self._models:\n'
    '            for i, key in enumerate(self._keys):\n'
    '                url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"\n'
    '                       % model)\n',
    "gemini-stream")

open(_pp, "w", encoding="utf-8").write(_ps)
print("patched:", _pp, "3.5.331 (streaming)")

# 6b) the new path is the same door as the chat: public, rate-limited, probe-friendly --------
s = swap(
    '                 "/", "/chat", "/api/webchat",\n',
    '                 "/", "/chat", "/api/webchat", "/api/webchat/stream",\n',
    "public-path")

s = swap(
    '    ("/api/webchat", 40, 3600.0),\n',
    '    ("/api/webchat", 40, 3600.0),\n'
    '    ("/api/webchat/stream", 40, 3600.0),\n',
    "rate-limit")

s = swap(
    '                    and (str(request.url.path or "") in ("/api/webchat", "/api/codelab/build",\n',
    '                    and (str(request.url.path or "") in ("/api/webchat", "/api/webchat/stream",\n'
    '                                                         "/api/codelab/build",\n',
    "probe-path")

# 7) version ------------------------------------------------------------------------------
s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.331"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.331 (streaming)")
