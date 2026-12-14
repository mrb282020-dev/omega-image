"""3.5.324: a character's voice on /api/tts, from a closed list.

Main asked on 14 Dec 10:11 and called it urgent at 10:14: the 3D app sends
{"text": ..., "voice": "rana"}, and without the field every character speaks in one voice.
Four values and nothing wider - a name from outside the list never reaches the voice leg, so
the route cannot be used as a general speech generator. A missing or unknown value speaks the
default, shakir. `x-tts-leg` stays as it was; `x-tts-voice` reports the voice that spoke, on
the generated clip, the memo hit and the 503 alike.

The anchors below are ASCII only and were checked against the real file: the image copies
omega-brain's overlay_api.py and then applies tts_patch_294.py, which caps the text at 600
characters and rewrites the response headers. An earlier version of this patch anchored on
the pre-294 text and failed the build twice.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        i = s.find("_tts_text(")
        raise SystemExit("anchor %s matched %d times, expected 1; context=%r"
                         % (tag, n, s[max(0, i - 120):i + 260]))
    return s.replace(old, new)


s = swap('VERSION = "3.5.323"', 'VERSION = "3.5.324"', "version")

s = swap(
    '    text = _tts_text(str(body.get("text") or ""))[:600]\n',
    '    # 3.5.324 (Main 10:11): a character\'s own voice, from a closed list. A name from\n'
    '    # outside it never reaches the voice leg, so this route stays a fixed set of voices\n'
    '    # and cannot be used as a general speech generator.\n'
    '    _TTS_VOICES = {"rana": "ar-IQ-RanaNeural", "salma": "ar-EG-SalmaNeural",\n'
    '                   "shakir": "ar-EG-ShakirNeural", "hamdan": "ar-AE-HamdanNeural"}\n'
    '    _vkey = str(body.get("voice") or "").strip().lower()\n'
    '    if _vkey not in _TTS_VOICES:\n'
    '        _vkey = "shakir"\n'
    '    text = _tts_text(str(body.get("text") or ""))[:600]\n',
    "voice-read",
)

s = swap(
    '    _vname = _voice_name((_pref4_get(_vsub) or {}).get("voice") if _vsub else "")\n',
    '    _vname = _TTS_VOICES[_vkey]   # 3.5.324: the voice asked for, or shakir\n',
    "voice-use",
)

s = swap(
    'status_code=503, headers={"x-tts-leg": "none",\n',
    'status_code=503, headers={"x-tts-voice": _vkey, "x-tts-leg": "none",\n',
    "503-header",
)

s = swap(
    '"x-tts-leg": _hit[2], "x-tts-cache": "hit",\n',
    '"x-tts-leg": _hit[2], "x-tts-voice": _vkey, "x-tts-cache": "hit",\n',
    "hit-header",
)

s = swap(
    '"x-tts-leg": _leg, "x-tts-cache": "miss",\n',
    '"x-tts-leg": _leg, "x-tts-voice": _vkey, "x-tts-cache": "miss",\n',
    "200-header",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.324")
