"""The Global Desk's advice filter for third-party headlines (Part 4, task #587, D54): tip and brokerage-call headlines are kept off the desk.

FinLit describes and never advises, and that holds for what it lists too: "Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal" is a
call, not news. Every media headline is checked when it is stored, in this order, and the first rule that matches gives the reason:

  1. "tip-list": Part 0's tip list (finlit.wording.tip_reason: buy/sell/accumulate calls, target prices, stop-losses, rating changes to a call,
     stocks to buy or watch, multibagger, top picks, trading ideas, intraday tips).
  2. "desk-list": the patterns the desk adds for what Indian business feeds really carry (seen in the feeds of 7 Dec 2026): "Broker's call:
     Milky Mist (Sell)", "'Buy' These Six Cement Stocks For Up To 42% Upside", "Stock recommendations for 7 December", "Raja Venkatraman
     recommends three stocks", "Axis Securities is bullish on", penny stocks, festival picks, stocks for the week, "undervalued stocks".
  3. "wording": FinLit's own advice check (finlit.wording.problems) on the headline, counting only the phrases that make a call or a forecast
     ("strong buy", "target price", "price prediction", "should buy", "worth buying", "good investment", "buying opportunity", "likely to rally" ...).
     The bare verbs and moods that third-party news uses to describe what happened are not counted: "Walmart offers to buy Flipkart employees'
     stock", "how to avoid an EU-China trade war", "FIIs unlikely to deepen underweight stance", "Here's what F&O traders should know".

A flagged headline is stored with tip_flag set, the reason (tip_reason) and the rule (extra.tip_rule); it is never deleted on that account and
never shown. Its story counts it ("3 brokerage-call headlines hidden under FinLit's no-advice rule"), so the reader knows something was held back.
"""
from __future__ import annotations

from typing import Optional, Tuple

from .. import wording
from .wording import DESK_DESCRIBE as _DESCRIBE
from .wording import DESK_TIP as DESK   # Part 16 (D105): the desk list lives in world/wording.py with every other wording rule


def check(headline: str) -> Tuple[Optional[str], Optional[str]]:
    """(reason, rule) for a tip or brokerage-call headline, (None, None) for news."""
    t = " ".join((headline or "").split())
    if not t:
        return None, None
    r = wording.tip_reason(t)
    if r:
        return r[:120], "tip-list"
    m = DESK.search(t)
    if m:
        return " ".join(m.group(0).lower().split()).strip(" '\"‘’“”()")[:120], "desk-list"
    calls = [p for p in wording.problems(t) if not _DESCRIBE.match(p)]
    if calls:
        return calls[0][:120], "wording"
    return None, None


def reason(headline: str) -> Optional[str]:
    return check(headline)[0]
