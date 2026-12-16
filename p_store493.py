#!/usr/bin/env python3
"""3.5.493: a torn stream never reaches a customer, and every answer says which build gave it.

Three defects, one shape - a leg that returns whatever text arrived:
  * _gemini_stream_call, _groq_stream_call and the pool's stream block all return "".join(out)
    without ever asking the provider whether it finished. A stream cut by the token cap or by
    the deadline therefore becomes the answer, mid-word. Reproduced live on 3.5.492 with
    «يا عم أنا تايه في الدنيا دي، عايز أشتغل أونلاين في البيت، أعمل إيه؟» - both runs ended
    inside a word.
  * The client already painted the chunks, so cleaning the stored body fixes the log and
    leaves the half sentence on screen. The stream now sends a "replace" event carrying the
    final answer, and the page repaints from it.
  * /api/webchat/stream carries the build and the instance in its first event, so a measurement
    can say which container answered instead of guessing from two /health reads.
"""
import hashlib
import sys

BASE_MD5 = "d386c50efcb00e90ac6008a65d6ed281"  # served 3.5.492
FROM_VERSION = 'VERSION = "3.5.492"'
TO_VERSION = 'VERSION = "3.5.493"'

HELPER = '''def _stream_body(txt, finish, provider):
    """3.5.493 (Main 13:22): a stream that did not end on a terminal finish is torn.

    The provider says when it stopped. finish_reason "length" (or Gemini's MAX_TOKENS) means it
    ran out of room; no finish at all means the stream was cut - the deadline, the socket, or a
    client that went away. Either way the last words are torn, so the body goes through
    _clean_cut, and an empty result means this leg has nothing usable: the caller falls through
    to the whole-answer chain instead of sending a prefix.
    """
    t = str(txt or "")
    f = str(finish or "").strip().lower()
    if f in ("stop", "done", "end_turn", "complete", "finished", "stop_sequence"):
        return t
    capped = ("length" in f) or ("max_token" in f) or ("max_token" in f.replace("s", ""))
    if not capped and f:
        return t
    why = "token cap" if capped else "no terminal finish"
    cut = _clean_cut(t)
    try:
        logging.getLogger("omega.stream").info(
            "stream torn provider=%s reason=%s chars=%d kept=%d", provider, why, len(t), len(cut))
    except Exception:  # noqa: BLE001 - a log line never costs an answer
        pass
    return cut


def _build_tag():
    """3.5.493 (Main 13:26): the build and the container that answered this request."""
    try:
        _inst = "%s/%s" % (os.environ.get("HOSTNAME") or "?", os.getpid())
        try:
            _inst += "/%d" % int(_BOOT_T0.get("at") or 0)
        except Exception:  # noqa: BLE001 - a boot clock that is not set yet is still an id
            pass
        return "%s %s" % (VERSION, _inst)
    except Exception:  # noqa: BLE001
        return str(VERSION)


'''

# --- anchors -------------------------------------------------------------------------
A_HELPER = "def _pool_call(url, key, model, system, prompt, timeout, max_tokens, meta=None):"

A_GEM_INIT = """    out = []
    try:
        with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:
            for raw in r:
                try:
                    line = raw.decode("utf-8", "replace").strip()"""
A_GEM_INIT_NEW = """    out = []
    _fin_seen = [""]
    try:
        with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:
            for raw in r:
                try:
                    line = raw.decode("utf-8", "replace").strip()"""

A_GEM_FIN = """                for cand in (d.get("candidates") or [])[:1]:"""
A_GEM_FIN_NEW = """                _cfr = str((((d.get("candidates") or [{}])[0] or {}).get("finishReason")) or "")
                if _cfr:
                    _fin_seen[0] = _cfr
                for cand in (d.get("candidates") or [])[:1]:"""

A_GEM_RET = """    except Exception as exc:  # noqa: BLE001 - a cut stream keeps what arrived
        logging.getLogger("omega.stream").warning("gemini stream cut: %r", exc)
    return "".join(out)"""
A_GEM_RET_NEW = """    except Exception as exc:  # noqa: BLE001 - a cut stream is kept, and marked torn below
        logging.getLogger("omega.stream").warning("gemini stream cut: %r", exc)
    return _stream_body("".join(out), _fin_seen[0], "gemini")"""

A_GROQ_INIT = """        out = []
        try:
            with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:"""
A_GROQ_INIT_NEW = """        out = []
        _fin_seen = [""]
        try:
            with urllib.request.urlopen(req, timeout=_cap(timeout)) as r:"""

A_GROQ_FIN = """                    t = str(((d.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")"""
A_GROQ_FIN_NEW = """                    _gfr = str(((d.get("choices") or [{}])[0].get("finish_reason")) or "")
                    if _gfr:
                        _fin_seen[0] = _gfr
                    t = str(((d.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")"""

A_GROQ_RET = """            if out:
                return "".join(out)
        except Exception as exc:  # noqa: BLE001 - next model, then the whole-answer chain
            logging.getLogger("omega.stream").warning("groq stream %s cut: %r", model, exc)
            if out:
                return "".join(out)
            continue"""
A_GROQ_RET_NEW = """            if out:
                return _stream_body("".join(out), _fin_seen[0], "groq/" + str(model))
        except Exception as exc:  # noqa: BLE001 - next model, then the whole-answer chain
            logging.getLogger("omega.stream").warning("groq stream %s cut: %r", model, exc)
            if out:
                return _stream_body("".join(out), _fin_seen[0], "groq/" + str(model))
            continue"""

A_POOL_INIT = """                _out = []
                _raws = []"""
A_POOL_INIT_NEW = """                _out = []
                _raws = []
                _pfin = [""]"""

A_POOL_FIN = """                        _t = str((((_d.get("choices") or [{}])[0].get("delta") or {})"""
A_POOL_FIN_NEW = """                        _pfr = str((((_d.get("choices") or [{}])[0]).get("finish_reason")) or "")
                        if _pfr:
                            _pfin[0] = _pfr
                        _t = str((((_d.get("choices") or [{}])[0].get("delta") or {})"""

A_POOL_TXT = """                _txt = "".join(_out)"""
A_POOL_TXT_NEW = """                _txt = _stream_body("".join(_out), _pfin[0], "pool/" + str(model))"""

A_JS = """                if(o.t === 'chunk' && typeof o.d === 'string'){ got=true; acc += o.d; paint(); }"""
A_JS_NEW = """                if(o.t === 'chunk' && typeof o.d === 'string'){ got=true; acc += o.d; paint(); }
                else if(o.t === 'replace' && typeof o.text === 'string'){ got=true; acc = o.text; paint(); }"""

A_EVENTS_OPEN = """        yield "data: " + json.dumps({"t": "stage", "n": "open", "ms": 0}) + "\\n\\n"
        while True:"""
A_EVENTS_OPEN_NEW = """        yield "data: " + json.dumps({"t": "stage", "n": "open", "ms": 0,
                                     "build": _build_tag()}, ensure_ascii=False) + "\\n\\n"
        _acc = ""
        while True:"""

A_EVENTS_GET = """            yield "data: " + json.dumps(_it, ensure_ascii=False) + "\\n\\n"
        try:
            _res = await _task"""
A_EVENTS_GET_NEW = """            try:
                if _it.get("t") == "chunk":
                    _acc += str(_it.get("d") or "")
            except Exception:  # noqa: BLE001 - the accumulation is a courtesy to the page
                pass
            yield "data: " + json.dumps(_it, ensure_ascii=False) + "\\n\\n"
        try:
            _res = await _task"""

A_EVENTS_FINAL = """        elif isinstance(_res, dict):
            _out = dict(_res)
            _out["t"] = "final\""""
A_EVENTS_FINAL_NEW = """        elif isinstance(_res, dict):
            _out = dict(_res)
            _out["t"] = "final"
            _out["build"] = _build_tag()
            _ans = str(_out.get("answer") or "")
            # 3.5.493: the page has already painted the chunks. If the final answer differs -
            # because a torn tail was cleaned off, or another leg answered - it repaints from
            # this event instead of leaving half a sentence on screen.
            if _acc and _ans and _acc.strip() != _ans.strip():
                yield "data: " + json.dumps({"t": "replace", "text": _ans},
                                            ensure_ascii=False) + "\\n\\n\""""

PAIRS = [
    (A_HELPER, HELPER + A_HELPER),
    (A_GEM_INIT, A_GEM_INIT_NEW),
    (A_GEM_FIN, A_GEM_FIN_NEW),
    (A_GEM_RET, A_GEM_RET_NEW),
    (A_GROQ_INIT, A_GROQ_INIT_NEW),
    (A_GROQ_FIN, A_GROQ_FIN_NEW),
    (A_GROQ_RET, A_GROQ_RET_NEW),
    (A_POOL_INIT, A_POOL_INIT_NEW),
    (A_POOL_FIN, A_POOL_FIN_NEW),
    (A_POOL_TXT, A_POOL_TXT_NEW),
    (A_JS, A_JS_NEW),
    (A_EVENTS_OPEN, A_EVENTS_OPEN_NEW),
    (A_EVENTS_GET, A_EVENTS_GET_NEW),
    (A_EVENTS_FINAL, A_EVENTS_FINAL_NEW),
    (FROM_VERSION, TO_VERSION),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.492 bytes (%s)" % (path, md5))
        return 2
    for anchor, _new in PAIRS:
        n = src.count(anchor)
        if n != 1:
            print("ANCHOR appears %d times (expected 1): %r" % (n, anchor[:70]))
            return 3
    out = src
    for anchor, new in PAIRS:
        out = out.replace(anchor, new, 1)
    open(path, "w", encoding="utf-8").write(out)
    print("patched %s: %d anchors, version 3.5.493, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
