"""3.5.336: a provider that answers a stream request with plain JSON is an answer, not a retry.

Measured on 3.5.335: the pool leg streamed, but a leg that ignores "stream": true returns the
whole JSON body, the SSE reader finds no data: lines, returns empty, and the whole-answer call
runs again - two provider calls for one answer.

This patch parses that body as the answer (OpenAI shape and Cloudflare shape) instead of
calling the provider twice. Applies after 3.5.335 (fix5_pool_stream.py).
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


s = swap(
    '                _out = []\n'
    '                with urllib.request.urlopen(_sreq, timeout=timeout) as _sr:\n'
    '                    for _raw in _sr:\n'
    '                        try:\n'
    '                            _line = _raw.decode("utf-8", "replace").strip()\n'
    '                        except Exception:  # noqa: BLE001\n'
    '                            continue\n',
    '                _out = []\n'
    '                _raws = []\n'
    '                with urllib.request.urlopen(_sreq, timeout=timeout) as _sr:\n'
    '                    for _raw in _sr:\n'
    '                        try:\n'
    '                            _dec = _raw.decode("utf-8", "replace")\n'
    '                        except Exception:  # noqa: BLE001\n'
    '                            continue\n'
    '                        _raws.append(_dec)\n'
    '                        _line = _dec.strip()\n',
    "pool-keep-raw")

s = swap(
    '                _txt = "".join(_out)\n'
    '                if str(_txt or "").strip():\n'
    '                    logging.getLogger("omega.pool").info(\n'
    '                        "pool %s streamed %d chars", model, len(_txt))\n'
    '                    return _txt\n',
    '                _txt = "".join(_out)\n'
    '                if not str(_txt or "").strip():\n'
    '                    # 3.5.336: a leg that ignores "stream": true answers with the whole\n'
    '                    # JSON body. That is the answer, not a failed attempt - parsing it\n'
    '                    # here saves the second provider call the fallback used to make.\n'
    '                    try:\n'
    '                        _j = json.loads("".join(_raws))\n'
    '                        _txt = str((((_j.get("choices") or [{}])[0].get("message") or {})\n'
    '                                    .get("content")) or "").strip()\n'
    '                        if not _txt:\n'
    '                            _txt = str(((_j.get("result") or {}).get("response")) or "").strip()\n'
    '                    except Exception:  # noqa: BLE001 - a body we cannot read is no answer\n'
    '                        _txt = ""\n'
    '                if str(_txt or "").strip():\n'
    '                    logging.getLogger("omega.pool").info(\n'
    '                        "pool %s answered a stream request in one call (%d chars)",\n'
    '                        model, len(_txt))\n'
    '                    return _txt\n',
    "pool-json-parse")

# the provider chain has the same shape
_pp = os.environ.get("OMEGA_PROVIDERS", "/app/omega/providers.py")
if os.path.exists(_pp):
    _ps = open(_pp, encoding="utf-8").read()
    old = ('    out = []\n'
           '    with urllib.request.urlopen(req, timeout=timeout) as r:\n'
           '        for raw in r:\n')
    new = ('    out = []\n'
           '    raw_all = []\n'
           '    with urllib.request.urlopen(req, timeout=timeout) as r:\n'
           '        for raw in r:\n')
    if _ps.count(old) == 1:
        _ps = _ps.replace(old, new)
        old2 = ('            if t:\n'
                '                out.append(t)\n'
                '                _sink_push(sink, t)\n'
                '    return "".join(out)\n')
        new2 = ('            if t:\n'
                '                out.append(t)\n'
                '                _sink_push(sink, t)\n'
                '    if not out:\n'
                '        # 3.5.336: a leg that ignores stream: true answers with the whole JSON\n'
                '        # body. Parse it instead of asking the same provider again.\n'
                '        try:\n'
                '            j = json.loads("".join(raw_all))\n'
                '            txt = str((((j.get("choices") or [{}])[0].get("message") or {})\n'
                '                       .get("content")) or "").strip()\n'
                '            if not txt:\n'
                '                txt = str(((j.get("result") or {}).get("response")) or "").strip()\n'
                '            return txt\n'
                '        except Exception:  # noqa: BLE001\n'
                '            return ""\n'
                '    return "".join(out)\n')
        if _ps.count(old2) == 1:
            _ps = _ps.replace(old2, new2)
            open(_pp, "w", encoding="utf-8").write(_ps)
            print("patched:", _pp, "3.5.336 (stream JSON body)")

s, n = re.subn(r'VERSION = "3\.5\.\d+"', 'VERSION = "3.5.336"', s, count=1)
if n != 1:
    raise SystemExit("version anchor not found")

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.336 (stream JSON body)")
