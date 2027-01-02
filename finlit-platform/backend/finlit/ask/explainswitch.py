"""The one switch for FinLit AI's explained answers (the owner's ask of 24 Dec 2026; B7's composer, ask/explain.py, and B3's answer cards).

On, an answer comes in the explained shape: the answer first, what it means, context, what to watch, follow-up chips. Off, every answer is as
today. Two ways to turn it on, neither opening a secrets file:

    feature_flags row "ask_explain"   the release switch: Console > Data health > Feature switches (PUT /api/admin/features/ask_explain);
                                      read at most every 20 seconds, at once after the switch is moved (reset); off as it ships (migration
                                      344); a database error reads as off. Undo: move it back; no deploy, no restart.
    ASK_EXPLAIN=on (environment)      the override for tests and the 623-question bank runs, as before; never needed on the server.

    feature_flags row "ask_explain_company"   the same for company questions only (migration 353, off as it ships; the Console as above).
                                      ask_explain off and this one on: on for a question about a listed company (about_company), off, word
                                      for word as today, for any other. ask_explain on: everything, whatever this one says.

The flag is read once per question (enter, in ask/api.py) and kept for that request in a context variable, so every part of one answer (the
cards, the composer, the panel's extras) sees the same switch even if it is moved while the answer is written."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from contextvars import ContextVar
from typing import Any, Awaitable, Callable, Dict, Optional, Sequence

log = logging.getLogger("finlit.ask")
FLAG = "ask_explain"
COMPANY_FLAG = "ask_explain_company"
ENV = "ASK_EXPLAIN"
REFRESH_S = 20.0
DECIDE_SECONDS = 2.0                  # which company a question is about, not known in time: off
_request: ContextVar[Optional[bool]] = ContextVar("ask_explain", default=None)
_company_q: ContextVar[bool] = ContextVar("ask_explain_company_question", default=False)   # the question is about a listed company
_cache: Dict[str, Any] = {"at": 0.0, "on": False}
_company: Dict[str, Any] = {"at": 0.0, "on": False}


def env_on() -> bool:
    return (os.environ.get(ENV) or "off").strip().lower() in ("on", "1", "true", "yes")


def on() -> bool:
    """Whether this answer is explained: the environment override, or the release switch as read for this request (off outside a request)."""
    return env_on() or bool(_request.get())


async def _read(pool: Any, name: str, kept: Dict[str, Any]) -> bool:
    if time.monotonic() - kept["at"] > REFRESH_S:
        try:
            async with pool.acquire() as conn:
                kept["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", name))
        except Exception:  # noqa: BLE001
            kept["on"] = False
        kept["at"] = time.monotonic()
    return bool(kept["on"])


async def flag_on(pool: Any) -> bool:
    """The release switch, from feature_flags, at most every REFRESH_S seconds; a database error (or no row) reads as off."""
    return await _read(pool, FLAG, _cache)


async def company_flag_on(pool: Any) -> bool:
    """The company questions' own release switch, read the same way."""
    return await _read(pool, COMPANY_FLAG, _company)


async def enter(pool: Any, company: Optional[Callable[[], Awaitable[bool]]] = None) -> bool:
    """Read the switch for this request and keep it for every part of the answer (ask/api.py calls this once per question). `company`: whether
    the question is about a listed company (about_company), asked only when ask_explain is off and ask_explain_company is on."""
    v = await flag_on(pool)
    by_company = False
    if not v and company is not None and not env_on() and await company_flag_on(pool):
        v = by_company = await company()
    _request.set(v)
    _company_q.set(bool(by_company))
    return v


async def note_company(company: Optional[Callable[[], Awaitable[bool]]] = None) -> bool:
    """After enter(), for an answer ask_explain explains (the flag or the environment): whether the question is about a listed company, asked
    once (about_company: its time limit; a list that can't be read is no company), so #2923's rules stay with general questions
    (company_question). enter() already knows it when ask_explain_company turned the answers on; off, nothing is asked."""
    if company is not None and on() and not _company_q.get():
        _company_q.set(bool(await company()))
    return bool(_company_q.get())


def company_question() -> bool:
    """Whether this answer's question is about a listed company, as enter() read it (False outside a request). #2923's rules
    (ladder.branch_rules) are for general questions only: a company question is answered as #2921 answers it, word for word, whichever
    switch is on (the coordinator's ruling, 30 Dec 2026, 01:00 IST)."""
    return bool(_company_q.get())


# What makes a question that names no company one about the page's (or the chat's) company. Off is the safe answer: a general question asked on a
# company's page ("How far is the Nifty from its high?", "What does a bank earn on its loans?") stays as today.
_FIRM = r"(?:company|stock|share|business|firm|bank|lender|nbfc|insurer)"
_NOT_FIRM = r"(?![- ]?(?:markets?|exchanges?|rates?|nifty|cycles?|acts?|laws?|secretary|holidays?|brokers?|account|of)\b)"
_THIS = re.compile(rf"\bthis {_FIRM}\b{_NOT_FIRM}", re.I)
_THE = re.compile(rf"\bthe {_FIRM}\b{_NOT_FIRM}|\bthe shares\b|\bthe (?:current |latest )?(?:share|stock) price\b", re.I)
_ANY = re.compile(r"\b(?:an?|any|every|each|most|some|other) (?:\w+ ){0,2}(?:company|bank|lender|nbfc|insurer|stock|share|business|firm|fund|investor|person|promoter|auditor)\b", re.I)
# "its" and "it" with nothing before them that they could mean: "And its debt?", "Why did it fall?", never "What is X, and how does it work?"
_ITS = re.compile(r"^(?:(?:and|but|so|ok|okay|then|what|how|why|when|where|who|which|is|are|was|were|has|have|had|did|does|do|can|could|will|about|much|many|big|high|"
                  r"tell|show|explain|me|of|the|in|on)\W+)*(?:its\b|their\b|they\b|it\b(?! (?:better|worth|safe|good|bad|wise|possible|true|legal|mean|work)))", re.I)
# another subject: a market, a fund, an offer, a contract, a rule, or a name or a body in capitals that is no measure and no officer
_OTHER = re.compile(r"\b(?:nifty|sensex|index|indices|markets?|funds?|etfs?|ipos?|offer for sale|options?|futures|bonds?|econom\w+|countr\w+|global\w*|world|india\w*|exports?|imports?|startups?|deals?|rules?|"
                    r"framework|s&p|this (?:week|month)|gold|silver|crude|buyouts?|law|tax\w*|regulat\w+|companies|banks|lenders|stocks|sectors?|industry|reits?|portfolio|agenc\w+)\b|\b(?:an?|I|my) (?!look\b)", re.I)
_CAPS = re.compile(r"(?<!^)(?<![.?!] )\b[A-Z][\w&'’+-]*")
_MEASURE = re.compile(r"^(?:P|E|EV|PE|PB|PS|PEG|B|S|DCF|EPS|DPS|ROE|ROCE|ROA|ROIC|EBITDA|EBIT|PAT|PBT|FCF|CAGR|NIMs?|G?NPAs?|CASA|CRAR|CAR|CET1|PCR|AUM|RSI|CEO|CFO|MD|COO|ESG|BRSR|FIIs?|DIIs?|MFs?|LIC|"
                      r"Q[1-4]|H[12]|FY\w*|TTM|YoY|QoQ|Scope|CO2|CapEx|Capex|OPM|NPM)$")
_OVER_TIME = re.compile(r"\b(?:histor\w+|trend\w*|over the (?:last|past)|latest|last (?:year|quarter)|this (?:year|quarter)|now)\b", re.I)


async def about_company(gw: Any, question: str, page_symbol: Optional[str] = None, history: Sequence[Any] = ()) -> bool:
    """Whether a question is about a listed company: one it names (companies.named_in, with its exchange and tax rules), the one a follow-up
    carries over (carryover), or the page's. Never one that asks for advice: it keeps the fixed reply. False when FinLit's company list can't be read in time."""
    try:
        return await asyncio.wait_for(_about(gw, question, page_symbol, history), DECIDE_SECONDS)
    except Exception as e:  # noqa: BLE001
        log.info("ask: which company a question is about is not known (%s): today's answer", type(e).__name__)
        return False


async def _about(gw: Any, question: str, page_symbol: Optional[str], history: Sequence[Any]) -> bool:
    from . import advice, carryover, companies, owndata
    if advice.advice_intent(question):                     # "should I buy X?": the fixed reply, word for word as today
        return False
    _, listed = await companies.load(gw)
    if not listed:
        return False
    if await companies.named_in(gw, question, 1):
        return True
    if owndata.asks(question, history, None):
        return False
    page = str(page_symbol or "").upper()
    if history:
        asked, back = await carryover.resolve(gw, question, history)
        if back:                                           # two companies the chat was about, and "its": the member is asked which
            return True
        if asked != question:                              # the subject comes from the chat: a company's, or a topic's ("and why?" after inflation)
            return follows(question) and bool(await companies.named_in(gw, asked, 1))
    return page in listed and page_asked(question) and not await companies.other_group(gw, question, skip=page)


def follows(question: str) -> bool:
    """Whether a question that took the chat's company asks about it, not something new said in few words ("How do I send money abroad?"). Pure: tested."""
    from . import blueprints, carryover
    q = question or ""
    return page_asked(q) or (not carryover.own_words(q) and not re.search(r"\b(?:I|my)\b", q, re.I) and blueprints.kind_of(q, ["company"], False) != "greeting")


def page_asked(question: str) -> bool:
    """Whether a question on a company's page, naming no company, asks about that company: a word points at it ("this company", "the stock's",
    "And its debt?"), or it asks for a fact a company's own document answers (answerfacts, answernone, or a measure over time) and has no other
    subject. A meaning, a market, a rule or anything about companies in general is not. Pure: tested."""
    from . import answerfacts, answernone, answersaid, routing
    q = " ".join((question or "").split())
    if _THIS.search(q):
        return True
    if _ANY.search(q):
        return False
    if _THE.search(q):
        return True
    if _OTHER.search(q) or routing._ECONOMY_WORDS.search(q) or any(not _MEASURE.match(p) for w in _CAPS.findall(q) for p in re.split(r"[/&'’+-]", w) if p and p != "s"):
        return False
    if _ITS.search(q):
        return True
    measure = bool(routing._FIN_TERMS.search(q))
    short = measure and len(q.split()) <= 3                 # "And margins?"
    return bool(answerfacts.asked(q) or answersaid.asked(q) or short or (measure and _OVER_TIME.search(q)) or (answernone.subject(q) and not routing.off_company(q)))


def reset() -> None:
    """Read the flags again on the next question (the Console's switch calls this when it is moved)."""
    _cache["at"] = 0.0
    _company["at"] = 0.0
