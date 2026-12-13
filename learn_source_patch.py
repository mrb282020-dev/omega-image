p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

helper = '''def _learn_source(msg, ans):
    """3.5.299 (Main 01:46): a learning answer carries one real, dated source.

    A «where do I start» reply had no source at all. When the answer carries a code block, the
    language it is written in is the topic, and the Wikipedia article for it is fetched the same
    way every other answer fetches one: a live call, the article revision date as the date. No
    source is invented: if the call returns nothing, the answer stays as it is.
    """
    try:
        _code = _code_fence_code(str(ans or ""))
        if not _code.strip():
            return None
        _lang = str(_guess_lang(_code) or "").lower()
        _q = ""
        if "python" in _lang or "بايثون" in str(msg or "") or "python" in str(msg or "").lower():
            _q = "بايثون"
        elif "javascript" in _lang:
            _q = "جافاسكريبت"
        if not _q:
            return None
        for _r in (_wiki_fact_search(_q, 2) or []):
            if _r.get("url") and _r.get("published"):
                return {"title": str(_r.get("title") or "")[:120], "url": str(_r["url"]),
                        "host": "ar.wikipedia.org", "published": str(_r.get("published"))[:10]}
    except Exception:  # noqa: BLE001 - a missing source never fails a turn
        return None
    return None


'''
anchor = "async def _webchat_impl(request: Request):"
assert s.count(anchor) == 1, 'anchor webchat impl'
s = s.replace(anchor, helper + anchor, 1)

old = '''    except Exception:  # noqa: BLE001 - the net never fails a turn
        _guard_err("webchat:net_wrap")
    return res'''
new = '''    except Exception:  # noqa: BLE001 - the net never fails a turn
        _guard_err("webchat:net_wrap")
    try:
        # 3.5.299: an answer with a code block and no source gets one real, dated source.
        if (isinstance(res, dict) and isinstance(res.get("answer"), str)
                and not (res.get("sources") or [])):
            _ls = await _asyncio.get_running_loop().run_in_executor(
                _EXEC, _learn_source, _msg, res["answer"])
            if _ls:
                res = dict(res)
                res["sources"] = [_ls]
    except Exception:  # noqa: BLE001 - the source line never fails a turn
        _guard_err("webchat:learn_source")
    return res'''
assert s.count(old) == 1, 'anchor net_wrap'
s = s.replace(old, new, 1)

n = s.count('3.5.298')
if n:
    s = s.replace('3.5.298', '3.5.299')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('learn source added, version bumped:', n)
