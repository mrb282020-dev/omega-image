p = '/app/omega/api.py'
s = open(p, encoding='utf-8').read()

old = '_TTS_IP_HOURLY = 10'
new = '''_TTS_IP_HOURLY = 10
# 3.5.294 (Main 00:59): the app speaks the reply, so a repeated sentence must not be generated
# twice. Keyed by voice + text; the clip and its leg are kept, and the length is read from the
# mp3 frames so the app can drive the mouth from it.
_TTS_MEMO = {}


def _audio_seconds(b):
    try:
        if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
            i, brate, dsize = 12, 0, 0
            while i + 8 <= len(b):
                cid = b[i:i + 4]
                sz = int.from_bytes(b[i + 4:i + 8], "little")
                if cid == b"fmt ":
                    brate = int.from_bytes(b[i + 16:i + 20], "little")
                elif cid == b"data":
                    dsize = sz
                    break
                i += 8 + sz + (sz & 1)
            return round(dsize / float(brate), 2) if (brate and dsize) else 0.0
        i = 0
        if b[:3] == b"ID3":
            i = 10 + (((b[6] & 0x7f) << 21) | ((b[7] & 0x7f) << 14) | ((b[8] & 0x7f) << 7) | (b[9] & 0x7f))
        while i + 4 <= len(b) and not (b[i] == 0xFF and (b[i + 1] & 0xE0) == 0xE0):
            i += 1
        if i + 4 > len(b):
            return 0.0
        ver = (b[i + 1] >> 3) & 3
        bi = (b[i + 2] >> 4) & 15
        if bi in (0, 15):
            return 0.0
        hi = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
        lo = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
        kbps = hi[bi] if ver == 3 else lo[bi]
        return round((len(b) - i) * 8 / float(kbps * 1000), 2)
    except Exception:  # noqa: BLE001 - a missing length never fails a clip
        return 0.0'''
assert s.count(old) == 1, 'anchor tts ip'
s = s.replace(old, new, 1)

old = '    text = _tts_text(str(body.get("text") or ""))[:900]'
new = ('    # 3.5.294 (Main 00:59): one request is at most 600 characters of speech.\n'
       '    text = _tts_text(str(body.get("text") or ""))[:600]')
assert s.count(old) == 1, 'anchor tts cap'
s = s.replace(old, new, 1)

MSG = "الصوت طلب كتير في وقت قصير. جرّب بعد شوية."
old12 = '            return {"error": "%s"}' % MSG
new12 = ('            return JSONResponse({"error": "%s"},\n'
         '                                status_code=429, headers={"Retry-After": "60"})') % MSG
assert s.count(old12) == 1, 'anchor tts 429 a'
s = s.replace(old12, new12, 1)
old8 = '        return {"error": "%s"}' % MSG
new8 = ('        return JSONResponse({"error": "%s"},\n'
        '                            status_code=429, headers={"Retry-After": "60"})') % MSG
assert s.count(old8) == 1, 'anchor tts 429 b'
s = s.replace(old8, new8, 1)

old = '    _diag_legs = {"gtx": _gtx_tts, "edge": _edge_voice_leg, "gemini": _gemini_tts}'
new = '''    # 3.5.294: a sentence already spoken in this voice is served from the memo, not generated
    # again. The limits above still count the request; the memo only saves the generation.
    _ckey = "%s|%s" % (_vname, text)
    _hit = _TTS_MEMO.get(_ckey)
    if _hit:
        return Response(content=_hit[0], media_type=_hit[1],
                        headers={"cache-control": "public, max-age=3600",
                                 "content-length": str(len(_hit[0])),
                                 "x-tts-leg": _hit[2], "x-tts-cache": "hit",
                                 "x-tts-seconds": str(_audio_seconds(_hit[0]))})
    _diag_legs = {"gtx": _gtx_tts, "edge": _edge_voice_leg, "gemini": _gemini_tts}'''
assert s.count(old) == 1, 'anchor tts legs'
s = s.replace(old, new, 1)

old = '''    return Response(content=wav, media_type=mime,
                    headers={"cache-control": "no-store", "content-length": str(len(wav)),
                             "x-tts-leg": _leg})'''
new = '''    try:
        if len(_TTS_MEMO) > 300:
            _TTS_MEMO.clear()
        _TTS_MEMO[_ckey] = (wav, mime, _leg)
    except Exception:  # noqa: BLE001 - a memo write never fails a clip
        pass
    return Response(content=wav, media_type=mime,
                    headers={"cache-control": "public, max-age=3600", "content-length": str(len(wav)),
                             "x-tts-leg": _leg, "x-tts-cache": "miss",
                             "x-tts-seconds": str(_audio_seconds(wav))})'''
assert s.count(old) == 1, 'anchor tts response'
s = s.replace(old, new, 1)

n = s.count('3.5.293')
if n:
    s = s.replace('3.5.293', '3.5.295')
else:
    raise SystemExit('version string not found')
open(p, 'w', encoding='utf-8').write(s)
print('tts endpoint hardened, version bumped:', n)
