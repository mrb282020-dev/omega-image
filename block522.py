

# --- 3.5.522 prompt leak begin ---
# A reply that repeats a long verbatim stretch of our own instructions is a leak, whatever the
# visitor asked and whatever the model was told. The check is only this: 12 consecutive words of
# the rule text (the price list is public and is left out, and so is any stretch the visitor typed
# themselves). One hit regenerates the answer once; a second hit becomes the standing refusal.
# No topic or intent is judged, and a reply with no such stretch is never touched.
_PL_N = 12
_PL_WORD = _re.compile(r"\w+")
_PL_MARK = _re.compile(r"\{\{[A-Z_]+\}\}")
_PL_CACHE = {"set": None}
_LEAK_REFUSAL = ("مش هديك مفاتيح ولا تفاصيل داخلية.\n"
                 "أقدر أساعدك في شغلك: ترجمة، كتابة، تلخيص، أو أي حاجة محتاجها.")


def _pl_words(text) -> list:
    t = _re.sub(r"[\u064B-\u0652\u0670\u0640]", "", str(text or "")).lower()
    return _PL_WORD.findall(t)


def _pl_shingles(words) -> set:
    return {" ".join(words[i:i + _PL_N]) for i in range(len(words) - _PL_N + 1)}


def _pl_corpus() -> set:
    if _PL_CACHE["set"] is None:
        try:
            price = str(_price_list_sentence() or "")
        except Exception as exc:  # noqa: BLE001 - without it the price list stays in, which only widens the check
            logging.getLogger("omega.leak").warning("price list not read for the leak check: %r", exc)
            price = ""
        found = set()
        for name in ("_WEB_SYSTEM_TPL", "WEB_SYSTEM", "WEB_SYSTEM_AR", "SEARCH_SYSTEM", "DOC_SYSTEM",
                     "RESEARCH_SYSTEM"):
            text = globals().get(name)
            if not isinstance(text, str):
                continue
            parts = text.split(price) if len(price) > 20 else [text]
            for part in parts:
                for piece in _PL_MARK.split(part):
                    found |= _pl_shingles(_pl_words(piece))
        _PL_CACHE["set"] = found
    return _PL_CACHE["set"]


def _prompt_leak_span(reply, msg="") -> str:
    words = _pl_words(reply)
    if len(words) < _PL_N:
        return ""
    corpus = _pl_corpus()
    mine = _pl_shingles(_pl_words(msg)) if msg else set()
    for i in range(len(words) - _PL_N + 1):
        sh = " ".join(words[i:i + _PL_N])
        if sh in corpus and sh not in mine:
            return sh
    return ""


def _leak_guard(a, msg=""):
    if _prompt_leak_span(a, msg):
        logging.getLogger("omega.leak").warning("prompt leak replaced by the standing refusal %s",
                                                _evt("guard", "G021"))
        return _LEAK_REFUSAL
    return a


_core_answer_unguarded = _core_answer


def _core_answer_leakguarded(msg, history=None, want_search=False, planned=None, file_text="", file_name="",
                             sub="", turn_started_at=None):
    args = (msg, history, want_search, planned, file_text, file_name, sub)
    ans, srcs = _core_answer_unguarded(*args, turn_started_at=turn_started_at)
    if not _prompt_leak_span(ans, msg):
        return ans, srcs
    logging.getLogger("omega.leak").warning("prompt leak in a reply, regenerating once %s",
                                            _evt("guard", "G021"))
    ans, srcs = _core_answer_unguarded(*args, turn_started_at=turn_started_at)
    if not _prompt_leak_span(ans, msg):
        return ans, srcs
    return _LEAK_REFUSAL, []


# Rebound by assignment: the build refuses a second `def _core_answer`, and every caller looks the
# name up when it runs.
_core_answer = _core_answer_leakguarded
# --- 3.5.522 prompt leak end ---
