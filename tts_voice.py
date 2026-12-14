"""3.5.324: a character's voice on /api/tts, from a closed list.

Main asked for this on 14 Dec 10:11 and called it urgent at 10:14: the 3D app sends
{"text": ..., "voice": "rana"} and without the field every character speaks in one voice.
Four values, nothing wider - a name from outside the list is not passed to the voice leg,
so the route cannot be used as a general speech generator. An unknown or missing value
speaks the default, shakir. `x-tts-leg` stays as it was; `x-tts-voice` reports the voice
that actually spoke.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.323"', 'VERSION = "3.5.324"', "version")

s = swap(
    '    text = _tts_text(str(body.get("text") or ""))[:900]\n'
    '    if not text:\n'
    '        return {"error": "مفيش نص."}\n',
    '    text = _tts_text(str(body.get("text") or ""))[:900]\n'
    '    if not text:\n'
    '        return {"error": "مفيش نص."}\n'
    '    # 3.5.324 (Main 10:11): a character\'s own voice, from a closed list. A name from\n'
    '    # outside it never reaches the voice leg, so this route stays a fixed set of voices\n'
    '    # and cannot be used as a general speech generator.\n'
    '    _TTS_VOICES = {"rana": "ar-IQ-RanaNeural", "salma": "ar-EG-SalmaNeural",\n'
    '                   "shakir": "ar-EG-ShakirNeural", "hamdan": "ar-AE-HamdanNeural"}\n'
    '    _vkey = str(body.get("voice") or "").strip().lower()\n'
    '    if _vkey not in _TTS_VOICES:\n'
    '        _vkey = "shakir"\n',
    "voice-read",
)

s = swap(
    '    _vsub = str((_user or {}).get("sub") or "")\n'
    '    _vname = _voice_name((_pref4_get(_vsub) or {}).get("voice") if _vsub else "")\n',
    '    _vsub = str((_user or {}).get("sub") or "")\n'
    '    _vname = _TTS_VOICES[_vkey]   # 3.5.324: the voice asked for, or shakir\n',
    "voice-use",
)

s = swap(
    '        return JSONResponse({"error": "الصوت مش متاح دلوقتي، جرّب تاني.", "leg": "none"},\n'
    '                            status_code=503, headers={"x-tts-leg": "none",\n'
    '                                                      "cache-control": "no-store"})\n',
    '        return JSONResponse({"error": "الصوت مش متاح دلوقتي، جرّب تاني.", "leg": "none"},\n'
    '                            status_code=503, headers={"x-tts-leg": "none",\n'
    '                                                      "x-tts-voice": _vkey,\n'
    '                                                      "cache-control": "no-store"})\n',
    "503-header",
)

s = swap(
    '    return Response(content=wav, media_type=mime,\n'
    '                    headers={"cache-control": "no-store", "content-length": str(len(wav)),\n'
    '                             "x-tts-leg": _leg})\n',
    '    return Response(content=wav, media_type=mime,\n'
    '                    headers={"cache-control": "no-store", "content-length": str(len(wav)),\n'
    '                             "x-tts-leg": _leg, "x-tts-voice": _vkey})\n',
    "200-header",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.324")
