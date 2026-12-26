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
                         r"|\bof your companies\b|\bin \d+ of your (?:funds|etfs|watchlists)\b|\bin your (?:fund|etf)s?\b"
                         # ladder.MY_PLAN_LINE, whatsnew.NOTHING_KEPT, mine.lines (holding, buy price, funds, ETFs, watchlists, alerts)
                         r"|\byour equity portfolio and watchlists\b|\bin your equity portfolio\b|\bequity portfolio: \d|\bthrough (?:funds|etfs): "
                         r"|\bof your units\b|\bbuy price you entered\b|\byour statement's rate\b|\bwatchlists? '|(?:^|[\s.])alert: ", re.I)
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


# ------------------------------------------------------------------------------------------------------------------ fail closed: the note's blocks
# The coordinator (24 Dec 2026): the note sent with the question to the outside writer is built from an allow-list of named blocks, so a block
# added later is not sent until someone lists it here (and says why it carries no account data). Each is FinLit's own wording or data:
OUTSIDE_BLOCKS = frozenset({
    "route",       # routing.note: which FinLit tools and which sites this kind of question uses
    "stance",      # service.stance_note: the describe-never-advise reminder for a stance question
    "page",        # site_pages.page_note: the public FinLit page asked from (only a page on PUBLIC_PAGE)
    "own_report",  # ownreports.preread: FinLit's own industry report to read first
    "demerger",    # companies.demerger_note: a name that is two listed companies
    "world",       # world_ai.note: the Global Desk's tools and wording
    "qbank",       # qbank.note: what this kind of question needs (intent, freshness, depth, sources)
    "blueprint",   # blueprints.blueprint: the shape of the answer
    "depth",       # depth.note: the level's shape and reading plan
    "followup",    # followup.note: the figures the earlier answers OF THIS CHAT read, with their dates (the chat itself is sent)
})
# Never sent, listed so the reason stays written: "since" (memory.since_note: an earlier chat, which the notice does not mention), "relation"
# (mine.note: the member's holdings, lists and alerts), "facts" (member_facts.note), "whatsnew" (the member's own companies).


class Blocks:
    """The note with the question, for the outside writer: add(name, text) keeps the text only when `name` is in OUTSIDE_BLOCKS; anything else
    is dropped (and named in `dropped`, logged by the route), so nothing new goes out by default."""

    def __init__(self) -> None:
        self.kept: list = []
        self.dropped: list = []

    def add(self, name: str, text: str) -> None:
        if not text:
            return
        if name in OUTSIDE_BLOCKS:
            self.kept.append(text)
        else:
            self.dropped.append(name)

    def text(self) -> str:
        return "\n".join(self.kept)


# The member's own pages: asked from one of them, the page is not named to the writer (the coordinator, 24 Dec 2026). A company's, fund's or
# Learn page may be named.
# The coordinator's review (24 Dec 2026): fail closed here too. A page is named to the writer only when it is on this short public list
# (frontend/src/App.tsx routes): a company, fund, ETF, IPO, sector, news, results, Learn, glossary or Global Desk page, without its query
# string. Any other page (an account page, a member page added later, the Console) is not named.
PUBLIC_PAGE = re.compile(r"^/(?:stocks/[A-Za-z0-9&._-]{1,20}|companies(?:/[A-Za-z])?"
                         r"|funds(?:/(?:\d{1,8}(?:/similar)?|compare|insights|screener))?"
                         r"|etfs(?:/(?:compare|compare-index-funds|[A-Za-z0-9&._-]{1,20}))?"
                         r"|ipo(?:/(?:all|[A-Za-z0-9._-]{1,60}))?"
                         r"|sectors(?:/(?:rotation|[a-z0-9-]{1,60}))?|sector-rotation"
                         r"|news(?:/journal(?:/[a-z0-9-]{1,120})?)?|results(?:/quarter)?"
                         r"|learn(?:/[a-z0-9/_-]{1,160})?|glossary(?:/[A-Za-z0-9_-]{1,80})?"
                         r"|world(?:/(?:brief|calendar|gauges|markets|methodology|sectors|sources|drivers(?:/[A-Za-z0-9_-]{1,40})?"
                         r"|story/[A-Za-z0-9_-]{1,80}))?)/?$")


def public_page(path: Optional[str]) -> Optional[str]:
    """The page to name to the writer, without its query string or fragment; None unless it is on PUBLIC_PAGE."""
    bare = re.split(r"[?#]", path or "", maxsplit=1)[0]
    return bare if bare and PUBLIC_PAGE.match(bare) else None
