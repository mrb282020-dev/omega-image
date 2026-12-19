"""Other model providers, so OMEGA is not tied to one API key.

All of them speak a simple chat-completions shape and are used only as fallbacks behind
Gemini. Each is optional: without its key it is skipped, and the chain behaves exactly as
before. Free tiers are rate-limited; the chain moves on when one of them refuses.
"""
import json
import logging
import os
import threading
import time
import urllib.request
from typing import Optional

from .config import get_settings

log = logging.getLogger("omega.providers")

# Some free APIs sit behind Cloudflare and reject requests without a real user agent.
USER_AGENT = "OMEGA/1.0 (+https://omega-ai-z5fx.onrender.com)"


class ProviderError(RuntimeError):
    pass


# 3.4.426 (Main 15:18): a leg is judged by the provider's own signal, not by our reading of
# the prose. finish_reason "stop" is the only thing that counts as a usable answer; "length"
# or a missing finish_reason means the body ended early, so the leg failed and the next one
# runs. The counts are exposed on the owner diag so a provider that never sets the field is
# visible instead of silently emptying the pool.
_FINISH = {}


def _note_finish(name: str, fr) -> None:
    key = "%s:%s" % (name, fr if fr is not None else "none")
    try:
        _FINISH[key] = int(_FINISH.get(key, 0)) + 1
    except Exception:  # noqa: BLE001 - a counter never breaks a call
        pass


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 60) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed hosts
            return json.loads(r.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001 - surfaced as ProviderError
        detail = ""
        try:
            detail = exc.read().decode()[:300]  # type: ignore[attr-defined]
        except Exception:
            pass
        raise ProviderError(f"{type(exc).__name__}: {exc} {detail}".strip()) from exc


CONV = threading.local()


def _sink_take():
    """3.5.331: this turn's live stream, if it has one and nobody has used it yet."""
    try:
        sink = getattr(CONV, "sink", None)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(sink, dict) or sink.get("q") is None or sink.get("used"):
        return None
    sink["used"] = True
    return sink


def _sink_push(sink, text) -> None:
    try:
        sink["loop"].call_soon_threadsafe(sink["q"].put_nowait, {"t": "chunk", "d": str(text)})
    except Exception:  # noqa: BLE001 - a token that cannot be sent never fails the answer
        pass


def _stream_sse(url: str, payload: dict, headers: dict, timeout: int, sink) -> str:
    """3.5.331: one streamed call, both wire shapes. Returns everything that arrived."""
    hdrs = dict(headers or {})
    hdrs["Accept"] = "text/event-stream"
    hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=hdrs)
    out = []
    raw_all = []
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            try:
                line = raw.decode("utf-8", "replace").strip()
            except Exception:  # noqa: BLE001
                continue
            if not line.startswith("data:"):
                continue
            pay = line[5:].strip()
            if not pay or pay == "[DONE]":
                continue
            try:
                d = json.loads(pay)
            except Exception:  # noqa: BLE001
                continue
            t = ""
            try:
                t = str(((d.get("choices") or [{}])[0].get("delta") or {}).get("content") or "")
            except Exception:  # noqa: BLE001
                t = ""
            if not t:
                try:
                    for cand in (d.get("candidates") or [])[:1]:
                        for part in ((cand.get("content") or {}).get("parts") or []):
                            t += str(part.get("text") or "")
                except Exception:  # noqa: BLE001
                    t = ""
            if t:
                out.append(t)
                _sink_push(sink, t)
    if not out:
        # 3.5.336: a leg that ignores stream: true answers with the whole JSON
        # body. Parse it instead of asking the same provider again.
        try:
            j = json.loads("".join(raw_all))
            txt = str((((j.get("choices") or [{}])[0].get("message") or {})
                       .get("content")) or "").strip()
            if not txt:
                txt = str(((j.get("result") or {}).get("response")) or "").strip()
            return txt
        except Exception:  # noqa: BLE001
            return ""
    return "".join(out)


def _conv_turns(limit: int = 16) -> list:
    """3.5.330: the last exchanges of this conversation, as (role, text).

    The provider layer used to send one system string and one user string, so every model
    saw a brand new chat on every turn. The conversation arrives here on a thread-local,
    set by the answer leg that owns it.
    """
    try:
        hist = getattr(CONV, "history", None) or []
    except Exception:  # noqa: BLE001 - no conversation is the old behaviour
        return []
    out = []
    for it in list(hist)[-limit:]:
        if not isinstance(it, dict):
            continue
        t = str(it.get("text") or "").strip()[:700]
        if not t:
            continue
        out.append(("assistant" if str(it.get("role")) in ("ai", "assistant") else "user", t))
    return out


def _messages(system: str, transcript: str) -> list:
    msgs = [{"role": "system", "content": system}]
    # a search leg is asked for a query, not for an answer: the conversation is noise there
    if not str(system or "").startswith("Answer with current facts"):
        for _role, _txt in _conv_turns():
            msgs.append({"role": _role, "content": _txt})
    msgs.append({"role": "user", "content": transcript})
    return msgs


def _gemini_contents(transcript: str) -> list:
    out = []
    for _role, _txt in _conv_turns():
        out.append({"role": "model" if _role == "assistant" else "user",
                    "parts": [{"text": _txt}]})
    out.append({"role": "user", "parts": [{"text": transcript}]})
    return out


class OpenAICompat:
    """Groq, OpenRouter and friends: POST /chat/completions with a bearer token."""

    name = "openai-compat"

    def __init__(self, name: str, url: str, api_key: str, model: str):
        self.name, self._url, self._key, self._model = name, url, api_key, model

    def generate(self, system: str, transcript: str) -> str:
        _sink = _sink_take()
        if _sink is not None:
            try:
                _txt = _stream_sse(self._url,
                                   {"model": self._model,
                                    "messages": _messages(system, transcript),
                                    "temperature": 0.7, "max_tokens": 2048, "stream": True},
                                   {"Authorization": "Bearer " + self._key}, 30, _sink)
                if str(_txt or "").strip():
                    log.info("%s streamed %d chars", self.name, len(_txt))
                    return _txt
            except Exception as exc:  # noqa: BLE001 - the whole-answer call below still runs
                log.warning("%s stream failed: %s", self.name, str(exc)[:160])
        try:
            data = _post_json(self._url,
                              {"model": self._model, "messages": _messages(system, transcript),
                               "temperature": 0.7, "max_tokens": 2048},
                              {"Authorization": "Bearer " + self._key})
        except Exception as exc:  # noqa: BLE001 - log the advice, never follow it
            # 3.4.284: OpenRouter answers a retired free model with "This model is unavailable
            # for free. The paid version is available now - use this slug instead: <id>". That
            # suggestion is a paid model. It is logged and ignored: a provider does not get to
            # decide that this service spends money.
            _t = str(exc)
            if "slug instead" in _t or "unavailable for free" in _t:
                log.warning("%s suggested a replacement model; ignored, not switching to a paid id: %s",
                            self.name, _t[:160])
            raise
        try:
            _ch = (data.get("choices") or [{}])[0]
            _fr = _ch.get("finish_reason")
            _txt = str((_ch.get("message") or {}).get("content") or "")
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"{self.name} returned an unexpected body: {str(data)[:200]}") from exc
        _note_finish(self.name, _fr)
        # 3.4.426 (Main 15:18): only "stop" is an answer. Anything else is a failed leg, so
        # the chain moves on rather than serving a body that stopped early.
        if str(_fr or "") != "stop":
            raise ProviderError(f"{self.name} finish_reason={_fr!r}: leg failed")
        return _txt

    def search(self, query: str) -> str:
        return self.generate("Answer with current facts and name your sources. Be concise.",
                             query)


# 3.4.295 (Main 04:40): the CloudflareAI provider is deleted, not just unplugged. Dead
# code in a file people read is a trap: it invites someone to wire it back to a credential
# that never worked. Re-add it only with a token and a model slug a real call has answered.


class GeminiKeys:
    """Gemini over REST with every key in the environment (separate Google projects have
    separate free quotas). Each key is tried in turn; a 429 on one moves to the next."""

    name = "gemini-pool"

    def __init__(self):
        keys = []
        for n in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"):
            k = (os.environ.get(n) or "").strip()
            if k and k not in keys:
                keys.append(k)
        self._keys = keys
        self._models = [m for m in dict.fromkeys(
            [os.environ.get("GEMINI_MODEL", "").strip(), "gemini-3.5-flash-lite",
             "gemini-3.1-flash-lite"]) if m]

    def generate(self, system: str, transcript: str) -> str:
        if not self._keys:
            raise ProviderError("gemini-pool has no key")
        errs = []
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": _gemini_contents(transcript),
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}}
        _sink = _sink_take()
        if _sink is not None:
            _sbody = {"systemInstruction": {"parts": [{"text": system}]},
                      "contents": _gemini_contents(transcript),
                      "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}}
            for model in self._models:
                for i, key in enumerate(self._keys):
                    _surl = ("https://generativelanguage.googleapis.com/v1beta/models/"
                             "%s:streamGenerateContent?alt=sse" % model)
                    try:
                        _txt = _stream_sse(_surl, _sbody, {"x-goog-api-key": key}, 30, _sink)
                        if str(_txt or "").strip():
                            log.info("gemini-pool streamed key%d %s", i + 1, model)
                            return _txt
                    except Exception as exc:  # noqa: BLE001 - next key, then the plain call
                        errs.append("key%d %s stream %s" % (i + 1, model, str(exc)[:60]))
        for model in self._models:
            for i, key in enumerate(self._keys):
                url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"
                       % model)
                try:
                    data = _post_json(url, body, {"x-goog-api-key": key}, timeout=30)
                    parts = (((data.get("candidates") or [{}])[0].get("content") or {})
                             .get("parts") or [])
                    text = "".join(str(p.get("text") or "") for p in parts).strip()
                    _cand = (data.get("candidates") or [{}])[0] or {}
                    _fr = _cand.get("finishReason") or _cand.get("finish_reason")
                    _note_finish(self.name, _fr)
                    if text and str(_fr or "") == "STOP":
                        log.info("gemini-pool answered with key%d %s", i + 1, model)
                        return text
                    if text:
                        # 3.4.426 (Main 15:18): MAX_TOKENS or any other finish reason is a
                        # failed leg, not an answer to serve.
                        errs.append("key%d %s finishReason=%s" % (i + 1, model, _fr))
                    else:
                        errs.append("key%d %s empty" % (i + 1, model))
                except Exception as exc:  # noqa: BLE001 - next key, next model
                    errs.append("key%d %s %s" % (i + 1, model, str(exc)[:60]))
        raise ProviderError("gemini-pool: " + "; ".join(errs)[:300])

    def search(self, query: str) -> str:
        return self.generate("Answer with current facts and name your sources. Be concise.",
                             query)


class ChainLLM:
    """Try each provider in order; the first one that answers wins."""

    def __init__(self, providers: list):
        self._providers = providers

    def _ordered(self):
        return [p for p in self._providers if p is not None]

    def generate(self, system: str, transcript: str) -> str:
        errors = []
        for provider in self._ordered():
            try:
                text = provider.generate(system, transcript)
                if text and text.strip():
                    if errors:
                        log.info("%s answered after %d fallback(s)", getattr(provider, "name", "provider"), len(errors))
                    return text
                errors.append(getattr(provider, "name", "provider") + ": empty")
            except Exception as exc:  # noqa: BLE001 - try the next provider
                log.warning("%s failed: %s", getattr(provider, "name", "provider"), str(exc)[:200])
                errors.append(getattr(provider, "name", "provider") + ": " + str(exc)[:120])
        raise RuntimeError("every model provider failed: " + " | ".join(errors))

    def search(self, query: str) -> str:
        for provider in self._ordered():
            if hasattr(provider, "search"):
                try:
                    return provider.search(query)
                except Exception as exc:  # noqa: BLE001
                    log.warning("%s search failed: %s", getattr(provider, "name", "provider"), str(exc)[:200])
        return ""


class HFSpaceLLM:
    """OMEGA's own open model, served from our free HF Space (Qwen2.5 on ZeroGPU).

    Gradio Spaces expose a REST call API: POST /gradio_api/call/<api_name> returns an
    event id, and GET .../<event_id> streams the result as server-sent events.
    """

    name = "omega-brain"

    def __init__(self, base_url: str, timeout: int = 75):
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def generate(self, system: str, transcript: str) -> str:
        start = _post_json(self._base + "/gradio_api/call/generate",
                           {"data": [system, transcript]}, {}, timeout=30)
        event_id = start.get("event_id")
        if not event_id:
            raise ProviderError("omega-brain did not accept the request: " + str(start)[:150])
        req = urllib.request.Request(self._base + "/gradio_api/call/generate/" + str(event_id))
        with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    payload = json.loads(line[5:].strip())
                except ValueError:
                    continue
                text = payload[0] if isinstance(payload, list) and payload else payload
                if isinstance(text, str) and text.strip():
                    return text.strip()
        raise ProviderError("omega-brain returned no text")


# --- smart router -----------------------------------------------------------
# Free tiers differ: Groq is very fast, Gemini writes better Arabic prose, the
# HF Space is our own model. Pick by task instead of one global order.

TASK_HINTS = {
    "code": ("كود", "برمجة", "بايثون", "دالة", "خطأ في", "code", "python", "function",
             "bug", "javascript", "sql", "api"),
    "write": ("اكتب", "رسالة", "مقال", "موضوع تعبير", "صياغة", "إيميل", "write", "essay",
              "email", "draft", "letter", "post"),
    "reason": ("احسب", "قارن", "حلل", "لماذا", "اشرح", "خطوة بخطوة", "compare", "explain",
               "calculate", "prove", "why", "derive"),
}

REVIEW_SYSTEM = (
    "You are a senior editor. Improve the draft answer: fix factual errors, tighten the "
    "structure, keep the same language and tone, and keep it no shorter than needed. "
    "Reply with the improved answer only, no commentary."
)


def classify(text: str) -> str:
    """Cheap task guess from the prompt itself; no extra model call."""
    t = (text or "").lower()
    for task, keys in TASK_HINTS.items():
        if any(k in t for k in keys):
            return task
    return "chat"


class RouterLLM:
    """Route each request to the provider that suits it, then fall back in order."""

    name = "router"

    def __init__(self, providers: list, prefer: dict, review: bool = True):
        self._providers = [p for p in providers if p is not None]
        self._prefer = prefer
        self._review = review

    def names(self) -> list:
        return [getattr(p, "name", "provider") for p in self._providers]

    def _ordered(self, task: str) -> list:
        names = self._prefer.get(task) or self._prefer.get("chat") or []
        ranked = []
        for n in names:
            ranked += [p for p in self._providers if getattr(p, "name", "") == n and p not in ranked]
        ranked += [p for p in self._providers if p not in ranked]
        return ranked

    def generate(self, system: str, transcript: str) -> str:
        task = classify(transcript)
        errors, answer, used = [], None, None
        for provider in self._ordered(task):
            pname = getattr(provider, "name", "provider")
            try:
                text = provider.generate(system, transcript)
                if text and text.strip():
                    answer, used = text.strip(), provider
                    if errors:
                        log.info("%s answered %s after %d fallback(s)", pname, task, len(errors))
                    break
                errors.append(pname + ": empty")
            except Exception as exc:  # noqa: BLE001 - try the next provider
                log.warning("%s failed (%s): %s", pname, task, str(exc)[:200])
                errors.append(pname + ": " + str(exc)[:120])
        if answer is None:
            raise RuntimeError("every model provider failed: " + " | ".join(errors))

        # Hard tasks get a second pair of eyes from a different provider.
        if self._review and task in ("write", "reason") and len(answer) > 200:
            critic = next((p for p in self._ordered(task) if p is not used), None)
            if critic is not None:
                try:
                    better = critic.generate(REVIEW_SYSTEM,
                                             "User request:\n" + transcript +
                                             "\n\nDraft answer:\n" + answer)
                    if better and len(better.strip()) > max(120, int(len(answer) * 0.6)):
                        log.info("%s reviewed the %s answer", getattr(critic, "name", "?"), task)
                        answer = better.strip()
                except Exception as exc:  # noqa: BLE001 - review is a bonus
                    log.warning("review by %s failed: %s", getattr(critic, "name", "?"), str(exc)[:150])
        return answer

    def search(self, query: str) -> str:
        for provider in self._providers:
            if hasattr(provider, "search"):
                try:
                    return provider.search(query)
                except Exception as exc:  # noqa: BLE001
                    log.warning("%s search failed: %s", getattr(provider, "name", "?"), str(exc)[:200])
        return ""


# 3.4.284: the ids we are allowed to ask OpenRouter for. Checked against its live catalogue
# (464 models, 16 with prompt and completion priced at 0). A model id from anywhere else is
# refused: a provider must never be able to move this service onto a paid model by answering
# "use this slug instead", and the setting must not drift there either.
OR_FREE_IDS = ("openrouter/free", "google/gemma-4-31b-it:free",
               "nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-26b-a4b-it:free",
               "nvidia/nemotron-3.5-lightning:free")

# 3.5.039 (Main 14:00): privacy, not performance. An OpenRouter leg does not speak for the
# models it routes to: their policy says some model providers train on inputs and outputs and
# that the ones which do not are labelled. So the leg is allowed only for a model whose own
# label says it does not train on what it is sent, read from OpenRouter's own catalogue - the
# same place its pricing comes from - never guessed from a model's name. No label means no leg:
# a customer's prompt is not something to send somewhere that might learn from it because the
# leg happened to be fast. The read is cached and runs off the request path, and the leg starts
# OUT until a read succeeds, so an outage can only remove the leg, never quietly allow it.
OR_PRIVACY = {"state": "unchecked", "why": "the catalogue has not been read yet", "allowed": [],
              "label_found": False, "checked_at": 0.0, "models": {}}
_OR_PRIVACY_LOCK = threading.Lock()


def _get_json(url: str, headers: dict, timeout: int = 12) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed hosts
        return json.loads(r.read().decode() or "{}")


def _or_training_labels(obj, found=None):
    """Every boolean label whose key says training, anywhere in one catalogue answer."""
    if found is None:
        found = []
    try:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, bool) and "train" in str(k).lower():
                    found.append(bool(v))
                else:
                    _or_training_labels(v, found)
        elif isinstance(obj, list):
            for v in obj:
                _or_training_labels(v, found)
    except Exception:  # noqa: BLE001 - a scanner never breaks a call
        pass
    return found


def _or_model_verdict(mid: str):
    """(allowed, why, labelled) for one model id, from OpenRouter's own endpoint catalogue."""
    key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    hdrs = {"Accept": "application/json"}
    if key:
        # The account's own view is the one that counts, so the key is used when there is one.
        hdrs["Authorization"] = "Bearer " + key
    try:
        data = _get_json("https://openrouter.ai/api/v1/models/" + mid + "/endpoints", hdrs)
    except Exception as exc:  # noqa: BLE001 - an unreadable label is a missing label
        return False, "catalogue read failed: %s" % type(exc).__name__, False
    eps = ((data or {}).get("data") or {}).get("endpoints") or []
    if not eps:
        return False, "no endpoint listed, so nothing to label", False
    labelled, training = 0, 0
    for ep in eps:
        labs = _or_training_labels(ep, [])
        if not labs:
            return False, "endpoint %s carries no training label" % (ep.get("provider_name") or "?"), False
        labelled += 1
        if any(labs):
            training += 1
    if training:
        return False, "%d of %d endpoints are labelled as training" % (training, labelled), True
    return True, "all %d endpoints labelled not-training" % labelled, True


def _or_privacy_read() -> dict:
    """Read the label for every id this service is allowed to ask for."""
    out = {"state": "no_key", "why": "OPENROUTER_API_KEY is not set", "allowed": [],
           "label_found": False, "checked_at": time.time(), "models": {}}
    if not (os.environ.get("OPENROUTER_API_KEY") or "").strip():
        return out
    allowed, models, labelled_any = [], {}, False
    for mid in OR_FREE_IDS:
        ok, why, labelled = _or_model_verdict(mid)
        models[mid] = {"allowed": bool(ok), "why": why}
        labelled_any = bool(labelled_any or labelled)
        if ok:
            allowed.append(mid)
    out["allowed"] = allowed
    out["label_found"] = labelled_any
    out["models"] = models
    if allowed:
        out["state"] = "in"
        out["why"] = "%d of %d ids are labelled not-training" % (len(allowed), len(OR_FREE_IDS))
    elif not labelled_any:
        out["state"] = "no_label"
        out["why"] = "the catalogue carries no per-model training label, so the leg is out"
    else:
        out["state"] = "all_training"
        out["why"] = "every labelled id trains on what it is sent"
    return out


def or_privacy_state() -> dict:
    with _OR_PRIVACY_LOCK:
        return dict(OR_PRIVACY)


def or_privacy_allowed() -> list:
    """The ids the leg may ask for right now. Empty means the leg is out."""
    with _OR_PRIVACY_LOCK:
        return list(OR_PRIVACY.get("allowed") or [])


def or_privacy_loop() -> None:
    """Read the labels at boot and every six hours; the leg stays out until one succeeds."""
    while True:
        try:
            fresh = _or_privacy_read()
            with _OR_PRIVACY_LOCK:
                OR_PRIVACY.clear()
                OR_PRIVACY.update(fresh)
            log.info("openrouter privacy state=%s why=%s allowed=%d",
                     fresh.get("state"), str(fresh.get("why"))[:160], len(fresh.get("allowed") or []))
        except Exception as exc:  # noqa: BLE001 - a failed read only removes the leg
            with _OR_PRIVACY_LOCK:
                OR_PRIVACY.update({"state": "read_failed", "why": type(exc).__name__,
                                   "allowed": [], "checked_at": time.time()})
            log.warning("openrouter privacy read failed: %s", type(exc).__name__)
        time.sleep(6 * 3600)

# 3.4.284: the llama ids are gone from Groq (404 model_not_found); the gpt-oss family is what it
# serves. Anything else that reaches us is stale and gets replaced, with one log line saying so.
# 3.4.421 (Main 14:16): gpt-oss-20b and qwen3.8-27b were rejected by Groq on a key that had
# just answered with gpt-oss-120b, so the id list, not the key, was wrong. These are the chat
# ids on Groq's own models page today; the proven one leads every leg until the others are
# proved with a real completion.
# 3.4.421: read back through /selftest/diag so "the file reached the server" is checkable
# instead of assumed. The overlay file and the packaged module are two files with two names.
OVERLAY_BUILD = "3.4.421"


GROQ_OK_IDS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "openai/gpt-oss-safeguard-20b",
               "qwen/qwen3-32b", "qwen/qwen3.6-27b", "qwen/qwen3.8-27b",
               "meta-llama/llama-4-scout-17b-16e-instruct",
               "moonshotai/kimi-k2-instruct")
# 3.4.446 (Main 16:51): qwen/qwen3.8-27b answers on the existing Groq key - 200, 0.37s, 25
# tokens, with its own 1,000 requests/day and 8,000 tokens/minute, and no card. It was not on
# this list, so every request for it was silently replaced by gpt-oss-120b: two legs on one
# model, one 200,000 TPD cap spent twice, and a fresh bucket behind a tuple.


def _free_or_default(wanted, allowed, default, provider):
    w = str(wanted or "").strip()
    if w in allowed:
        return w
    if w:
        log.warning("%s model %r is not on the free list, using %s instead", provider, w, default)
    return default


def build_chain(gemini):
    """Build the routed provider set: own model, Groq, OpenRouter, Gemini."""
    s = get_settings()
    own = HFSpaceLLM(s.hf_space_url) if s.hf_space_url else None
    groq_model = _free_or_default(s.groq_model, GROQ_OK_IDS, "openai/gpt-oss-120b", "groq")
    # 3.4.421: the fast leg now leads with the id a real completion proved, because the 20b id
    # that used to sit here was rejected and took the whole Groq leg to cooling with it.
    groq_fast = _free_or_default(os.environ.get("GROQ_MODEL_FAST", "openai/gpt-oss-120b"),
                                 GROQ_OK_IDS, "openai/gpt-oss-120b", "groq-fast")

    big, fast = [], []
    if s.groq_api_key:
        big.append(OpenAICompat("groq", "https://api.groq.com/openai/v1/chat/completions",
                                s.groq_api_key, groq_model))
        fast.append(OpenAICompat("groq-fast", "https://api.groq.com/openai/v1/chat/completions",
                                 s.groq_api_key, groq_fast))
    if s.openrouter_api_key:
        # 3.5.039 (Main 14:00): only ids whose own label says they do not train on inputs.
        _or_ids = or_privacy_allowed()
        if _or_ids:
            big.append(OpenAICompat("openrouter", "https://openrouter.ai/api/v1/chat/completions",
                                    s.openrouter_api_key,
                                    _free_or_default(s.openrouter_model, tuple(_or_ids),
                                                     _or_ids[0], "openrouter")))
        else:
            _ors = or_privacy_state()
            log.warning("openrouter leg out: %s", str(_ors.get("why") or _ors.get("state"))[:160])

    # 3.4.421 (Main 14:16): the OMEGA router, our own Cloudflare Worker, is a leg like any
    # other. It has its own provider quotas behind one bearer token, so it is the one that can
    # still answer when every in-process key is cooling. It is never first: the two legs it can
    # really serve today include llama-3.2-3b, which is weak in Arabic, so it sits behind
    # gemini-pool and answers only when the better legs are dry.
    _router_key = (os.environ.get("ROUTER_TOKEN") or os.environ.get("OMEGA_ROUTER_TOKEN") or "").strip()
    if _router_key:
        big.append(OpenAICompat("omega-router",
                                "https://omega-router.omar-services-eg.workers.dev/v1/chat/completions",
                                _router_key, os.environ.get("ROUTER_MODEL", "omega-auto")))
    providers = big + fast + [GeminiKeys(), gemini]
    if own is not None:
        providers.append(own)
    # 3.4.327: DOS AI joins only as the last resort. It is the free $5 credit on DOS's own
    # endpoint, so it sits behind every other leg and never becomes the brain.
    dos_key = (os.environ.get("DOS_API_KEY") or "").strip()
    if dos_key:
        providers.append(OpenAICompat("dos", "https://api.dos.ai/v1/chat/completions",
                                      dos_key, "dos-ai"))

    # 3.4.295 (Main 04:39): Cloudflare is out of every chain. Its pool call answered 401
    # "Authentication error" on the model slug and its chat call had spent its free neurons.
    prefer = {
        "chat": ["groq-fast", "gemini-pool", "omega-router", "groq", "openrouter", "gemini", "omega-brain"],
        "write": ["groq", "gemini-pool", "omega-router", "gemini", "openrouter", "omega-brain"],
        "reason": ["groq", "gemini-pool", "omega-router", "gemini", "openrouter", "omega-brain"],
        "code": ["groq", "gemini-pool", "omega-router", "openrouter", "gemini", "omega-brain"],
    }
    if s.hf_space_first:
        for k in prefer:
            prefer[k] = ["omega-brain"] + [n for n in prefer[k] if n != "omega-brain"]
    # 3.4.327: DOS is appended last to every route, never promoted.
    for k in prefer:
        prefer[k] = [n for n in prefer[k] if n != "dos"] + ["dos"]
    review = os.environ.get("ROUTER_REVIEW", "1") not in ("0", "false", "False")
    return RouterLLM(providers, prefer, review=review)