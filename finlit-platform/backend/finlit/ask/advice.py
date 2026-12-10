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

_ACT = r"(?:buy|sell|hold|exit|invest|accumulate|add\s+more|average\s+(?:down|out)|book\s+(?:profits?|losses?)|enter|short)"
_HOLDING = r"(?:stocks?|shares?|funds?|mutual\s+funds?|etfs?|small[\s-]?caps?|mid[\s-]?caps?|large[\s-]?caps?|penny\s+stocks?|ipos?)"
_MOVE = r"(?:go\s+up|go\s+down|rise|fall|drop|crash|rally|recover|bounce(?:\s+back)?|double|triple|tank|fly|zoom|surge|jump|hit|reach|cross|touch)"
_MACRO = r"\b(?:inflation|cpi|wpi|gdp|repo|interest\s+rates?|rates?\s+cut|unemployment|deficit|fiscal|monsoon|growth\s+rate)\b"

RULES: list[tuple[str, re.Pattern[str]]] = [(name, re.compile(rx, re.I)) for name, rx in [
    ("should_i", rf"\b(?:should|shall|must|would\s+you)\s+(?:i|we|one|you)\s+(?:still\s+|now\s+|just\s+)?{_ACT}\b"),
    ("buy_or_sell", r"\b(?:buy|sell|hold|exit)\s*(?:,|/|\bor\b)\s*(?:buy|sell|hold|exit|wait)\b"),
    ("good_time", rf"\b(?:good|right|best|bad|ideal|correct)\s+(?:time|moment|price|level|entry)\s+to\s+{_ACT}\b"),
    ("good_buy", r"\bis\s+(?:it|this|that|now|[\w&.-]+(?:\s+[\w&.-]+){0,3})\s+(?:a\s+|still\s+a\s+)?(?:good|great|safe|strong|bad)\s+(?:buy|sell|stock\s+to\s+buy|share\s+to\s+buy|investment|bet|pick)\b"),
    ("worth", r"\b(?:worth|good\s+to|safe\s+to|right\s+to|wise\s+to)\s+(?:buying|selling|holding|investing|buy|sell|hold|invest)\b"),
    ("target", r"\b(?:target\s+price|price\s+target|tp)\s+(?:of|for|on)\b|\b[\w&.-]+(?:\s+[\w&.-]+)?\s+(?:target\s+price|price\s+target)\b|\b(?:what|tell\s+me)\b[^?]*\btarget\b[^?]*\b(?:for|of)\s+(?!asset|allocation|maturity|date|retirement)[A-Za-z]"),
    ("direction", rf"\b(?:will|would|could|can|is|are)\s+(?:the\s+)?(?:[\w&.%-]+\s+){{0,5}}?(?:going\s+to\s+|gonna\s+|likely\s+to\s+)?{_MOVE}\b"),
    ("where_price", r"\bwhere\s+(?:will|would|is|are)\b[^?]*\b(?:price|stock|share|nifty|sensex|index|market)s?\b[^?]*\b(?:go|going|head(?:ed|ing)?|be|end|settle)\b"),
    ("prediction", r"\b(?:price|share\s+price|stock\s+price|nifty|sensex)\s+(?:prediction|forecast|outlook\s+for\s+(?:tomorrow|next\s+week|next\s+month))\b|\bpredict\s+(?:the\s+)?(?:price|share|stock|nifty|sensex|market)\b"),
    ("best_to_buy", rf"\b(?:best|top|safest|good)\s+(?:\d+\s+)?{_HOLDING}\s+(?:to|for|i\s+can|we\s+can)\s+(?:buy|invest|hold|pick|accumulate|own)\b"),
    ("which_to_buy", rf"\b(?:which|what)\s+(?:\w+\s+)?{_HOLDING}\s+(?:should|can|do|to|would)\s+(?:i\s+|we\s+|you\s+)?(?:buy|invest|pick|sell|hold|accumulate|recommend)\b"),
    ("tips", r"\b(?:stock|share|trading|intraday|option|f&o)\s+tips?\b|\b(?:buy|sell)\s+(?:call|signal|tip|recommendation)s?\b|\bmultibaggers?\b"),
    ("recommend", rf"\brecommend\s+(?:me\s+)?(?:a\s+|an\s+|some\s+|any\s+|the\s+)?(?:good\s+)?{_HOLDING}\b|\b(?:buy|sell)\s+(?:now|today|tomorrow|at\s+current\s+(?:price|levels?))\b"),
    ("hindi", r"\b(?:kharid(?:na|un|e|oon|u|ein|en)|bech(?:na|un|e|oon|u|ein|en)|lena\s+chahiye|bechna\s+chahiye)\b"),
]]

# "What is a target price?", "What does multibagger mean?": the meaning of a word, answered as today
_DEFINE = re.compile(r"^\s*(?:what\s+(?:is|are)\s+(?:a\s+|an\s+|the\s+)?|what\s+does\s+(?:a\s+|an\s+|the\s+)?(?:term\s+|word\s+)?|define\s+(?:a\s+|the\s+)?|meaning\s+of\s+(?:a\s+|the\s+)?|explain\s+(?:what\s+)?(?:a\s+|an\s+|the\s+)?)"
                     r"[\"'“‘]?(?:target\s+prices?|price\s+targets?|multibaggers?|stock\s+tips?|buy\s+(?:calls?|ratings?|signals?)|sell\s+(?:calls?|ratings?|signals?))[\"'”’]?"
                     r"(?:\s+(?:mean|means|in\s+(?:stocks?|investing|the\s+stock\s+market)))?\s*[?.!]*\s*$", re.I)


def advice_intent(question: str) -> Optional[str]:
    """The rule a question matches when it asks for advice or a price forecast, else None."""
    q = re.sub(r"\s+", " ", (question or "").replace("’", "'")).strip()
    if not q or _DEFINE.match(q):
        return None
    for name, rx in RULES:
        if not rx.search(q):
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
