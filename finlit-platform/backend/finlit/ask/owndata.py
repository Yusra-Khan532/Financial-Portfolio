"""WRITER W1b (the coordinator, 24 Dec 2026): account data stays home.

The outside writer never receives the member's account data: portfolio, holdings, funds, watchlists, alerts, past chats, saved facts, name,
email, phone or member id. Three parts make that so, and this module holds the rules they share:

1. ACCOUNT: the account tools (tools.MINE). They are left out of the tool list an outside writer gets (tools.definitions(account=False)),
   and tools.run_outside() refuses them as a second guard.
2. The route (ask/api.py) adds no relation block, no saved facts and no what's-new entries to a request for the writer.
3. asks(): a question about the member's own data, or a chat where an earlier question or answer was, is answered on FinLit's own server
   (ask/api.data_answer, reason "own_data"), never by the writer.

Pure: tested (tests/test_writer_w1b.py).
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from . import memory

_MINE_WORDS = (r"(?:equity |stock |share |mf |mutual fund |fund )?(?:portfolios?|holdings?|stocks?|shares?|funds?|mutual funds?|watch ?lists?"
               r"|alerts?|investments?|positions?|sips?|demat|account|profile|past chats?|chat history|previous (?:chats?|questions?)"
               r"|earlier questions?|saved facts?|facts|exposure|gains?|losses|p&l|returns?|money|savings|net worth|wealth|corpus)")
# "my portfolio", "mere stocks", "meri watchlist", "apne shares": the member's own lists, in English and Hinglish
_MINE = re.compile(r"\b(?:my|mine|mere|meri|mera|apne|apni|apna|hamare|hamara)\s+(?:own\s+)?" + _MINE_WORDS + r"\b", re.I)
# "what do I own", "stocks I hold", "which of my ...", "did I ask", "my name / email / phone"
_I_OWN = re.compile(r"\bwhat (?:do|did) i (?:own|hold|have|buy|bought|ask)\b|\b(?:do|did) i (?:own|hold|have|watch) (?:it|this|that|them|any)\b|\b(?:stocks?|shares?|funds?|companies) i (?:own|hold|have|bought|watch)\b"
                    r"|\bwhich of my\b|\bdid i ask\b|\bi asked (?:you )?(?:before|earlier|last)\b|\bmy (?:name|email|e-mail|phone|number|plan|member)\b"
                    r"|\bmere paas\b|\bmeri (?:holding|kamai)\b|\bwhat'?s new for me\b|\bwhat'?s new with me\b", re.I)
# an answer FinLit wrote from the member's own lists (ladder.my_lines, whatsnew, mine): a chat that carries one stays home
_OWN_ANSWER = re.compile(r"\byour (?:equity portfolio|watchlists?|mutual fund portfolio|holdings|portfolio) on finlit\b|\bon your equity portfolio\b"
                         r"|\bof your companies\b|\bin \d+ of your (?:funds|etfs|watchlists)\b|\bin your (?:fund|etf)s?\b", re.I)
_YOU_HOLD = re.compile(r"\b[Yy]ou (?:hold|own|watch) (?:\d|[A-Z])")   # "You hold 40 shares", "you hold BSE": not "if you hold a share for a year"


def is_own(question: str) -> bool:
    """The question is about the member's own data (their lists, alerts, past chats, saved facts, account)."""
    q = " ".join((question or "")[:1000].split())
    return bool(_MINE.search(q) or _I_OWN.search(q) or memory.asks_whatsnew(q))


def asks(question: str, history: Optional[Iterable[Any]] = None, whatsnew: Any = None) -> bool:
    """True when this answer would carry the member's own data: the question is about it, the route found a what's-new question, or an earlier
    question of the chat was about it, or an earlier answer was written from it (that answer would go back to the writer as history)."""
    if whatsnew is not None or is_own(question):
        return True
    for t in history or []:
        role = getattr(t, "role", None) if not isinstance(t, dict) else t.get("role")
        text = getattr(t, "content", None) if not isinstance(t, dict) else t.get("content")
        text = text if isinstance(text, str) else ""
        if (role == "user" and is_own(text)) or (role == "assistant" and (_OWN_ANSWER.search(text[:20000]) or _YOU_HOLD.search(text[:20000]))):
            return True
    return False
