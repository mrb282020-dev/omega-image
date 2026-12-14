"""3.5.335: the free pool leg streams too, and the store can be inspected on the live host.

Measured on 3.5.333 (live, 14 Dec): /api/webchat/stream answered 200 text/event-stream and sent
keep-alives, but the answer arrived as one final event at 6.75s with no chunk events, because
that turn was answered by the free pool leg (_pool_call), which was still a whole-answer call.

What this patch does:
  1. _pool_call streams when this turn has a live sink: the same body with "stream": true, the
     same deadline and the same fallback - a stream that fails or returns nothing falls through
     to the whole-answer call exactly as before;
  2. GET /selftest/memstore (owner or probe key) reports, on the live host: whether omega_kv is
     writable and readable right now, and how many turns the conversation store holds for a
     given sid - the two facts needed to tell "the store is failing here" apart from "fix1 is not
     in this build".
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


# 1) the pool leg streams -------------------------------------------------------------------
s = swap(
    '    req = urllib.request.Request(url, data=body, headers=_hdrs)\n'
    '    try:\n'
    '        with urllib.request.urlopen(req, timeout=timeout) as r:\n',
    '    # 3.5.335: the pool is the leg that answers when Gemini is dry, so a turn that fell\n'
    '    # through to it arrived whole while the page waited. Same body, "stream": true, same\n'
    '    # deadline; anything that goes wrong falls through to the whole-answer call below.\n'
    '    if not _cf:\n'
    '        try:\n'
    '            _sink = _stream_sink()\n'
    '        except Exception:  # noqa: BLE001 - no sink is the old call\n'
    '            _sink = None\n'
    '        if _sink is not None and not _sink.get("used"):\n'
    '            _sink["used"] = True\n'
    '            try:\n'
    '                _sbody = json.loads(body.decode("utf-8"))\n'
    '                _sbody["stream"] = True\n'
    '                _shdr = dict(_hdrs)\n'
    '                _shdr["Accept"] = "text/event-stream"\n'
    '                _sreq = urllib.request.Request(\n'
    '                    url, data=json.dumps(_sbody).encode("utf-8"), headers=_shdr)\n'
    '                _out = []\n'
    '                with urllib.request.urlopen(_sreq, timeout=timeout) as _sr:\n'
    '                    for _raw in _sr:\n'
    '                        try:\n'
    '                            _line = _raw.decode("utf-8", "replace").strip()\n'
    '                        except Exception:  # noqa: BLE001\n'
    '                            continue\n'
    '                        if not _line.startswith("data:"):\n'
    '                            continue\n'
    '                        _pay = _line[5:].strip()\n'
    '                        if not _pay or _pay == "[DONE]":\n'
    '                            continue\n'
    '                        try:\n'
    '                            _d = json.loads(_pay)\n'
    '                        except Exception:  # noqa: BLE001\n'
    '                            continue\n'
    '                        _t = str((((_d.get("choices") or [{}])[0].get("delta") or {})\n'
    '                                  .get("content")) or "")\n'
    '                        if _t:\n'
    '                            _out.append(_t)\n'
    '                            _sink_push(_sink, _t)\n'
    '                _txt = "".join(_out)\n'
    '                if str(_txt or "").strip():\n'
    '                    logging.getLogger("omega.pool").info(\n'
    '                        "pool %s streamed %d chars", model, len(_txt))\n'
    '                    return _txt\n'
    '            except Exception as exc:  # noqa: BLE001 - the whole-answer call below still runs\n'
    '                logging.getLogger("omega.pool").warning(\n'
    '                    "pool %s stream failed: %r", model, exc)\n'
    '    req = urllib.request.Request(url, data=body, headers=_hdrs)\n'
    '    try:\n'
    '        with urllib.request.urlopen(req, timeout=timeout) as r:\n',
    "pool-stream")

# 2) the store, inspected on the host --------------------------------------------------------
s = swap(
    '@app.get("/selftest/memory")',
    '@app.get("/selftest/memstore")\n'
    'async def _selftest_memstore(request: Request):\n'
    '    """3.5.335: is the conversation store writable and readable on THIS host, right now?\n'
    '\n'
    '    Answers the one question the 14 Dec report could not: a memory miss is either the store\n'
    '    failing here or a build without the store change. Owner session or probe key only.\n'
    '    """\n'
    '    try:\n'
    '        if not (_owner_ok(request) or _probe_ok(request)):\n'
    '            return JSONResponse({"error": "login_required", "login": "/login"},\n'
    '                                status_code=401)\n'
    '        sid = str(request.query_params.get("sid") or "")[:120]\n'
    '        sess = _read_session(request) or {}\n'
    '        sub = str(sess.get("sub") or "")\n'
    '        out = {"version": VERSION, "sid": sid, "has_session": bool(sub)}\n'
    '        key = "memprobe:%d" % int(_time.time())\n'
    '        try:\n'
    '            out["kv_write"] = bool(_kv_set(key, "1"))\n'
    '        except Exception as exc:  # noqa: BLE001\n'
    '            out["kv_write"] = False\n'
    '            out["kv_write_err"] = _redact(repr(exc))[:160]\n'
    '        try:\n'
    '            out["kv_read"] = str(_kv_get(key) or "")\n'
    '        except Exception as exc:  # noqa: BLE001\n'
    '            out["kv_read"] = ""\n'
    '            out["kv_read_err"] = _redact(repr(exc))[:160]\n'
    '        ident = sub\n'
    '        if not ident:\n'
    '            ident = "v:" + str(request.cookies.get(_ANON_COOKIE) or "").strip()[:120]\n'
    '        try:\n'
    '            turns = _hist_load(ident, sid)\n'
    '            out["turns"] = len(turns)\n'
    '            out["has_name"] = any("اسمي" in str(t.get("text") or "") for t in turns)\n'
    '            out["store_key"] = _hist_key(ident, sid)\n'
    '        except Exception as exc:  # noqa: BLE001\n'
    '            out["turns"] = -1\n'
    '            out["hist_err"] = _redact(repr(exc))[:160]\n'
    '        return out\n'
    '    except Exception as exc:  # noqa: BLE001\n'
    '        return JSONResponse({"error": _redact(repr(exc))[:160]}, status_code=500)\n'
    '\n'
    '\n'
    '@app.get("/selftest/memory")',
    "memstore-route")

# 3) version ---------------------------------------------------------------------------------
s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.335"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.335 (pool streaming + store check)")
