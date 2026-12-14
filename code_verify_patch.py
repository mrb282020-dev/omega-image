p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''    except Exception:  # noqa: BLE001 - the source line never fails a turn
        _guard_err("webchat:learn_source")
    return res'''
new = '''    except Exception:  # noqa: BLE001 - the source line never fails a turn
        _guard_err("webchat:learn_source")
    try:
        # 3.5.303 (Main 02:46): every code block the site shows is compiled and run, whichever
        # path wrote it. The code route already did this; the general route shipped a block with
        # «تقريبا» inside an expression and no run at all, so a visitor copied code that cannot
        # work. One repair attempt, then the real output; a block already spoken is left alone.
        _ans0 = res.get("answer") if isinstance(res, dict) else None
        if (isinstance(_ans0, str) and "```" in _ans0
                and "شغلته على ساندبوكس" not in _ans0):
            _lp = _asyncio.get_running_loop()
            _a = await _lp.run_in_executor(_EXEC, _code_repair_once, _msg, _ans0)
            _a = await _lp.run_in_executor(_EXEC, _code_run_and_prove, _msg, _a)
            _a = _tidy_fences(_a)
            if _a and _a != _ans0:
                res = dict(res)
                res["answer"] = _a
    except Exception:  # noqa: BLE001 - verification never fails a turn
        _guard_err("webchat:code_verify")
    return res'''
assert s.count(old) == 1, 'anchor learn_source tail'
s = s.replace(old, new, 1)

n = s.count('3.5.302')
if n:
    s = s.replace('3.5.302', '3.5.303')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('code verify added, version bumped:', n)
