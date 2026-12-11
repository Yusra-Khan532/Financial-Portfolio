"""The HTTP call to each provider kind (Part 23, docs/WORLD.md), and how a 429 or quota error is told apart from any other failure.

Three request shapes cover the providers: the chat-completions shape (Groq, Workers AI, SambaNova, OpenRouter), Gemini's generateContent, and the
Messages API of FinLit AI's engine. The address comes from providers.KINDS and the key from the server's environment; the model id from the
provider table (Console data). Calls go through netguard.PinnedTransport (public addresses only), with FinLit's User-Agent, no redirects and a
time-out. Prompts and answers are never logged: a prompt may hold member text.

A QuotaError (429, 402, or an error that names a quota or rate limit) moves the call to the next provider; it is never retried on the same one.
`daily` says whether the provider's day is spent (Gemini's quotaId names PerDay; Groq's message names requests per day; a Retry-After over an
hour); otherwise the provider rests for Retry-After seconds. Gemini's `quotaValue`, when present, is read and passed on.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional
from urllib.parse import quote

import httpx
from .. import jsonx
from .. import netguard
from .providers import Kind

UA = "FinLit (finlitventures.com) AI router"
TIMEOUT_S = 30.0


@dataclass
class Prompt:
    system: str
    user: str
    max_tokens: int = 800
    json: bool = True
    temperature: float = 0.2


@dataclass
class Reply:
    text: str
    status: int
    headers: Dict[str, str] = field(default_factory=dict)
    usage: Dict[str, int] = field(default_factory=dict)      # {"in": prompt tokens, "out": answer tokens} when the provider says (Part 13b)


class ProviderError(Exception):
    def __init__(self, detail: str, status: Optional[int] = None):
        super().__init__(detail)
        self.detail, self.status = detail, status


class QuotaError(ProviderError):
    def __init__(self, detail: str, status: Optional[int] = None, daily: bool = False, retry_after: Optional[float] = None,
                 quota_value: Optional[int] = None):
        super().__init__(detail, status)
        self.daily, self.retry_after, self.quota_value = daily, retry_after, quota_value


def make_http() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=netguard.PinnedTransport(), timeout=TIMEOUT_S, follow_redirects=False, headers={"User-Agent": UA})


def _retry_after(headers: Mapping[str, str], body: Any) -> Optional[float]:
    v = headers.get("retry-after")
    if v:
        try:
            return float(v)
        except ValueError:
            pass
    for d in _details(body):      # Gemini: google.rpc.RetryInfo {"retryDelay": "33s"}
        rd = d.get("retryDelay")
        if isinstance(rd, str) and rd.endswith("s"):
            try:
                return float(rd[:-1])
            except ValueError:
                pass
    return None


def _details(body: Any) -> List[Dict[str, Any]]:
    err = body.get("error") if isinstance(body, dict) else None
    det = err.get("details") if isinstance(err, dict) else None
    return [d for d in det if isinstance(d, dict)] if isinstance(det, list) else []


def _message(body: Any, text: str) -> str:
    if isinstance(body, dict):
        e = body.get("error")
        if isinstance(e, dict) and e.get("message"):
            return str(e["message"])
        if isinstance(e, str):
            return e
        if isinstance(body.get("errors"), list) and body["errors"]:
            first = body["errors"][0]
            return str(first.get("message") if isinstance(first, dict) else first)
        if body.get("message"):
            return str(body["message"])
    return text[:200]


def classify(status: int, headers: Mapping[str, str], text: str) -> ProviderError:
    """The error for a failed answer: QuotaError for a 429, a 402, or a 403/400 whose message names a quota; ProviderError for anything else."""
    h = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    try:
        body = jsonx.loads(text) if text else None
    except jsonx.JSONDecodeError:
        body = None
    msg = _message(body, text or "")
    low = msg.lower()
    quota_words = ("quota" in low or "rate limit" in low or "rate_limit" in low or "resource_exhausted" in low or "exhausted" in low
                   or "neurons" in low or "daily limit" in low)
    if status in (429, 402) or (status in (400, 403) and quota_words):
        quota_value = None
        per_day = False
        for d in _details(body):
            for v in d.get("violations") or []:
                qid = str(v.get("quotaId") or v.get("quotaMetric") or "")
                if "PerDay" in qid or "per_day" in qid.lower():
                    per_day = True
                qv = v.get("quotaValue")
                if qv is not None:
                    try:
                        quota_value = int(qv)
                    except (TypeError, ValueError):
                        pass
        ra = _retry_after(h, body)
        if "per day" in low or "(rpd)" in low or "requests per day" in low or "daily" in low or status == 402:
            per_day = True
        if ra is not None and ra > 3600:
            per_day = True
        detail = f"HTTP {status}: {msg[:160]}" + (f" (the provider's limit: {quota_value})" if quota_value is not None else "")
        return QuotaError(detail, status, daily=per_day, retry_after=ra, quota_value=quota_value)
    return ProviderError(f"HTTP {status}: {msg[:160]}", status)


def _request(kind: Kind, model: str, prompt: Prompt, env: Mapping[str, str]) -> tuple:
    key = str(env.get(kind.keys[0], "")).strip()
    if kind.style == "openai":
        base = kind.base.format(account=quote(str(env.get("CLOUDFLARE_ACCOUNT_ID", "")).strip(), safe="")) if "{account}" in kind.base else kind.base
        body: Dict[str, Any] = {"model": model, "messages": [{"role": "system", "content": prompt.system}, {"role": "user", "content": prompt.user}],
                                "max_tokens": prompt.max_tokens, "temperature": prompt.temperature}
        if prompt.json and kind.json_mode:
            body["response_format"] = {"type": "json_object"}
        return f"{base}/chat/completions", {"Authorization": f"Bearer {key}"}, body
    if kind.style == "gemini":
        cfg: Dict[str, Any] = {"temperature": prompt.temperature, "maxOutputTokens": prompt.max_tokens}
        if prompt.json:
            cfg["responseMimeType"] = "application/json"
        body = {"systemInstruction": {"parts": [{"text": prompt.system}]}, "contents": [{"role": "user", "parts": [{"text": prompt.user}]}],
                "generationConfig": cfg}
        return f"{kind.base}/models/{quote(model, safe='-._')}:generateContent", {"x-goog-api-key": key}, body
    if kind.style == "anthropic":
        body = {"model": model, "max_tokens": prompt.max_tokens, "system": prompt.system, "messages": [{"role": "user", "content": prompt.user}]}
        return f"{kind.base}/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"}, body
    raise ProviderError("Its client is not built yet")


def _text(kind: Kind, body: Any) -> str:
    if kind.style == "openai":
        return str(((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
    if kind.style == "gemini":
        cands = body.get("candidates") or []
        if not cands:
            reason = (body.get("promptFeedback") or {}).get("blockReason")
            raise ProviderError(f"No answer{': blocked (' + str(reason) + ')' if reason else ''}")
        return "".join(str(p.get("text") or "") for p in ((cands[0].get("content") or {}).get("parts") or []))
    return "".join(str(b.get("text") or "") for b in (body.get("content") or []) if isinstance(b, dict) and b.get("type", "text") == "text")


def _int(v: Any) -> Optional[int]:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def usage_of(kind: Kind, body: Any) -> Dict[str, int]:
    """The tokens the provider says the call used: {"in": n, "out": n}, or {} when it gives none (Part 13b records them per report)."""
    if not isinstance(body, dict):
        return {}
    if kind.style == "openai":
        u = body.get("usage") or {}
        a, b = _int(u.get("prompt_tokens")), _int(u.get("completion_tokens"))
    elif kind.style == "gemini":
        u = body.get("usageMetadata") or {}
        a, b = _int(u.get("promptTokenCount")), _int(u.get("candidatesTokenCount"))
    else:
        u = body.get("usage") or {}
        a, b = _int(u.get("input_tokens")), _int(u.get("output_tokens"))
    return {"in": a, "out": b or 0} if a is not None else {}


async def complete(http: httpx.AsyncClient, kind: Kind, model: str, prompt: Prompt, env: Mapping[str, str]) -> Reply:
    """One call. Returns the answer's text and headers, or raises QuotaError / ProviderError (never retried here)."""
    url, headers, body = _request(kind, model, prompt, env)
    try:
        r = await http.post(url, content=jsonx.dumps(body), headers={**headers, "Content-Type": "application/json"})
    except httpx.TimeoutException:
        raise ProviderError("No answer in time") from None
    except httpx.HTTPError as e:
        raise ProviderError(f"No answer: {type(e).__name__}") from None
    hdrs = {k.lower(): v for k, v in r.headers.items()}
    if r.status_code >= 400:
        raise classify(r.status_code, hdrs, r.text)
    try:
        data = jsonx.loads(r.content)
    except jsonx.JSONDecodeError:
        raise ProviderError(f"HTTP {r.status_code}: the answer was not JSON") from None
    text = _text(kind, data if isinstance(data, dict) else {})
    if not text.strip():
        raise ProviderError("An empty answer")
    return Reply(text=text, status=r.status_code, headers=hdrs, usage=usage_of(kind, data))
