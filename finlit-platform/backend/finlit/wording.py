"""Describe, never advise: the one wording check for the Global Desk (Part 0 of the plan in docs/WORLD.md, 6 Dec 2026).

Two uses, one module, so every later part (story summaries, impact cards, the pre-open brief, alerts, AI-written lines) checks text the same way:

  * problems(text) / reads_like_advice(text): FinLit's OWN words. Built from the two lists the site already trusts, company_brief.core.ADVICE (the
    strict single-word list that keeps a company brief off the page) and ask.service.ADVICE (FinLit AI's final check: calls, ratings, price targets,
    advice about the member's position), plus the phrases a news desk adds: a reader-directed "should", "buying opportunity", stop-loss, a target
    in rupees, "likely to rally / crash", "stocks to buy / watch", and ranking phrases ("top 5 stocks", "best funds").
  * tip_reason(headline): a THIRD-PARTY headline that is a tip or a brokerage call ("Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal").
    Such a headline is hidden from FinLit's feeds and counted ("3 brokerage-call headlines hidden under FinLit's no-advice rule"). The list starts
    from the tip-story exclusion list of the founder's reference site (stocks to buy, shares to buy, target price, multibagger, buy or sell, stock
    picks, stocks to watch, intraday, should you buy, top picks, trading ideas, "buy, sell") with "intraday" narrowed to tips, since "Nifty hits an
    intraday high" is news.

Central-bank and company language must not trip the check: "RBI's inflation target of 4%", "the Fed held rates", "cut the repo rate", "to avoid
a recession", "a global sell-off", "a share buyback", "its best quarter since 2019", "the best-known index". Those phrases are taken out (ALLOW)
before the check runs, so the same words still count as advice anywhere else in the sentence. The test corpus is tests/test_wording.py.
"""
from __future__ import annotations

import re
from typing import List, Optional

from .ask.service import ADVICE as ASK_ADVICE
from .company_brief.core import ADVICE as BRIEF_ADVICE

_RS = r"(?:rs\.?|₹|inr)\s?\d"

# Phrases that describe what happened, never what a reader should do: removed before the advice check.
ALLOW = re.compile(
    r"\b(?:inflation|fiscal|deficit|capex|growth|revenue|sales|production|output|emissions?|price[- ]stability|disinvestment|divestment|borrowing|"
    r"export|import|tax|gdp|debt|spending|subsidy|policy|climate|carbon|renewable|capacity|delivery|guidance|ebitda|margin)[- ]targets?\b"
    r"|\btarget(?:s|ed)? (?:range|band|rate|level|inflation|corridor)\b"
    r"|\btarget(?:s|ed)? (?:of |at |to |is |was )?(?:about |around |nearly )?[-+]?\d+(?:\.\d+)?\s?(?:%|per ?cent|percent|bps|basis points)"
    r"|\b(?:sell-?offs?|buy-?backs?|buy-?side|sell-?side|sell-?through|holds? (?:a |its )?meeting|on hold)\b"
    r"|\b(?:is |are |it is |this is )?not (?:a |an )?(?:recommendation|recommendations|investment advice|advice)\b|\bno-advice\b|\bnever (?:recommends?|advises?)\b"
    r"|\bbest[- ](?:known|ever|selling|performing quarter|in[- ]class)\b|\b(?:its|their|the) best (?:quarter|month|week|day|year|session|level|run|showing|close|start)\b"
    r"|\bbest (?:since|in \d+|on record)\b"
    r"|\b(?:to|would|could|help(?:s|ed)?|try(?:ing)? to|seeks? to|aims? to|in order to|so as to) avoid (?:a |an |the )?(?:recession|default|shutdown|"
    r"downgrade|crisis|collapse|escalation|war|conflict|tariffs?|sanctions?|penalt(?:y|ies)|strike|outage|delay|disruption|blackout)\b"
    r"|\b(?:reduce[ds]?|reducing|cut(?:s|ting)?|lower(?:s|ed|ing)?) (?:its |the |their |key |policy |benchmark |interest |repo |lending |deposit |tax )*"
    r"(?:rates?|repo|crr|slr|output|production|supply|supplies|imports?|exports?|debt|deficit|borrowing|emissions|costs?|tariffs?|duties|dependence|"
    r"stake|holding|workforce|headcount|prices?|subsid(?:y|ies)|spending)\b",
    re.I)

# What a news desk adds to the two site lists (FinLit's own voice).
EXTRA = re.compile(
    r"\b(?:you|investors|traders|readers|members|one|people|everyone) (?:should|must|need to|ought to)\b"
    r"|\bshould (?:you |investors |one )?(?:buy|sell|invest|book|exit|add|hold|consider|accumulate|switch|avoid|stay)\b"
    r"|\b(?:buying|investment|investing|entry|trading|wealth[- ]creation) opportunit(?:y|ies)\b"
    r"|\bopportunit(?:y|ies) (?:to|for) (?:buy|invest|enter|accumulate|add|grab)\b"
    r"|\bstop[- ]?loss(?:es)?\b"
    r"|\btargets? (?:price )?(?:of |at |to |is |was )?" + _RS + r"|\btarget price|\bprice target|\btgt\b"
    r"|\b(?:likely|set|poised|expected|bound|due|ready|primed|tipped) to (?:rally|crash|surge|soar|zoom|skyrocket|tank|plunge|double|triple|fly|"
    r"explode|boom|bounce back|rebound sharply)\b"
    r"|\bmulti-?baggers?\b|\btop picks?\b|\b(?:stock|technical|trading|intraday|weekly|monthly|diwali|budget|muhurat) picks?\b"
    r"|\b(?:stocks?|shares?|scrips?|funds?|etfs?|counters?) to (?:buy|sell|watch|bet on|own|hold|accumulate|add|grab|pick)\b"
    r"|\b(?:top|best) \d+ (?:stocks?|shares?|funds?|etfs?|picks?|bets?|ideas?)\b"
    r"|\bbest (?:stocks?|shares?|funds?|etfs?|bets?|picks?|buys?|investments?)\b"
    r"|\btrading ideas?\b|\bbuy or sell\b|\bbuy,\s?sell\b|\bshould you (?:buy|sell|invest|hold|exit)\b|\bworth (?:buying|investing|a buy)\b",
    re.I)

# Third-party headlines: a tip or a brokerage call (hidden from FinLit's feeds and counted).
TIP = re.compile(
    r"^\s*(?:buy|sell|accumulate|reduce|add|hold|neutral|book profits?(?: in)?|short)\b(?! (?:now|back)\b)[^;:|]{1,90}[;:|]"     # "Buy Syrma SGS Technology; target ..."
    r"|\btargets? (?:price )?(?:of |at |to |is |was )?" + _RS + r"|\btarget price\b|\bprice target\b|\btgt\b"
    r"|\bstop[- ]?loss\b|\b(?:buy|sell|hold|accumulate|reduce|add|outperform|underperform|overweight|underweight) (?:rating|call|recommendation)s?\b"
    r"|\b(?:upgrade[sd]?|downgrade[sd]?|initiates?|initiated|maintains?|reiterates?|retains?)\b[^.;:]{0,40}\b(?:(?:to |at |with |as )(?:an? )?(?:strong )?"
    r"(?:buy|sell|accumulate|reduce|add|outperform|underperform|overweight|underweight)|(?:strong )?(?:buy|sell|accumulate|outperform|underperform|"
    r"overweight|underweight))\b"     # "reduce" and "add" only after "to/at/with/as": "upgraded missiles could reduce US bases" is news (task #587)
    r"|\b(?:stocks?|shares?|scrips?|counters?) to (?:buy|sell|watch|bet on|accumulate|add|pick)\b"
    r"|\bmulti-?baggers?\b|\bbuy or sell\b|\bbuy,\s?sell\b|\bstock picks?\b|\btop picks?\b|\btechnical picks?\b|\bshould you (?:buy|sell|invest|hold)\b"
    r"|\btrading ideas?\b|\bintraday (?:picks?|tips?|calls?|stocks?|trades?|trading (?:ideas?|guide|strategy|setup))\b|\btrade setup\b"
    r"|\b(?:nifty|sensex|bank nifty|stock) (?:prediction|forecast) for\b|\b(?:top|best) \d+ (?:stocks?|shares?|picks?|bets?)\b|\bbest stocks?\b",
    re.I)


def _masked(text: str) -> str:
    return ALLOW.sub(" ", text or "")


def problems(text: str) -> List[str]:
    """The phrases in FinLit's own text that read as advice, lower-cased and de-duplicated in order of appearance; [] when the text only describes."""
    t = _masked(text)
    hits = []
    for rx in (BRIEF_ADVICE, ASK_ADVICE, EXTRA):
        for m in rx.finditer(t):
            hits.append((m.start(), " ".join(m.group(0).lower().split())))
    out: List[str] = []
    for _, h in sorted(hits):
        if h not in out:
            out.append(h)
    return out


def reads_like_advice(text: str) -> bool:
    return bool(problems(text))


def tip_reason(headline: str) -> Optional[str]:
    """The phrase that makes a third-party headline a tip or a brokerage call, or None for news."""
    m = TIP.search(headline or "")
    return " ".join(m.group(0).lower().split()).rstrip(";:| ") if m else None


def is_tip(headline: str) -> bool:
    return tip_reason(headline) is not None
