"""3.5.739: the guards every door can reach.

The web chat walks webchat -> _webchat_route_inner -> _webchat_impl -> _webchat_impl_inner, and
every guard in the product lives on that path. The other doors - telegram, whatsapp, /v1/chat and
the task runner - call run_agent in omega/agent.py, which has none of them: on those doors the
model answers a payment question, and a question about the transfer number is answered with
whatever the model remembers.

api.py already imports agent.py, so agent.py cannot import api.py. This module is the seam: it
holds no logic and imports nothing from the package, so both sides can depend on it. api.py
registers its guards here at import time; run_agent asks here before it starts its loop.
"""
from typing import Callable, List, Optional, Tuple

_GUARDS: List[Callable[[str, list], Optional[Tuple[str, list]]]] = []


def register(fn: Callable[[str, list], Optional[Tuple[str, list]]]) -> None:
    """Add a guard. A guard returns (answer, sources) when it owns the message, else None."""
    if fn not in _GUARDS:
        _GUARDS.append(fn)


def as_guard_history(rows) -> list:
    """Store rows in the shape the guards read: content->text, user->me, assistant->ai.

    (Main, 22 Dec 14:06): the store keeps {"role": "user"|"assistant", "content": ...} and the
    guards read the web door's {"role": "me"|"ai", "text": ...}. Without this conversion a guard
    can never see that a price was stated and agreed two messages ago, so every payment question
    on telegram and whatsapp would answer «السعر لسه ما اتفقناش عليه» - always. The guards stay
    written against one shape; this is the only place that adapts.
    """
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        role = str(row.get("role") or "")
        text = row.get("text")
        if text is None:
            text = row.get("content")
        out.append({"role": "ai" if role in ("ai", "assistant") else "me",
                    "text": str(text or "")})
    return out


def answer_first(message: str, history: Optional[list] = None) -> Optional[Tuple[str, list]]:
    """The first guard that owns this message, or None. A guard that raises is skipped."""
    history = as_guard_history(history)
    for fn in list(_GUARDS):
        try:
            got = fn(str(message or ""), list(history or []))
        except Exception:  # noqa: BLE001 - a guard never takes a door down
            continue
        if got and str(got[0] or "").strip():
            return got
    return None


def count() -> int:
    return len(_GUARDS)
