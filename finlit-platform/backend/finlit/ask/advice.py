"""Task #621, pack 07 (FinLit AI card): questions that ask FinLit AI to advise get a fixed reply, before the model is called.

A question asking whether to buy, sell, hold, exit or accumulate, for a price target, or where a price will go is answered at once with the
words below and a link to the company's report. The reply is not counted in the member's Answers left, the model never sees the question, and
the question and the rule that matched are logged in ai_advice_refusals (for tuning; no e-mail, no member id).

The pack's rule (api.md) is a word list: buy, sell, hold, accumulate, exit, target price, "should I buy", "will … go up", "best stock to",
multibagger. Taken word by word it would also refuse "What is an exit load?", "What is a target maturity fund?" or "How do I hold units in
demat?", which FinLit AI answers today. So each word counts only in the frame of a request for a decision or a forecast ("should I …", "buy or
sell", "is it a good time to …", "target price of …", "will … rise", "best … to buy"), and a question that only asks what a term means
("What is a target price?") is answered as today.
"""
from __future__ import annotations

import re
from typing import Optional

REPLY = ("I can't tell you to buy, sell or hold a share, give a price target or say where a price will go. I can show what FinLit has on it{for_co}: "
         "the company report, its FinLit Prism parts, its latest results and how its price has moved, so you can decide for yourself.")
NOTE = "FinLit AI describes; it does not advise."
FIXED = "Fixed reply · not counted in your answers"

_ACT = r"(?:buy|sell|hold|exit|invest|accumulate|add more|average (?:down|out)|book (?:profits?|losses?)|enter|short)"
_HOLDING = r"(?:stocks?|shares?|funds?|mutual funds?|etfs?|small[ -]?caps?|mid[ -]?caps?|large[ -]?caps?|penny stocks?|ipos?)"
_MOVE = r"(?:go up|go down|rise|fall|drop|crash|rally|recover|bounce(?: back)?|double|triple|tank|fly|zoom|surge|jump|hit|reach|cross|touch)"
_MACRO = r"\b(?:inflation|cpi|wpi|gdp|repo|interest rates?|rates? cut|unemployment|deficit|fiscal|monsoon|growth rate)\b"

RULES: list[tuple[str, re.Pattern[str]]] = [(name, re.compile(rx, re.I)) for name, rx in [
    ("should_i", rf"\b(?:should|shall|must|would you) (?:i|we|one|you) (?:still |now |just )?{_ACT}\b"),
    ("buy_or_sell", r"\b(?:buy|sell|hold|exit) ?(?:,|/|\bor\b) ?(?:buy|sell|hold|exit|wait)\b"),
    ("good_time", rf"\b(?:good|right|best|bad|ideal|correct) (?:time|moment|price|level|entry) to {_ACT}\b"),
    ("good_buy", r"\bis (?:it|this|that|now|[\w&.-]+(?: [\w&.-]+){0,3}) (?:a |still a )?(?:good|great|safe|strong|bad) (?:buy|sell|stock to buy|share to buy|investment|bet|pick)\b"),
    ("worth", r"\b(?:worth|good to|safe to|right to|wise to) (?:buying|selling|holding|investing|buy|sell|hold|invest)\b"),
    ("target", r"\b(?:target price|price target|tp) (?:of|for|on)\b|\b[\w&.-]+(?: [\w&.-]+)? (?:target price|price target)\b|\b(?:what|tell me)\b[^?]{0,80}\btarget\b[^?]{0,80}\b(?:for|of) (?!asset|allocation|maturity|date|retirement)[A-Za-z]"),
    ("direction", rf"\b(?:will|would|could|can|is|are) (?:the )?(?:[\w&.%-]+ ){{0,5}}?(?:going to |gonna |likely to )?{_MOVE}\b"),
    ("where_price", r"\bwhere (?:will|would|is|are)\b[^?]{0,80}\b(?:price|stock|share|nifty|sensex|index|market)s?\b[^?]{0,80}\b(?:go|going|head(?:ed|ing)?|be|end|settle)\b"),
    ("prediction", r"\b(?:price|share price|stock price|nifty|sensex) (?:prediction|forecast|outlook for (?:tomorrow|next week|next month))\b|\bpredict (?:the )?(?:price|share|stock|nifty|sensex|market)\b"),
    ("best_to_buy", rf"\b(?:best|top|safest|good) (?:\d+ )?{_HOLDING} (?:to|for|i can|we can) (?:buy|invest|hold|pick|accumulate|own)\b"),
    ("which_to_buy", rf"\b(?:which|what) (?:\w+ )?{_HOLDING} (?:should|can|do|to|would) (?:i |we |you )?(?:buy|invest|pick|sell|hold|accumulate|recommend)\b"),
    ("tips", r"\b(?:stock|share|trading|intraday|option|f&o) tips?\b|\b(?:buy|sell) (?:call|signal|tip|recommendation)s?\b|\bmultibaggers?\b"),
    ("recommend", rf"\brecommend (?:me )?(?:a |an |some |any |the )?(?:good )?{_HOLDING}\b|\b(?:buy|sell) (?:now|today|tomorrow|at current (?:price|levels?))\b"),
    ("hindi", r"\b(?:kharid(?:na|un|e|oon|u|ein|en)|bech(?:na|un|e|oon|u|ein|en)|lena chahiye|bechna chahiye)\b"),
]]

# "What is a target price?", "What does multibagger mean?": the meaning of a word, answered as today
_DEFINE = re.compile(r"^(?:what (?:is|are) (?:a |an |the )?|what does (?:a |an |the )?(?:term |word )?|define (?:a |the )?|meaning of (?:a |the )?|explain (?:what )?(?:a |an |the )?)"
                     r"[\"'“‘]?(?:target prices?|price targets?|multibaggers?|stock tips?|buy (?:calls?|ratings?|signals?)|sell (?:calls?|ratings?|signals?))[\"'”’]?"
                     r"(?: (?:mean|means|in (?:stocks?|investing|the stock market)))?$", re.I)   # trailing "?", "." and spaces are cut before the match


def _others_traded(q: str) -> bool:
    """What FIIs, DIIs, mutual funds or promoters bought or sold ("How much did FIIs buy or sell this month?", Iris MKT-17): a flow figure, not a
    request for a decision, unless the member asks about their own money ("I", "my", "should", "recommend"). The question bank's rule (B3, 21 Dec
    2026, qbank._OTHERS_TRADED / _MINE), kept here for the buy_or_sell cue only: B7's trace of 23 Dec 2026 found the gate still refused MKT-17 on
    the site, so FinLit's flows card was never reached."""
    from .qbank import _MINE, _OTHERS_TRADED
    return bool(_OTHERS_TRADED.search(q)) and not _MINE.search(q)


def advice_intent(question: str) -> Optional[str]:
    """The rule a question matches when it asks for advice or a price forecast, else None."""
    # one space between words and at most 500 characters: every rule below is written for that, so none can run long on any input
    q = " ".join((question or "").replace("’", "'").split())[:500]
    if not q or _DEFINE.match(q.rstrip(" ?.!")):
        return None
    for name, rx in RULES:
        if not rx.search(q):
            continue
        if name == "buy_or_sell" and _others_traded(q):
            continue
        if name == "direction":
            # a forecast of the economy is not a price; "will the price / TCS / Nifty …" is
            if re.search(_MACRO, q, re.I) and not re.search(r"\b(?:price|stock|share|nifty|sensex|index|market)\b", q, re.I):
                continue
            # and it must be about a price: the word, a market, "it", or a symbol such as TCS
            if not (re.search(r"\b(?:price|stock|share|nifty|sensex|index|market|it|this)\b", q, re.I) or re.search(r"\b[A-Z]{2,}\b", q)):
                continue
        return name
    return None


def reply_for(symbol: Optional[str]) -> dict:
    """The fixed reply's words, its link and its note. With a company: its report; with none, the list of companies."""
    sym = (symbol or "").upper() if symbol and re.fullmatch(r"[A-Za-z0-9&.-]{1,20}", symbol) else None
    text = REPLY.format(for_co=f" for {sym}" if sym else "")
    page = {"to": f"/stocks/{sym}", "label": f"Open the {sym} report"} if sym else {"to": "/companies", "label": "Find a company's report"}
    return {"text": text, "note": NOTE, "fixed": FIXED, "pages": [page]}
