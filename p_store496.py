#!/usr/bin/env python3
"""3.5.496: measure the legs, and say which branch gave up.

Two log-only changes, no behaviour and no deadline touched (Main 13:59 and 14:06).

1. Every pool leg that answers now logs how long it took and the deadline it was given:
       pool zai glm-4.5-flash answered in 2.14s (deadline 2.50s)
   A leg that took 2.1s against a 2.5s deadline and one that took 2.1s against a 12s deadline
   are different facts about the system, and the line should let someone tell them apart without
   reading the arithmetic in _pool_answer.

2. The give-up line has two emission sites and neither named itself. Each now logs one line with
   the branch, the last leg, how many models are cooling, and the visible length - so "the
   customer got nothing" becomes "this branch fired, with these legs cooling".
"""
import hashlib
import sys

BASE_MD5 = "bbb488487485595fd18cc51207b268b2"  # served 3.5.495

PAIRS = [
    # --- 1. the leg timing -------------------------------------------------------------
    ("""                txt = _pool_call(url, key, model, system, prompt, _eff, max_tokens, meta=_meta)""",
     """                _lt0 = _time.time()
                txt = _pool_call(url, key, model, system, prompt, _eff, max_tokens, meta=_meta)"""),
    ("""                    txt = _pool_call(url, key, model, system, prompt, _eff,
                                     max(int(max_tokens or 0), 1200), meta=_meta)""",
     """                    _lt0 = _time.time()
                    txt = _pool_call(url, key, model, system, prompt, _eff,
                                     max(int(max_tokens or 0), 1200), meta=_meta)"""),
    ("""            log.info("pool %s %s answered%s", name, model,
                     " (best effort, not capacity)" if _pool_is_best_effort(name) else "")""",
     """            # 3.5.496 (Main 13:59): how long the leg took, and the deadline it was given.
            log.info("pool %s %s answered in %.2fs (deadline %.2fs)%s", name, model,
                     _time.time() - float(_lt0 or _time.time()), float(_eff or 0.0),
                     " (best effort, not capacity)" if _pool_is_best_effort(name) else "")"""),
    # --- 2. which branch gave up -------------------------------------------------------
    ("""        if _SINGLE_LEG and (_was_busy or not str(answer or "").strip()):
            _note_replace(None, "gave_up_pool")
            answer, sources = _GAVE_UP_LINE, []
            _stage("gave_up")""",
     """        if _SINGLE_LEG and (_was_busy or not str(answer or "").strip()):
            _note_replace(None, "gave_up_pool")
            answer, sources = _GAVE_UP_LINE, []
            _stage("gave_up")
            _gave_up_branch("busy_after_single_leg", _was_busy, msg)"""),
    ("""        if _SINGLE_LEG and _cut_answer(answer, msg):
            _note_replace(None, "gave_up_pool")
            answer, sources = _GAVE_UP_LINE, []""",
     """        if _SINGLE_LEG and _cut_answer(answer, msg):
            _note_replace(None, "gave_up_pool")
            answer, sources = _GAVE_UP_LINE, []
            _stage("gave_up_cut")
            _gave_up_branch("cut_after_single_leg", False, msg)"""),
    # --- the helper -------------------------------------------------------------------
    ("""def _gave_up_log(why: str) -> None:""",
     '''def _gave_up_branch(branch: str, was_busy, msg="") -> None:
    """3.5.496 (Main 14:06): name the branch that produced the give-up line.

    _GAVE_UP_LINE has two emission sites and neither said which one fired, so a dead answer in
    the log was a dead end: the existing line says the turn ended, not why. This line carries the
    branch, the last leg that answered or failed, how many pool models are cooling right now,
    and the length of the question. No visitor text, only names, seconds and counts.
    """
    _now = _time.time()
    _cooling = sum(1 for _k, _until in list(_POOL_MODEL_DOWN.items())
                   if float(_until or 0.0) > _now)
    logging.getLogger("omega.webchat").warning(
        "give_up branch=%s busy=%s msg_len=%d leg=%s/%s cooling_models=%d stage=%s %s",
        str(branch), bool(was_busy), _visible_len(str(msg or "")),
        str(_LAST_LEG_INFO.get("name") or ""), str(_LAST_LEG_INFO.get("model") or ""),
        _cooling, str(_BUSY_LOG.get("stage") or ""), _evt("gave_up_branch", "WC041"))


def _gave_up_log(why: str) -> None:'''),
    ('VERSION = "3.5.495"', 'VERSION = "3.5.496"'),
]


def main() -> int:
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if md5 != BASE_MD5:
        print("BASE MISMATCH: %s is not the served 3.5.495 bytes (%s)" % (path, md5))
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
    print("patched %s: %d anchors, version 3.5.496, md5 %s"
          % (path, len(PAIRS), hashlib.md5(out.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
