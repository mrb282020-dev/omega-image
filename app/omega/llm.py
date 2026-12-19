"""LLM access behind a tiny interface so tests (and other providers) can swap it."""
import logging
import re
import time
from typing import Optional, Protocol

from .config import get_settings

log = logging.getLogger("omega.llm")


class LLM(Protocol):
    def generate(self, system: str, transcript: str) -> str: ...


class NoKeyLLM:
    def generate(self, system: str, transcript: str) -> str:
        return ('{"final": "أوميجا شغال، لكن مفتاح Gemini غير مضبوط. '
                'ضيف GEMINI_API_KEY في الإعدادات وأعد التشغيل."}')


def pick_model(names: list, tier: Optional[str] = None) -> Optional[str]:
    """Pick the strongest general text model from Gemini model names.

    Prefer full 'flash' (fast, generous free quota) of the highest version, then 'pro',
    then 'flash-lite'. Skips image, audio, live, embedding, tuned and preview-only variants
    when a stable one exists.
    """
    bad = re.compile(r"(image|tts|audio|live|embed|aqa|imagen|veo|robotics|computer|"
                     r"learnlm|gemma|native|thinking-exp|vision|banana)", re.I)
    tier_rank = {"flash-lite": 0, "flash": 2, "pro": 1}
    cands = []
    for n in names:
        n = n.replace("models/", "")
        if not n.startswith("gemini-") or bad.search(n):
            continue
        m = re.match(r"gemini-(\d+(?:\.\d+)?)-(flash-lite|flash|pro)(.*)$", n)
        if not m:
            continue
        if tier and m.group(2) != tier:
            continue
        version = float(m.group(1))
        t = {"flash": 2, "pro": 1, "flash-lite": 0}[m.group(2)]
        stable = 0 if re.search(r"(preview|exp|\d{2,}-\d{2,})", m.group(3)) else 1
        cands.append((version, t, stable, -len(m.group(3)), n))
    if not cands:
        return None
    # newest version first, then tier (flash > pro > lite), then stable
    cands.sort(reverse=True)
    return cands[0][4]


TRANSIENT = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "500", "502", "504",
             "deadline", "timeout", "overloaded", "high demand")


class GeminiLLM:
    name = "gemini"

    def __init__(self, api_key: str, model: str):
        from google import genai  # imported lazily so tests need no SDK
        # Short timeout: a stalled call must fail fast so another model can answer.
        self._client = genai.Client(api_key=api_key,
                                    http_options={"timeout": 25_000})
        self._model = model if model and model != "auto" else None
        self._tried: set = set()
        self._candidates: list = []

    def _resolve(self, force: bool = False) -> str:
        if self._model and not force:
            return self._model
        try:
            names = [m.name for m in self._client.models.list()
                     if "generateContent" in (getattr(m, "supported_actions", None) or
                                              ["generateContent"])]
        except Exception as exc:
            log.warning("model list failed: %s", exc)
            names = []
        remaining = [n for n in names if n.replace("models/", "") not in self._tried]
        # A diverse pool: the best flash, then a light model, then a pro. Google's free tier
        # gets overloaded on the big flash models first, and a lighter model often still answers.
        ranked = []
        pool = list(remaining)
        for _tier in ("flash-lite", "flash", "pro", "any"):
            best = pick_model(pool, tier=None if _tier == "any" else _tier)
            if best:
                ranked.append(best)
                pool = [n for n in pool if n.replace("models/", "") != best]
        while pool and len(ranked) < 5:
            best = pick_model(pool)
            if not best:
                break
            ranked.append(best)
            pool = [n for n in pool if n.replace("models/", "") != best]
        choice = (ranked[0] if ranked else "gemini-flash-latest")
        self._candidates = ranked[1:] or ["gemini-flash-latest"]
        log.info("using Gemini model %s (fallbacks: %s)", choice, ", ".join(self._candidates))
        self._model = choice
        return choice

    def _call(self, model: str, system: str, transcript: str, tools=None) -> str:
        from google.genai import types
        cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.7,
                                          tools=tools)
        resp = self._client.models.generate_content(model=model, contents=transcript,
                                                    config=cfg)
        return resp.text or ""

    def _next_model(self, model: str) -> Optional[str]:
        """Rotate to another known-good model after a transient failure."""
        self._tried.add(model.replace("models/", ""))
        while self._candidates:
            nxt = self._candidates.pop(0)
            if nxt.replace("models/", "") not in self._tried:
                log.warning("switching Gemini model to %s", nxt)
                self._model = nxt
                return nxt
        return self._resolve(force=True)

    def generate(self, system: str, transcript: str) -> str:
        model = self._resolve()
        last: Optional[Exception] = None
        deadline = time.monotonic() + 55
        for attempt in range(6):
            if time.monotonic() > deadline:
                break
            try:
                return self._call(model, system, transcript)
            except Exception as exc:
                msg = str(exc)
                if "404" in msg or "NOT_FOUND" in msg or "no longer available" in msg:
                    self._tried.add(model.replace("models/", ""))
                    model = self._resolve(force=True)
                    continue
                if any(t in msg for t in TRANSIENT):
                    last = exc
                    # Google's free tier answers 503 under load: wait, then try another model.
                    time.sleep(min(1.0 * (attempt + 1), 3))
                    model = self._next_model(model)
                    continue
                raise
        raise RuntimeError("Gemini stayed unavailable: %s" % (last,))

    def search(self, query: str) -> str:
        """Web search through Gemini's Google Search grounding."""
        from google.genai import types
        tool = types.Tool(google_search=types.GoogleSearch())
        last = None
        for attempt in range(3):
            try:
                return self._call(self._resolve(),
                                  "You are a search assistant. Answer with current facts and list "
                                  "source names or URLs. Be concise and factual.",
                                  query, tools=[tool])
            except Exception as exc:  # noqa: BLE001 - retried, then reported
                last = exc
                if not any(t in str(exc) for t in TRANSIENT):
                    raise
                time.sleep(1.5 * (attempt + 1))
                if attempt >= 1:
                    self._next_model(self._model or "")
        raise RuntimeError("search unavailable: %s" % (last,))


def _gemini_of(llm):
    """Unwrap a provider chain down to its Gemini provider, if it has one."""
    if hasattr(llm, "_resolve"):
        return llm
    for p in getattr(llm, "_providers", []) or []:
        if hasattr(p, "_resolve"):
            return p
    return None


def probe(llm) -> list:
    """Try each candidate model with a tiny call. Returns [{model, ok, error}]."""
    out = []
    llm = _gemini_of(llm)
    if llm is None or isinstance(llm, NoKeyLLM):
        return out
    candidates = [llm._resolve()] + list(getattr(llm, "_candidates", []))
    seen = set()
    for model in candidates:
        name = str(model).replace("models/", "")
        if not name or name in seen:
            continue
        seen.add(name)
        try:
            reply = llm._call(model, "You are a health check. Answer with one word.", "ping")
            out.append({"model": name, "ok": True, "reply": (reply or "")[:40]})
            llm._model = model
            llm._tried = {m for m in seen if m != name}
            log.info("model probe ok: %s", name)
            return out
        except Exception as exc:  # noqa: BLE001 - keep probing
            msg = str(exc)[:200]
            out.append({"model": name, "ok": False, "error": msg})
            log.warning("model probe failed: %s -> %s", name, msg)
            llm._tried.add(name)
    return out


def warmup() -> None:
    """Pick a model that actually answers, so the first user message does not fail."""
    llm = get_llm()
    if isinstance(llm, NoKeyLLM):
        log.error("GEMINI_API_KEY is not set: the bot cannot answer")
        return
    results = probe(llm)
    ok = [r for r in results if r["ok"]]
    if ok:
        log.info("warmup ok: using %s", ok[0]["model"])
    else:
        log.error("warmup failed: no candidate model answered: %s", results)


def get_llm() -> LLM:
    s = get_settings()
    global _cached
    if _cached is not None:
        return _cached
    if not s.gemini_api_key:
        # No Gemini key: still answer if any free fallback provider is configured.
        from .providers import build_chain

        chain = build_chain(None)
        _cached = chain if len(chain._providers) else NoKeyLLM()
        return _cached
    gemini = GeminiLLM(s.gemini_api_key, s.gemini_model)
    from .providers import build_chain

    _cached = build_chain(gemini)
    return _cached


_cached: Optional[GeminiLLM] = None
