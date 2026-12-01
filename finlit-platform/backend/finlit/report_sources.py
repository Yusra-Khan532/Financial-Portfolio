"""Part 13R: one company's report data from each source, for the report PDFs (finlit/report_pdf.py).

Both paths load the same bundle (finedge.fetch_bundle: the same requests, the same consolidated -> standalone fallback) and build it with the same
normalizers (snapshot.build, with one `now`), so the source is the only difference:
  * FinEdge: FinEdge itself (routed=False: never the platform, never the stored copy), as the website's reports are built today;
  * the platform: PlatformOnlyClient asks only data.finlitventures.com/compat/finedge/v1 (finlit/dataplatform.py) and records each answer's status
    and X-FDP-Source (platform / finedge-copy / mixed). It never falls back to FinEdge or to FinLit's stored copy.
Nothing here writes: no snapshot is saved, no cache or queue is touched, and the website's own reports are left as they are. The worker's extras
(the Upstox supplement, the exchange's daily candles, the peers' names from the database) are left out on both paths for the same reason."""
from __future__ import annotations

import gc
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

import httpx

from . import dataplatform as dp
from . import snapshot
from .finedge import FinEdgeClient, FinEdgeError, bundle_requests

log = logging.getLogger("finlit.report_sources")

PLATFORM_REPORT_TIMEOUT = httpx.Timeout(30.0, connect=5.0, pool=30.0)   # a job, not a visitor: the platform gets time to answer

# which bundle parts feed each report section (the website's section ids, lib/sectionNav.ts), for the X-FDP-Source shown beside each heading
SECTION_INPUTS: Dict[str, Tuple[str, ...]] = {
    "header": ("profile", "quote", "ratios_pr", "ratios_le", "basic", "annual_price_ratios", "daily_price_ratios", "pl_annual", "bs_annual"),
    "business": ("profile", "quote"),
    "notes": ("pl_annual", "bs_annual", "cf_annual", "ratios_pr", "ratios_le", "ratios_li", "ratios_ef", "growth", "basic"),
    "price": ("quote", "daily_quotes", "dividends", "corporate_actions"),
    "quarter": ("pl_quarterly",),
    "financials": ("pl_annual", "bs_annual", "cf_annual", "pl_quarterly"),
    "segments": ("segments",),
    "ratios": ("ratios_pr", "ratios_le", "ratios_li", "ratios_ef", "growth", "basic", "annual_price_ratios", "daily_price_ratios", "pl_annual",
               "bs_annual", "cf_annual"),
    "dividends": ("dividends", "corporate_actions", "quote", "ratios_pr"),
    "ownership": ("shareholding",),
    "peers": ("peers",),
}


def req_key(path: str, params: Optional[Dict[str, Any]]) -> str:
    """The request's path and sorted parameters (no key: the platform's key travels in a header, FinEdge's token is dropped)."""
    p = {k: v for k, v in (params or {}).items() if k != "token"}
    return path + ("?" + "&".join(f"{k}={p[k]}" for k in sorted(p)) if p else "")


class _NoNetwork(httpx.AsyncBaseTransport):
    """The FinEdge client inside PlatformOnlyClient: any call through it is a bug, never a FinEdge request."""

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:   # pragma: no cover - only reached by a bug
        raise RuntimeError("the platform report never asks FinEdge")


class DailyLimit(RuntimeError):
    """FinEdge said its daily limit is reached: the report run stops at once (the limit is shared with the website's visitors)."""


class ReportFinEdgeClient(FinEdgeClient):
    """FinEdge for the report job: never routed, no retry of its own, waits cut to 20 s, and no request at all once FinEdge says its daily limit is reached
    (finedge_capture.limit_message, the capture's own rule)."""

    def __init__(self, settings: Any, transport: Optional[httpx.AsyncBaseTransport] = None):
        super().__init__(settings, transport=transport, routed=False)
        self.limit_hit: Optional[str] = None

    async def get(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10, retries: int = 3, low: bool = False,
                  max_wait: Optional[float] = None) -> Any:
        if self.limit_hit:
            raise FinEdgeError(dp.log_path(path), 429, "FinEdge's daily limit was reached in this run")
        try:
            # no retry here: fetch_bundle asks once more for the parts that failed, and a daily-limit answer is never asked twice
            return await super().get(path, params, timeout, retries=0, low=low, max_wait=20.0 if max_wait is None else max_wait)
        except FinEdgeError as exc:
            from .finedge_capture import limit_message
            said = limit_message(str(exc), exc.status)
            if said:
                self.limit_hit = said
            raise


class PlatformOnlyClient(FinEdgeClient):
    """fetch_bundle() and everything in it, with each request answered by the FinLit Data platform only. 200: its answer (an empty one included,
    as FinEdge's empty answer); 404: FinEdge's 'no such data'; anything else (422 cannot answer exactly, 5xx, a timeout): a failed part."""

    def __init__(self, settings: Any, inner: Optional[httpx.AsyncBaseTransport] = None):
        super().__init__(settings, transport=_NoNetwork(), routed=False)
        self._pc = dp.platform_client(settings, inner)
        self._pc.timeout = PLATFORM_REPORT_TIMEOUT
        self.answers: Dict[str, Dict[str, Any]] = {}

    async def get(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10, retries: int = 3, low: bool = False,
                  max_wait: Optional[float] = None) -> Any:
        self.calls += 1
        status, payload, source = await dp.ask_platform_full(self._pc, path, params)
        self.answers[req_key(path, params)] = {"status": status, "source": source}
        if status == 200 and payload is not None:
            return payload
        if status == 404:
            raise FinEdgeError(dp.log_path(path), 404, "not on the platform")
        raise FinEdgeError(dp.log_path(path), status or 503, "the platform could not answer")

    async def aclose(self) -> None:
        await self._pc.aclose()
        await super().aclose()

    async def fetch_exact(self, symbol: str, statement: str) -> Dict[str, Any]:
        """The bundle on exactly this basis: no consolidated -> standalone fallback and no stale-basis switch, so the comparison never sets the
        platform's standalone figures against FinEdge's consolidated ones. A busy platform's dropped parts are asked once more."""
        symbol = symbol.strip().upper()
        requests = bundle_requests(symbol, statement)
        bundle, errors = await self._fetch_many(requests)
        dropped = [k for k, why in errors.items() if why != "404"]
        if dropped:
            again, still = await self._fetch_many({k: requests[k] for k in dropped})
            bundle.update({k: v for k, v in again.items() if v is not None})
            errors = {**{k: v for k, v in errors.items() if k not in dropped}, **still}
        bundle.update(symbol=symbol, statement=statement, requestedStatement=statement, errors=errors)
        return bundle


def part_answers(bundle: Dict[str, Any], answers: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Each bundle part's platform answer (status, X-FDP-Source), on the basis the bundle settled on."""
    out: Dict[str, Dict[str, Any]] = {}
    for key, (path, params, _t) in bundle_requests(bundle["symbol"], bundle.get("statement") or "consolidated").items():
        a = answers.get(req_key(path, params))
        if a is not None:
            out[key] = {"status": a.get("status"), "source": dp.redact_secrets(a.get("source"))[:40] if a.get("source") else None}
    return out


def section_sources(parts: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Per report section: 'platform' when every input the platform answered came from the platform, 'finedge-copy' when every one came from its
    FinEdge copy, else 'mixed' (with the parts behind each); 'no answer' when the platform answered none of them."""
    out: Dict[str, Dict[str, Any]] = {}
    for sec, keys in SECTION_INPUTS.items():
        by: Dict[str, List[str]] = {}
        for k in keys:
            a = parts.get(k)
            if not a:
                continue
            src = a.get("source") if a.get("status") == 200 else "no answer"
            by.setdefault(src or "not sent", []).append(k)
        answered = {s for s in by if s != "no answer"}
        if not answered:
            label = "no answer"
        elif len(answered) == 1:                       # platform, finedge-copy, mixed (the platform's own word), or "not sent"
            label = next(iter(answered))
        else:
            label = "mixed"
        if label != "no answer" and "no answer" in by:
            label = "mixed"
        out[sec] = {"source": label, "parts": by}
    return out


def data_dates(sections: Dict[str, Any]) -> Dict[str, Optional[str]]:
    s = sections.get("summary") or {}
    dq = s.get("dataQuality") or {}
    return {"price": (s.get("quote") or {}).get("asOf") or dq.get("priceAsOf"), "fundamentals": dq.get("fundamentalsAsOf")}


async def finedge_report(settings: Any, symbol: str, statement: str, now: datetime, client: Optional[FinEdgeClient] = None) -> Dict[str, Any]:
    own = client is None
    client = client or ReportFinEdgeClient(settings)
    try:
        bundle = await client.fetch_bundle(symbol, statement)
    finally:
        if own:
            await client.aclose()
    if getattr(client, "limit_hit", None):
        raise DailyLimit(f"FinEdge's daily limit is reached ({client.limit_hit}); the PDFs are made again after it resets")
    return _built(bundle, now, "FinEdge", None)


async def platform_report(settings: Any, symbol: str, statement: str, now: datetime, inner: Optional[httpx.AsyncBaseTransport] = None) -> Dict[str, Any]:
    """The platform's report on exactly `statement` (the basis FinEdge's report settled on)."""
    client = PlatformOnlyClient(settings, inner)
    try:
        bundle = await client.fetch_exact(symbol, statement)
    finally:
        await client.aclose()
    parts = part_answers(bundle, client.answers)
    return _built(bundle, now, "FinLit Data Platform", parts)


def _built(bundle: Dict[str, Any], now: datetime, source: str, parts: Optional[Dict[str, Dict[str, Any]]]) -> Dict[str, Any]:
    sections = snapshot.build(bundle, now=now)
    sections = {k: v for k, v in sections.items() if not k.startswith("price-") or k == "price-1Y"}   # no charts; 1Y for the price section's figures
    out = {"source": source, "symbol": bundle["symbol"], "statement": bundle.get("statement"), "requestedStatement": bundle.get("requestedStatement"),
           "basisChoice": bundle.get("basisChoice"), "errors": dict(bundle.get("errors") or {}), "sections": sections, "dates": data_dates(sections),
           "parts": parts, "sectionSources": section_sources(parts) if parts is not None else None,
           "bundle": {k: bundle.get(k) for k in ("profile", "quote", "pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "ratios_pr", "ratios_le",
                                                 "basic", "annual_price_ratios", "shareholding", "dividends", "corporate_actions", "segments", "peers")
                      if bundle.get(k) is not None},
           "statementUsed": bundle.get("statement")}
    return out


def release(*reports: Dict[str, Any]) -> None:
    """Drop the raw bundles once compared (the server has 2 GB; one company at a time)."""
    for r in reports:
        r.pop("bundle", None)
    gc.collect()


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def bases(statement: str) -> Iterable[str]:
    return ("consolidated", "standalone") if statement == "both" else (statement,)
