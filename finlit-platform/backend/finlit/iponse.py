"""Subscription by investor category for an IPO, as the exchange published it: NSE's IPO detail (the consolidated book, NSE and BSE bids together), and
the bids at each price in the band.

NSE publishes this for mainboard issues, also after listing; for SME issues its figures are blank, so those keep the overall subscription only. The
figures are the exchange's own and are shown with NSE named as the source. Read once per issue, after it has listed (the final book), slowly.

Pure parsing plus one fetch helper. Describes the issue; not a recommendation.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any, Dict, List, Optional

NSE_HOME = "https://www.nseindia.com/"
NSE_IPO = "https://www.nseindia.com/api/ipo-detail?symbol={symbol}&series=EQ"
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json, text/plain, */*", "Referer": "https://www.nseindia.com/market-data/all-upcoming-issues-ipo"}

# (key, label, pattern on NSE's category name). Order is the order shown. Sub-rows ("1(a)" FIIs and the like) are not categories of the book.
CATEGORIES = [
    ("qib", "Qualified institutions", r"qualified institutional"),
    ("nii", "Non-institutional investors", r"^non institutional investors$|^non institutional investors\s*\(?\s*nii"),
    ("bnii", "Big non-institutional (above ₹10 lakh)", r"more than (rs\.?|₹)?\s*10"),
    ("snii", "Small non-institutional (₹2–10 lakh)", r"more than (rs\.?|₹)?\s*2\s*lakhs? up to|between|up to (rs\.?|₹)?\s*10"),
    ("retail", "Retail investors", r"retail individual"),
    ("employee", "Employees", r"employee"),
    ("shareholder", "Shareholders", r"shareholder"),
    ("policyholder", "Policyholders", r"policy ?holder"),
    ("other", "Others", r"^others?$"),
]


def _f(v: Any) -> Optional[float]:
    try:
        x = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return x


def _key(category: str, sr: str) -> Optional[str]:
    c = re.sub(r"\s+", " ", (category or "").strip()).lower()
    if sr in ("2.1",):
        return "bnii"
    if sr in ("2.2",):
        return "snii"
    for k, _, pat in CATEGORIES:
        if re.search(pat, c):
            return k
    return None


def parse(body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """{total, categories: [{key, label, offered, bid, times}], demand: [{price, lakhShares}]} from NSE's IPO detail, or None when the exchange gave no
    book (an SME issue, an unknown symbol, or all zeros)."""
    if not isinstance(body, dict):
        return None
    rows = ((body.get("activeCat") or {}).get("dataList") or [])[1:]       # the first row is the header
    cats: List[Dict[str, Any]] = []
    total = None
    for r in rows:
        if not isinstance(r, dict):
            continue
        sr = str(r.get("srNo") or "").strip()
        name = str(r.get("category") or "")
        times, offered, bid = _f(r.get("noOfTotalMeant")), _f(r.get("noOfShareOffered")), _f(r.get("noOfSharesBid"))
        if name.strip().lower() == "total":
            total = times
            continue
        if not re.fullmatch(r"\d+(\.\d+)?", sr):                                # 1(a), 2.1(b) ... are breakdowns of the bids, not categories
            continue
        k = _key(name, sr)
        if k is None or times is None or not offered:
            continue
        label = next(lab for kk, lab, _ in CATEGORIES if kk == k)
        cats.append({"key": k, "label": label, "offered": offered, "bid": bid, "times": round(times, 2)})
    if not cats or not total or total <= 0 or all(c["times"] == 0 for c in cats):
        return None
    demand = []
    for g in ((body.get("demandGraphALL") or {}).get("graphData") or []):
        if isinstance(g, dict):
            price, lakh = str(g.get("type") or "").strip(), _f(g.get("value"))
            if price and lakh is not None:
                demand.append({"price": price, "lakhShares": round(lakh, 3)})
    meta = body.get("metaInfo") or {}
    return {"total": round(total, 2), "categories": cats, "demand": demand, "symbol": meta.get("symbol"), "listingDate": meta.get("listingDate"), "source": "NSE"}


# ------------------------------------------------------------------------------------------------ InvestorGain, when NSE does not answer
# 28 Nov 2026: NSE's Akamai refuses the AWS server and FinLit's Cloudflare relay for its API, so the book stopped arriving (Crystal Crop Protection and
# Mahanadi Coalfields listed without one). InvestorGain, already the source of every IPO record here, publishes the times subscribed by category on its
# subscription page as structured data (schema.org "variableMeasured": "QIB Subscription", "NII Subscription", ...). That is read in the same shape as
# NSE's book, with InvestorGain named as its source and no bids or price-wise demand (it publishes neither).
IG_NAMES = {"qib subscription": "qib", "nii subscription": "nii", "bnii subscription": "bnii", "snii subscription": "snii", "rii subscription": "retail",
            "retail subscription": "retail", "employee subscription": "employee", "emp subscription": "employee", "shareholder subscription": "shareholder",
            "policyholder subscription": "policyholder", "others subscription": "other", "other subscription": "other"}


def ig_subscription_url(page_url: Optional[str]) -> Optional[str]:
    """The subscription page of an InvestorGain IPO page: /gmp/<slug>/<id>/ (or /ipo/...) -> /subscription/<slug>/<id>/."""
    m = re.match(r"^(https://www\.investorgain\.com)/(?:gmp|ipo)/([a-z0-9-]+)/(\d+)/?", page_url or "")
    return f"{m.group(1)}/subscription/{m.group(2)}/{m.group(3)}/" if m else None


def parse_ig_subscription(html: str) -> Optional[Dict[str, Any]]:
    """{total, categories: [{key, label, offered: None, bid: None, times}], demand: [], source: 'InvestorGain', asOf} from InvestorGain's subscription
    page, or None when it gives no category figures (an issue still to open, a page without the data). Big and small NII both given: the NII total stays
    too, as NSE's book does. Figures of 'NA' are left out, never read as zero."""
    import json
    if not html:
        return None
    by: Dict[str, float] = {}
    total = None
    as_of = None
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for node in (data if isinstance(data, list) else [data]):
            vm = node.get("variableMeasured") if isinstance(node, dict) else None
            if not isinstance(vm, list):
                continue
            as_of = as_of or node.get("dateModified") or node.get("temporalCoverage")
            for v in vm:
                if not isinstance(v, dict):
                    continue
                name, val = str(v.get("name") or "").strip().lower(), _f(v.get("value"))
                if val is None:
                    continue
                if name == "total subscription":
                    total = val
                elif name in IG_NAMES and IG_NAMES[name] not in by:
                    by[IG_NAMES[name]] = val
    if not by or not total or total <= 0:
        return None
    cats = [{"key": k, "label": lab, "offered": None, "bid": None, "times": round(by[k], 2)} for k, lab, _ in CATEGORIES if k in by]
    return {"total": round(total, 2), "categories": cats, "demand": [], "source": "InvestorGain", "asOf": str(as_of) if as_of else None}


class Nse:
    """NSE's API wants the cookie its home page sets and a browser-style agent. One client, the cookie taken once and again when refused."""

    def __init__(self, http=None, pause_s: float = 2.0):
        import httpx
        self.own = http is None
        self.http = http or httpx.AsyncClient(timeout=30, follow_redirects=True, headers=BROWSER)
        self.pause_s, self.warm = pause_s, False

    async def aclose(self):
        if self.own:
            await self.http.aclose()

    async def _warm(self):
        try:
            await self.http.get(NSE_HOME, headers=BROWSER)                    # the page itself may be refused: the cookie is still set
        except Exception:
            pass
        self.warm = True

    async def ipo(self, symbol: str) -> Optional[Dict[str, Any]]:
        """The parsed book for one symbol, None when NSE has none. Raises when NSE keeps refusing (so the caller tries again another run)."""
        if not re.fullmatch(r"[A-Z0-9&\-]{1,20}", symbol or ""):
            return None
        for attempt in range(2):
            if not self.warm:
                await self._warm()
            await asyncio.sleep(self.pause_s)
            r = await self.http.get(NSE_IPO.format(symbol=symbol.replace("&", "%26")), headers=BROWSER)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                return parse(r.json())
            if r.status_code in (401, 403):
                self.warm = False
                continue
            if r.status_code == 404:
                return None
        raise RuntimeError(f"NSE did not answer for {symbol}")
