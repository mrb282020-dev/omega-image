p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '''                logging.getLogger("omega.style").warning(
                    "english question answered in arabic; english line used %s",
                    _evt("lang_line", "WC032"))
                return _OWNER_REFUSAL_EN'''
new = '''                logging.getLogger("omega.style").warning(
                    "english question answered in arabic; english line used %s",
                    _evt("lang_line", "WC032"))
                # 3.5.306 (Main 03:46): the English leg can be dry while a real Arabic answer
                # exists. «what is the capital of France?» was refused while the same question
                # in Arabic was answered. The answer is translated instead of thrown away, and
                # only a translation that also fails leaves the honest English line.
                try:
                    _en2 = str(_gemini_answer(
                        _KEEP_SYSTEM + "Translate the answer into English. Reply with the "
                        "translation only: same facts, same order, no notes, no preamble.",
                        str(_a)[:1200], timeout=14.0, max_tokens=500) or "").strip()
                except Exception:  # noqa: BLE001 - a translation never costs a reply
                    _guard_err("content_guard:lang_translate")
                    _en2 = ""
                if _en2 and not any("\\u0600" <= ch <= "\\u06ff" for ch in _en2):
                    logging.getLogger("omega.style").warning(
                        "english question answered by translating the arabic answer %s",
                        _evt("lang_translate", "WC033"))
                    return _strip_plumbing(_en2)
                return _OWNER_REFUSAL_EN'''
assert s.count(old) == 1, 'anchor lang line'
s = s.replace(old, new, 1)

n = s.count('3.5.305')
if n:
    s = s.replace('3.5.305', '3.5.306')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('english answer translation added, version bumped:', n)
