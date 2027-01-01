"""3.5.749: a ten-minute cache for answers that cannot go stale.

Main, 1 Jan 05:59 EET, four conditions and no more:
  1. only a question with no time and no number in it,
  2. only an answer that carries a source card,
  3. ten minutes,
  4. keyed on the normalised question text.

The reason for condition 1 is the defect we removed twice: «سعر الدولار النهاردة؟» answered from a
cache an hour later is a stale price wearing today's date. The reason for condition 2 is that an
answer with no source is not one we are confident enough to repeat without asking again.
"""
import threading
import time
import re

TTL_SECONDS = 600.0
MAX_ENTRIES = 200

# A question with any of these is about now, and now changes.
# This is a keyword gate on purpose, and it is recorded in ci_baseline.json with this reason: it
# decides whether a question is about time, not what a person means. The intent classifier is the
# wrong tool here - a month name is a period whether or not anyone intends it as one.
_TIME_WORDS = (
    "النهاردة", "النهارده", "اليوم", "دلوقتي", "دلوقت", "حالا", "حالًا", "آخر", "اخر",
    "تحديث", "سعر", "أسعار", "اسعار", "بكام", "كام", "تكلفة", "تكلفه", "إمتى", "امتى",
    "متى", "سنة", "عام", "الشهر", "الأسبوع", "الاسبوع", "أمس", "امس", "بكرة", "غدا",
    "today", "now", "price", "cost", "when", "latest", "current",
    # a month names a period: «نسبة التضخم في أكتوبر» is about a month, and a month is a time
    "يناير", "فبراير", "مارس", "أبريل", "ابريل", "مايو", "يونيو", "يوليو", "أغسطس", "اغسطس",
    "سبتمبر", "أكتوبر", "اكتوبر", "نوفمبر", "ديسمبر",
    "january", "february", "march", "april", "june", "july", "august", "september", "october",
    "november", "december",
)
_DIGIT = re.compile(r"[0-9\u0660-\u0669]")

_LOCK = threading.Lock()
_STORE = {}


def cacheable(question: str) -> bool:
    """Condition 1: no number, no time word. A digit anywhere is a question about a value."""
    try:
        q = str(question or "").strip()
        if len(q) < 8:
            return False
        if _DIGIT.search(q):
            return False
        low = q.lower()
        return not any(w in low for w in _TIME_WORDS)
    except Exception:  # noqa: BLE001 - a predicate never costs an answer
        return False


def key_for(question: str, norm, who: str = "") -> str:
    """Condition 4, and condition 5: the normalised question AND who asked it.

    Main, 1 Jan 06:00 EET: an answer served to one visitor out of another visitor's entry is not a
    slow answer, it is a leak. «إيه اللي في حسابي؟» has no number and no time word, and its answer
    can carry a card. An empty identity returns an empty key, which no entry ever matches.
    """
    q = str(question or "")
    who = str(who or "").strip()
    if not who:
        return ""
    try:
        body = norm(q)
    except Exception:  # noqa: BLE001 - an unnormalisable question is keyed as written
        body = q.strip().lower()
    return who + "\x00" + body


def get(key: str):
    """(answer, sources) or None. Expired entries are dropped on the way past."""
    if not key:
        return None
    now = time.time()
    with _LOCK:
        item = _STORE.get(key)
        if not item:
            return None
        answer, sources, at = item
        if now - at > TTL_SECONDS:
            _STORE.pop(key, None)
            return None
        return answer, list(sources or [])


def put(key: str, answer: str, sources) -> None:
    """Condition 2 and 3: a sourced answer only, kept for ten minutes."""
    try:
        if not key or not str(answer or "").strip() or not sources:
            return
        with _LOCK:
            if len(_STORE) >= MAX_ENTRIES:
                oldest = sorted(_STORE.items(), key=lambda kv: kv[1][2])[:50]
                for k, _ in oldest:
                    _STORE.pop(k, None)
            _STORE[key] = (str(answer), list(sources), time.time())
    except Exception:  # noqa: BLE001 - a cache never costs an answer
        return


def size() -> int:
    with _LOCK:
        return len(_STORE)


def clear() -> None:
    with _LOCK:
        _STORE.clear()
