"""Task #923: the companies' Reg 33 results in XBRL, the second text source for filings whose PDF text cannot be read by rules
(docs/finlit-ai/RESULTS-READER.md, "XBRL").

The coordinator's conditions (22 Dec 2026):
- Only routes that already exist: the earnings Fetcher (exchange hosts, robots.txt obeyed, its request budget, the documented relay only when the
  exchange refuses this server's address). No new host or route. The run stops at the first refusal (403, 429, a reset), and says so.
- XBRL figures pass the same ties and map to the same row contract; an unknown tag is dropped and counted.
- XBRL and the PDF must agree line by line on the companies whose PDF reads cleanly before either is relied on.

This module holds:
- `probe()`: read-only proof that the route reaches the filings. For each company it asks NSE's results list once, takes the newest
  XBRL link and fetches that one file, and reports what came back: status, size, the tags it carries and a short sample of facts. It writes
  nothing to the database or the cache.
- `facts()`: a pure parser of an XBRL instance, giving every numeric fact with its context's period, its decimals and its unit.
"""
from __future__ import annotations

import re
import time
from defusedxml import ElementTree as DET   # an exchange file: entity expansion and external references refused
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

NSE_RESULTS = "https://www.nseindia.com/api/corporates-financial-results"
NSE_RESULTS_PAGE = "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"
MAX_XBRL_BYTES = 6 * 1024 * 1024
_XML_LINK = re.compile(r"^https://[^\s\"']+\.xml$", re.I)


# ------------------------------------------------------------------------------------------------ the parser (pure)
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _day(text: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return None


def facts(xml: bytes) -> Dict[str, Any]:
    """Every numeric fact of an XBRL instance: [{tag, context, start, end, instant, decimals, unit, value, dims}], plus the contexts and the
    count of facts that were not numbers. Pure."""
    root = DET.fromstring(xml)
    contexts: Dict[str, Dict[str, Any]] = {}
    units: Dict[str, str] = {}
    for el in root:
        name = _local(el.tag)
        if name == "context":
            cid = el.get("id") or ""
            per = next((c for c in el if _local(c.tag) == "period"), None)
            start = end = instant = None
            if per is not None:
                for p in per:
                    pn = _local(p.tag)
                    if pn == "startDate":
                        start = _day(p.text)
                    elif pn == "endDate":
                        end = _day(p.text)
                    elif pn == "instant":
                        instant = _day(p.text)
            dims = sorted(f"{(m.get('dimension') or '').split(':')[-1]}={(m.text or '').strip()}" for m in el.iter() if _local(m.tag) == "explicitMember")
            contexts[cid] = {"start": start, "end": end, "instant": instant, "dims": dims}
        elif name == "unit":
            measures = [(m.text or "").strip() for m in el.iter() if _local(m.tag) == "measure"]
            units[el.get("id") or ""] = "/".join(measures)
    out: List[Dict[str, Any]] = []
    text_facts = 0
    for el in root:
        cref = el.get("contextRef")
        if not cref:
            continue
        raw = (el.text or "").strip()
        try:
            value = float(raw)
        except ValueError:
            text_facts += 1
            continue
        ctx = contexts.get(cref, {})
        out.append({"tag": _local(el.tag), "context": cref, "start": ctx.get("start"), "end": ctx.get("end"), "instant": ctx.get("instant"),
                    "dims": ctx.get("dims") or [], "decimals": el.get("decimals"), "unit": units.get(el.get("unitRef") or "", el.get("unitRef")),
                    "value": value})
    return {"facts": out, "contexts": len(contexts), "textFacts": text_facts}


def xbrl_links(listing: Any) -> List[str]:
    """The XBRL links of NSE's results list, newest first as NSE lists them: any value of a row that is an https link to an .xml file. Pure."""
    rows = listing if isinstance(listing, list) else (listing.get("data") or [] if isinstance(listing, dict) else [])
    out: List[str] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        for v in row.values():
            if isinstance(v, str) and _XML_LINK.match(v.strip()) and v.strip() not in out:
                out.append(v.strip())
    return out


# ------------------------------------------------------------------------------------------------ the probe (read-only, network)
def _sample(parsed: Dict[str, Any], n: int = 120) -> List[str]:
    """A short sample of the facts without dimensions (the statement's own lines): 'tag start..end value (decimals)'. Pure."""
    rows = [f for f in parsed["facts"] if not f["dims"]]
    out = []
    for f in rows[:n]:
        per = f"{f['start']}..{f['end']}" if f["end"] else f"@{f['instant']}"
        out.append(f"{f['tag']} {per} {f['value']:g} ({f['decimals']})")
    return out


def one_try_fetcher(budget: int = 15, transport: Any = None, relay: Any = None, sleep: Any = None) -> Any:
    """The earnings Fetcher asking each address once (probe() and xbrlcmp.run()): see OneTry."""
    from ..earnings.transcripts import FetchFailed, BudgetSpent, Fetcher

    class OneTry(Fetcher):
        """The earnings Fetcher (robots.txt, budget, pause, relay only on a refusal) asking each address once: a 429 or a dropped connection is
        a refusal here, never retried (the coordinator's rule for this probe)."""

        async def _send(self, url: str, headers: Optional[dict] = None, stream_cap: Optional[int] = None):
            import httpx
            if self.requests >= self.budget:
                raise BudgetSpent()
            self.requests += 1
            await self._sleep(self.pause)
            try:
                r = await self._get_once(url, headers or {})
            except httpx.TransportError as exc:
                raise FetchFailed(f"network: {type(exc).__name__} at {url.split('?')[0]}") from None
            if r.status_code == 429:
                raise FetchFailed(f"HTTP 429 at {url.split('?')[0]}")
            if stream_cap is not None and len(r.content) > stream_cap:
                raise FetchFailed("the file is larger than the cap")
            return r

    kw: Dict[str, Any] = {"budget": budget, "transport": transport}
    if relay is not None:
        kw["relay"] = relay
    if sleep is not None:
        kw["sleep"] = sleep
    return OneTry(**kw)


async def probe(symbols: Sequence[str], budget: int = 15, period: str = "Quarterly", transport: Any = None, relay: Any = None,
                sleep: Any = None) -> Dict[str, Any]:
    """For each company: NSE's results list once, then its newest XBRL file once. Stops at the first refusal and says which. Read-only."""
    from ..earnings.transcripts import NSE_BROWSER_UA, NSE_HOME, Blocked, BudgetSpent, FetchFailed
    f = one_try_fetcher(budget=budget, transport=transport, relay=relay, sleep=sleep)
    started = time.monotonic()
    hdr = {"Accept": "application/json, text/plain, */*", "Referer": NSE_RESULTS_PAGE}
    res: Dict[str, Any] = {"status": "ok", "companies": {}, "stoppedAt": None, "writes": 0}
    try:
        await f._get(NSE_HOME, NSE_BROWSER_UA, hdr)          # the session cookie, as nse_announcements sets it
        for sym in symbols:
            sym = sym.strip().upper()
            one: Dict[str, Any] = {}
            res["companies"][sym] = one
            r = await f._get(f"{NSE_RESULTS}?index=equities&symbol={sym}&period={period}", NSE_BROWSER_UA, hdr)
            one["listStatus"] = r.status_code
            if r.status_code == 429:
                raise FetchFailed("HTTP 429")
            if r.status_code != 200:
                continue
            try:
                links = xbrl_links(r.json())
            except ValueError:
                one["listError"] = "not JSON"
                continue
            one["xbrlLinks"] = len(links)
            one["newest"] = links[0] if links else None
            if not links:
                continue
            x = await f._get(f.canonical(links[0]), NSE_BROWSER_UA, {"Accept": "application/xml, text/xml, */*"}, MAX_XBRL_BYTES)
            one["xbrlStatus"], one["bytes"] = x.status_code, len(x.content)
            if x.status_code == 429:
                raise FetchFailed("HTTP 429")
            if x.status_code != 200:
                continue
            try:
                parsed = facts(x.content)
            except (DET.ParseError, ValueError) as e:
                one["parseError"] = str(e)[:200]
                continue
            tags = sorted({fa["tag"] for fa in parsed["facts"]})
            one.update({"facts": len(parsed["facts"]), "contexts": parsed["contexts"], "tags": tags[:200], "sample": _sample(parsed)})
    except (Blocked, FetchFailed, BudgetSpent) as e:
        res["status"] = "stopped"
        res["stoppedAt"] = f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        res["requests"] = getattr(f, "requests", None)
        res["viaMirror"] = getattr(f, "from_mirror", 0)
        res["seconds"] = round(time.monotonic() - started, 1)
        await f.aclose()
    return res
