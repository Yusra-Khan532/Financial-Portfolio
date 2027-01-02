"""21 Dec 2026 (B3, the coordinator for the 25 Dec launch, from the Iris head-to-head run: EST-03 and EST-17 failed at 35.2): FinLit keeps no
analyst estimates. A question about them (how many analysts cover a stock, the range or consensus of their estimates, how the consensus moved,
estimate revisions, brokers' ratings) gets FinLit's fixed, honest reply at once, without a model: what FinLit does not keep, and what it keeps
instead (the company's own guidance from its earnings calls beside what it reported next, its reported results, its company report). Not
counted, not cached. A price target or a buy / sell call is the advice reply's (ask/advice.py), which comes first.

The economy's consensus (economists' forecasts of CPI, GDP, the RBI's rate: the Global Desk calendar keeps those) is not this. Pure: tested in
tests/test_ask_nodata_estimates.py.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.ask")

ESTIMATES = re.compile(
    r"\b(?:how many|number of|no\.? of) (?:sell[- ]side )?(?:analysts?|brokers?|brokerages?)\b"
    r"|\b(?:analysts?|brokers?|brokerages?)(?:'|’)?s? (?:cover\w*|coverage|estimates?|forecasts?|consensus|ratings?|recommendations?|expectations?|"
    r"eps|earnings estimates?|numbers)\b"
    r"|\b(?:consensus|street) (?:estimates?|eps|earnings|forecasts?|numbers|expectations?|revenue|profit)\b"
    r"|\bconsensus\b[^?.]{0,40}\b(?:chang\w*|revis\w*|mov\w*|upgrad\w*|downgrad\w*|last \d+ days)\b"
    r"|\b(?:estimate|earnings|eps) (?:revisions?|upgrades?|downgrades?)\b"
    r"|\b(?:range|spread|dispersion) of (?:the )?(?:analysts?(?:'|’)? |street |consensus )?(?:estimates?|forecasts?)\b"
    r"|\banalyst coverage\b"
    r"|\b(?:how accurate|track record|hit rate)\b[^?]{0,40}\b(?:analysts?|brokers?|brokerages?)\b", re.I)
MACRO = re.compile(r"\b(?:inflation|cpi|wpi|gdp|iip|pmi|repo|rbi|fed|fomc|policy rate|rate decision|economists?|payrolls?|jobs report|"
                   r"economic calendar|trade deficit|fiscal deficit)\b", re.I)

FIXED = "estimates"


def asks_estimates(question: str) -> bool:
    """A question about analysts' estimates or coverage of a company (not the economy's consensus). Pure: tested."""
    q = question or ""
    return len(q) <= 300 and ESTIMATES.search(q) is not None and MACRO.search(q) is None


async def has_claims(pool: Any, symbol: Optional[str]) -> bool:
    """Whether the promise tracker holds a claim of this company; False when it can't be read: the reply then says where one is held, not that it is."""
    if pool is None or not symbol:
        return False
    try:
        async with pool.acquire() as conn:
            return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM promise_claims WHERE symbol = $1)", symbol))
    except Exception as e:                                 # noqa: BLE001 (the reply stands without it)
        log.info("ask: the company's promises are not read (%s)", type(e).__name__)          # not its code: the page's comes from the browser as sent
        return False


def reply_for(symbol: Optional[str] = None, name: Optional[str] = None, claims: bool = False) -> Dict[str, Any]:
    """The fixed reply. With a company (the question's or the page's), its company page is linked by name. `claims`: the promise tracker holds
    guidance of this company (has_claims); without it the reply says only what the tracker does where it holds some. Pure: tested."""
    who = f"{name} ({symbol})" if symbol and name else (symbol or "")
    lines: List[str] = [
        "FinLit does not keep analysts' estimates" + (f" for {who}" if who else "") + ": no count of the analysts or brokers who cover a "
        "company, no range or consensus of their estimates, no record of how the consensus moved or how close past estimates came, and no "
        "brokers' views on the shares. FinLit describes a company from its own filings and its prices, and never passes on a broker's call. "
        "[FinLit: what FinLit keeps]",
        "What FinLit has instead" + (f" for {who}" if who else "") + ":",
        ("- The company's own guidance from its earnings calls, each point quoted with its page and date, beside what the company reported "
         "next (the promise tracker, on the company page). [FinLit: call transcripts and quarterly results]") if claims else
        ("- Where FinLit has read guidance in a company's earnings calls, the promise tracker on its company page sets each point beside what "
         "the company reported next. [FinLit: call transcripts and quarterly results]"),
        "- Its reported quarterly and yearly results, each with its filing and date, and its FinLit company report (ratios, peers, shareholding). "
        "[FinLit company report]",
        "- What management said on the call about the quarters ahead, read from the transcript itself when you ask about it, where FinLit holds one. "
        "[FinLit: company documents]",
    ]
    pages = [{"to": f"/stocks/{symbol}", "label": f"{symbol} company report"}] if symbol else []
    return {"text": "\n".join(lines), "pages": pages, "fixed": FIXED,
            "note": "FinLit keeps no analyst estimates or consensus; the company's own guidance and results instead."}
