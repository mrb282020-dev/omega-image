"""3.5.340: the history key, named on both sides.

Measured on 3.5.339 with the diagnostic field, no cookies, one session_id: the store is
healthy (`dsn: true`, `neon_ok: true`, `mode: neon-http`, `ops: 13`, `fails: 0`,
`set_ok: true`), the guest identity is being built (`last_key: tier:s:7aa50b1f3a204526f78bd231`),
and the second turn still has neither the name nor the date. So the store is not down and the
identity is not empty: the transcript is written under a key the next turn does not read, or
the save is not reached at all.

The 3.5.338 field kept only the last key of the turn, which was a tier counter, not the
history key. This one records the history key on both sides: what the load asked for, what
the save wrote, whether the save ran, and how many turns came back. Applies after 3.5.339.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s, _vn = re.subn(r'^VERSION = "3\.5\.[0-9]+"', 'VERSION = "3.5.340"', s, count=1, flags=re.M)
if _vn != 1:
    raise SystemExit("version line matched %d times, expected 1" % _vn)

s = swap(
    '_STORE_DIAG = {"ops": 0, "fails": 0, "last_key": "", "last_err": "", "set_ok": None,\n'
    '               "get_rows": -1, "hist_key": ""}\n',
    '_STORE_DIAG = {"ops": 0, "fails": 0, "last_key": "", "last_err": "", "set_ok": None,\n'
    '               "get_rows": -1, "hist_key": "", "hist": {}}\n'
    '\n'
    '\n'
    'def _sd_hist(kind, key, a=0, b=0):\n'
    '    """3.5.340: the history key, on both sides of the turn. Never raises."""\n'
    '    try:\n'
    '        _h = _STORE_DIAG.setdefault("hist", {})\n'
    '        if kind == "load":\n'
    '            _h["load_key"] = str(key or "")[:120]\n'
    '            _h["load_chars"] = int(a or 0)\n'
    '            _h["load_n"] = int(b or 0)\n'
    '        elif kind == "save":\n'
    '            _h["save_key"] = str(key or "")[:120]\n'
    '            _h["save_ok"] = bool(a)\n'
    '            _h["save_n"] = int(b or 0)\n'
    '        elif kind == "save_called":\n'
    '            _h["save_called"] = int(_h.get("save_called") or 0) + 1\n'
    '        elif kind == "save_skipped":\n'
    '            _h["save_skipped"] = str(a or "")[:80]\n'
    '    except Exception:  # noqa: BLE001 - a diagnostic never costs an answer\n'
    '        pass\n',
    "store-diag-hist",
)

s = swap(
    '        "cap_saved": _CAP.get("saved"),\n',
    '        "cap_saved": _CAP.get("saved"),\n'
    '        "hist": dict(_STORE_DIAG.get("hist") or {}),\n',
    "store-diag-field",
)

s = swap(
    '    if not sub:\n'
    '        return []\n'
    '    try:\n'
    '        raw = _kv_get(_hist_key(sub, sid))\n',
    '    if not sub:\n'
    '        return []\n'
    '    _hk_l = _hist_key(sub, sid)\n'
    '    try:\n'
    '        raw = _kv_get(_hk_l)\n',
    "hist-load-key",
)

s = swap(
    '    if not raw:\n'
    '        return []\n',
    '    if not raw:\n'
    '        _sd_hist("load", _hk_l, 0, 0)\n'
    '        return []\n',
    "hist-load-empty",
)

s = swap(
    '    return out[-(_HIST_TURNS * 2):]\n',
    '    _sd_hist("load", _hk_l, len(raw or ""), len(out))\n'
    '    return out[-(_HIST_TURNS * 2):]\n',
    "hist-load-return",
)

s = swap(
    'def _hist_save(sub: str, history: list, sid: str = "") -> None:\n'
    '    """Keep the last turns of this conversation, for this visitor only."""\n'
    '    if not sub:\n'
    '        return\n',
    'def _hist_save(sub: str, history: list, sid: str = "") -> None:\n'
    '    """Keep the last turns of this conversation, for this visitor only."""\n'
    '    if not sub:\n'
    '        _sd_hist("save_skipped", "no_sub")\n'
    '        return\n'
    '    _sd_hist("save_called")\n',
    "hist-save-entry",
)

s = swap(
    '        _kv_set(_hist_key(sub, sid), json.dumps(keep, ensure_ascii=False))\n',
    '        _hs_key = _hist_key(sub, sid)\n'
    '        _hs_ok = _kv_set(_hs_key, json.dumps(keep, ensure_ascii=False))\n'
    '        _sd_hist("save", _hs_key, _hs_ok, len(keep))\n',
    "hist-save-write",
)

open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "3.5.340 (history key diagnostic)")
