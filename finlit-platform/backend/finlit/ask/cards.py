"""Answer cards without a model (task #767, docs/finlit-ai/PLAN.md B3: "questions the documents answer (what, how much, explain, compare,
define) get a structured card from pieces and live data, with source chips; the 500 most-asked questions precomputed nightly").

A card is given only when FinLit's own documents and data really answer the question; otherwise None and the written answer runs as before.
Six shapes, each strict (every content word of the question must be accounted for, or there is no card):

  define    "what is the repo rate?", "what does ROE mean?", "define CAGR": the Glossary's own entry (meaning, why it matters, how to read it,
            formula), exact name or alias only; asked on a company's page, the company's own figure for that measure is added from its report.
  terms     "difference between CPI and WPI", "P/E vs P/B": two Glossary entries side by side.
  faq       a question the Learn docs already answer word for word ("How concentrated is the cement industry?"): the answer under that question in
            the doc's "Questions people ask" (or "Common questions"), from the section's own HTML; the doc's subject must be named in the question.
  section   "what are the key risks for the cement industry?", "explain the growth drivers of dairy": the doc's section of that topic, its one-line
            answer and its table or its sub-headings, the Full report where the member's plan opens it, else the Quick view.
  figures   "what is TCS's P/E?", "market cap of Infosys": the figures of the company's report (ratios) and its quote, as this member sees them.
  compare   "compare TCS and Infosys", "HDFC Bank vs ICICI Bank ROE": the same figures side by side in a table, same measures and periods.

Every figure on a card is quoted from a piece, the Glossary or FinLit's routes, and every line carries its source in square brackets (the panel's
source chip) with its date. The text passes the advice guard (service.reads_like_advice) or no card is given. Cards cost no model call and use no
question of the month; each is counted as a "computed" answer (ask/api.py served(), the scorecard) and as a card.

Shared cache (CLAUDE.md, "shared caches never mix people or plans"): only cards built from documents and the Glossary are kept in Redis, by the
question's words and by the Learn access tier the member's plan opens ("free" or "paid", learn/search.access_levels), so a Free member never gets a
card holding paid text. Figure cards read the member's own view of the company routes and are never shared.
Nightly (job "ask-cards"): the 500 questions asked most in the last 90 days (the question memory and the Learn question log, counted by their
words; topped up from the team's question bank when fewer were asked) get their document cards built for both tiers, so they answer at once.
ASK_CARDS=off in the server's settings switches cards off (every question then goes to the written answer, as before)."""

from __future__ import annotations

import asyncio
import hashlib
import html as htmllib
import inspect
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import asyncpg

from ..report_format import day_text, fmt_unit, time_ist
from . import companies as C
from .pagecards import range_of
from .qbank import _LIVE, _STOP as QSTOP, _norm as qnorm, _stem
from .calc import calc_card as _calc_plain


def _calc_card(question: str) -> Optional[Dict[str, Any]]:
    """The calculator card (ask/calc.py), in the qualitative shape with ASK_EXPLAIN on (24 Dec 2026): never a new figure, only its own lines."""
    card = _calc_plain(question)
    from . import answershape, shapedcards
    if card is not None and answershape.enabled():
        card = shapedcards.shaped(card, shapedcards.calc_parts(card["text"].split("\n"), question, glossary_index(), term_of), question,
                                  undated=True)
    return card

log = logging.getLogger("finlit.ask.cards")

VERSION = "c1"                       # a new version is never served a card kept by an older one
KEY = "ask:card:{v}:{tier}:{h}"      # a document card, by Learn access tier and the question's words


def version() -> str:
    """The kept cards' version: VERSION, and "s" after it with the qualitative shape on (ASK_EXPLAIN), so a card kept in one shape is never
    served in the other (the switch never mixes shapes)."""
    from .answershape import enabled
    return VERSION + ("s" if enabled() else "")
RUN_KEY = "ask:cards:last"           # the nightly job's last summary (counts only, never a member's question)
NIGHT_SECONDS = 36 * 3600            # a precomputed card lives until after the next night's run
LIVE_SECONDS = 6 * 3600              # a card built on a question keeps its copy for 6 hours (the docs change at night)
TOP = 500                            # the plan: "the 500 most-asked questions precomputed nightly"
LOG_DAYS = 90
LOOKUP_SECONDS = 6.0                 # a card not ready in time is left to the written answer
# A1 (the coordinator, 24 Dec 2026): the 6 s is the whole chain's, in order. A card may use what is left of it, less EXPLAINER_SECONDS kept back for
# the company explainer at the end of the chain, and never more than CARD_MAX_SECONDS: a card that matched and reads several routes on a busy server
# (a comparison of four companies, reads slowed by swap) still answers, and a stalled one leaves the cards after it, and the explainer, their turn.
CARD_MAX_SECONDS = 4.0
EXPLAINER_SECONDS = 1.5
LABEL = "Answer card: FinLit's documents and data, no AI model"
ENGINE = "card"
GLOSSARY_SOURCE = "FinLit Glossary"
LIST_SECONDS = 2.0      # the company list read before a DEFINE_ONLY definition (service.reads_like_advice); slower, the card is held back
FAQ_KEYS = ("faq",)
LIBRARY_SECONDS = 1800.0


def enabled() -> bool:
    return os.environ.get("ASK_CARDS", "on").strip().lower() != "off"


# ------------------------------------------------------------------------------------------------ words
# Words that carry no subject of their own in these shapes: a question made of the subject plus only these is answered by the card.
SOFT = {_stem(w) for w in """sector sectors industry industries india indian listed company companies business businesses space segment""".split()}
FILLER = set(QSTOP) | {_stem(w) for w in """current currently latest today todays now right moment value figure number level stock stocks share shares ltd
limited ratio ratios tell me give show please find check nse bse rs inr whats what's kya hai h hota hoti kitna batao key main major biggest big
important describe list summarise summarize explain overview brief short simple simply plain words term terms concept meaning mean means define
definition the s compare comparison versus vs between both side by face facing affect affecting impact impacting""".split()}


def stems(text: str) -> List[str]:
    return [w for w in qnorm(text) if w]


def content(text: str) -> Set[str]:
    return {w for w in stems(text) if w not in QSTOP and not re.fullmatch(r"[^a-z0-9₹]+", w)}


def qkey(question: str) -> str:
    """The question's words, as the cache key sees them: 'What is ROE?' and 'what is roe' are one card. Pure: tested."""
    return " ".join(stems(question))[:300]


def qhash(question: str) -> str:
    return hashlib.sha1(qkey(question).encode("utf-8")).hexdigest()[:20]   # nosec B324 - a cache key, not a secret


def tier_of(levels: Sequence[str]) -> str:
    return "paid" if "paid" in levels else "free"


_BLOCK = re.compile(r"</?(?:p|div|br|li|ul|ol|tr|td|th|table|thead|tbody|h[1-6]|details|summary|dt|dd|dl|section|blockquote)\b[^>]*>", re.I)


def _plain(fragment: str) -> str:
    """A section's HTML as text: a block tag is a space, an inline tag (a live figure's <span>, <b>, <a>) is nothing, so "₹<span>9,20,843</span>
    Cr" stays "₹9,20,843 Cr". Pure: tested."""
    t = _BLOCK.sub(" ", fragment or "")
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", "", t)).split())


def lead_text(answer_line: Optional[str], first_text: str) -> str:
    """A Learn section's lead as the page shows it: its lead line read as text (A14's audit F4, 26 Dec 2026: a live figure's <span> or a link
    was shown raw), else the section's first sentence. Pure: tested."""
    return _plain(answer_line or "") or sentences(first_text, 1)


def sentences(text: str, n: int) -> str:
    """The first n sentences of a text (never cut inside 12.4% or ₹1.2 L Cr). Pure: tested."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9₹(“\"])", (text or "").strip())
    return " ".join(parts[:n]).strip()


# ------------------------------------------------------------------------------------------------ the Glossary
_GLOSS: Dict[str, Any] = {}


def _gkey(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def glossary_index() -> Dict[str, Dict[str, Any]]:
    """Every name an entry may be asked by -> the entry. An entry's own name (and its name without brackets) is taken first, then the short forms
    in aliases, then the short forms in its name's brackets, so an exact name never loses to another entry's alias ("Other income", "Stock (share)"; the
    coordinator's live fault of 26 Dec 2026: "What is a stock?" gave Inventory)."""
    if not _GLOSS:
        from .pages import glossary_terms
        idx: Dict[str, Dict[str, Any]] = {}
        terms = glossary_terms()

        def put(name: str, t: Dict[str, Any]) -> None:
            k = _gkey(name)
            if len(k) >= 2:
                idx.setdefault(k, t)
                bare = _gkey(re.sub(r"\s*\([^)]*\)\s*", " ", name))   # "Accounts receivable (debtors)" is also "accounts receivable"
                if len(bare) >= 2:
                    idx.setdefault(bare, t)
        for t in terms:
            put(t.get("term", ""), t)
        for t in terms:
            for name in t.get("aliases") or []:
                put(name, t)
        for t in terms:                          # the short forms in a name's brackets only fill gaps ("Nifty 500, Midcap 150, Smallcap 250")
            for short in re.findall(r"\(([^()]*)\)", t.get("term", "")):
                put(short, t)
        _GLOSS["idx"] = idx
    return _GLOSS["idx"]


# Everyday words with a commoner investor meaning than the entry an alias would give (the coordinator, 26 Dec 2026): the entry a beginner means,
# or None for no card. "Inventory" only when the question says inventory, stock-in-trade or stock on the balance sheet. A rule that a one-word
# question never reaches a multi-word entry through part of its name was measured on every Glossary form and lost 100+ right answers ("Sharpe",
# "Cash", "Breakout"), so the words are listed here instead.
EVERYDAY = {"stock": "Stock (share)", "stocks": "Stock (share)", "security": "Securities", "securities": "Securities", "interest": None,
            "gross margin": "Gross profit margin", "term deposit": "Fixed deposit", "industry breadth": "Stocks rising (industry breadth)",
            "leverage ratio": "Leverage multiple",
            # OWN-AI's list (26 Dec 2026, every one-word alias that resolved to another entry): the investor meaning, or no card for a plain
            # word or a site label that an alias would have turned into a neighbouring entry
            # "profit" and "investing" left the list when each got its own Glossary entry (AI-CONTENT and the coordinator, 26 Dec 2026): the
            # entry under the word's own name is the answer, so no neighbouring entry needs keeping out
            "turnover": "Revenue (sales)", "call": "Option (call and put)", "put": "Option (call and put)",
            **{w: None for w in ("financing", "offer", "carry", "promote", "sponsor", "retention", "gap", "average", "strong", "healthy",
                                 "terms", "pipeline", "sovereign", "investments", "reserves", "acquirer", "issuer", "mom", "employees", "seasonal",
                                 "queries", "ranked", "confirmed", "fading", "gaining", "weakening", "washout", "thrust", "stretched", "delisting",
                                 "price", "tax", "credit")}}
INVENTORY = re.compile(r"\bstock[- ]in[- ]trade\b|\bstocks? (?:on|in) (?:the|a|its) balance sheet\b", re.I)


def term_of(text: str) -> Optional[Dict[str, Any]]:
    """The Glossary entry whose name or alias is exactly this text (an article or 'ratio' around it is allowed). Pure over the data file: tested."""
    t = re.sub(r"^(?:an?|the)\s+", "", (text or "").strip().strip("?.!\"' ").lower())
    idx = glossary_index()
    if INVENTORY.search(t):
        return idx.get(_gkey("inventory"))
    if t in EVERYDAY:
        name = EVERYDAY[t]
        return idx.get(_gkey(name)) if name else None
    for cand in (t, re.sub(r"\s+ratio$", "", t), t + " ratio", re.sub(r"s$", "", t)):
        hit = idx.get(_gkey(cand))
        if hit:
            return None if qualified_bare(cand, hit) or listed_inside(cand, hit) else hit
    return None


def listed_inside(asked: str, entry: Dict[str, Any]) -> bool:
    """The coordinator (30 Dec 2026, point C): a word listed inside a bigger entry's brackets ("STT" in "Trading charges (brokerage, STT,
    stamp duty and others)") is not that entry's meaning when a Learn row asks of the word itself ("What is STT, and how much is it ...?"):
    the row leads. With the explained answers on only. Pure over the data files: tested."""
    from .ladder import branch_rules
    m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", str(entry.get("term") or ""))
    if not m or not branch_rules() or "," not in m.group(2) or _gkey(asked) == _gkey(m.group(1)):
        return False
    inside = {_gkey(x.strip()) for x in re.split(r",|\band\b", m.group(2)) if x.strip()}
    if _gkey(asked) not in inside:
        return False
    return bool(_row_asking(asked))


def _row_asking(word: str) -> Optional[str]:
    """A Learn row whose own question asks what the word is ("What is STT, and ...?"), or None."""
    from .ladder import _pack_faqs
    w = re.escape(" ".join(str(word or "").split()))
    rx = re.compile(r"^what (?:is|are) (?:an? |the )?" + w + r"\b", re.I)          # the word from the Glossary's own names, never member text
    return next((f[3] for f in _pack_faqs() if rx.match(f[3])), None)


def qualified_bare(asked: str, entry: Dict[str, Any]) -> bool:
    """The coordinator (29 Dec 2026, 16:27 IST): an entry whose name carries a qualifier in brackets ("Short selling (reported)", "Leverage
    ratio (banking)") is not the plain meaning of the bare term, unless the bare term is one of its aliases. With the explained answers on
    only. Pure over the data file: tested."""
    from .ladder import branch_rules
    m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", str(entry.get("term") or ""))
    if not m or not branch_rules():
        return False
    bare, qual = m.group(1), m.group(2)
    aliases = {_gkey(a) for a in entry.get("aliases") or []}
    if _gkey(qual) in aliases or len(qual.split()) > 2 or any(c.isupper() for c in qual) or _gkey(bare) in aliases:
        return False                                  # a short form, an expansion or a synonym in the brackets: the plain meaning
    return _gkey(asked) == _gkey(bare)


_DEFINE = [re.compile(p, re.I) for p in (
    r"^(?:what|wat|wht)(?:'s|\s+is|\s+are)\s+(?:an?\s+|the\s+)?(?:meaning\s+of\s+|term\s+(?!deposits?\b|loans?\b|insurance\b|plans?\b|sheets?\b|structure\b|life\b|premium\b)|concept\s+of\s+)?(?P<t>[^?]{2,60}?)"
    r"(?:\s*,?\s*(?:and\s+)?(?:how\s+(?:is\s+it|are\s+they|is\s+this)\s+(?:calculated|measured|computed|worked\s+out|read)|how\s+does\s+it\s+work|"
    r"why\s+(?:does\s+it|do\s+they|is\s+it)\s+(?:matter|important)|why\s+(?:do|would|should)\s+(?:i|you|we|one)\s+need\s+(?:it|one|them|this)|explained\s+(?:simply|in\s+plain\s+words)|in\s+plain\s+words|"
    r"(?:explained\s+)?with\s+an?\s+(?:simple\s+|investing\s+|real\s+|everyday\s+)?example))?\s*\??$",
    r"^what\s+does\s+(?:an?\s+|the\s+)?(?P<t>[^?]{2,60}?)\s+(?:mean|stand\s+for)\s*\??$",
    # the qualitative shape's follow-up (24 Dec 2026): "How is P/E worked out?" is the entry's formula, read on its definition card
    r"^how\s+(?:is|are|do\s+(?:you|i|we))\s+(?:an?\s+|the\s+)?(?P<t>[^?]{2,50}?)\s+(?:worked\s+out|calculated|computed|measured)\s*\??$",
    r"^(?:define|definition\s+of|meaning\s+of|explain\s+(?:the\s+)?(?:term|concept|meaning\s+of)|explain)\s+(?:an?\s+|the\s+)?(?P<t>[^?]{2,60}?)\s*\??$",
    r"^(?P<t>[^?]{2,60}?)\s+(?:meaning|definition|kya\s+(?:hota|hoti)\s+(?:hai|h)|kya\s+(?:hai|h))\s*\??$",
    # EST-11 (AI-CONTENT, 23 Dec 2026): "Should I trust a target price? What does it actually mean?": the term the first sentence names, its
    # meaning asked in the second (the advice gate lets only this through for no company; a decision asked beside it is refused there)
    r"^[^?]{0,80}\b(?:an?|any|the)\s+(?P<t>[^?]{2,40}?)\s*\?\s*what\s+does\s+(?:it|that|this)\s+(?:actually\s+|really\s+|exactly\s+)?mean\s*\??$",
)]
_TERMS = [re.compile(p, re.I) for p in (
    r"^(?:what(?:'s|\s+is)\s+|explain\s+)?(?:the\s+)?difference\s+between\s+(?:an?\s+|the\s+)?(?P<a>[^?]{2,50}?)\s+and\s+(?:an?\s+|the\s+)?(?P<b>[^?]{2,50}?)\s*\??$",
    r"^(?P<a>[^?]{2,40}?)\s+(?:vs\.?|versus|v/s)\s+(?P<b>[^?]{2,40}?)\s*\??$",
    r"^what\s+(?:is|are)\s+(?:an?\s+|the\s+)?(?P<a>[^?,]{2,50}?)\s*,?\s*and\s+how\s+(?:is\s+it|are\s+they|does\s+it\s+differ|do\s+they\s+differ)"
    r"(?:\s+(?:different|differ))?\s+from\s+(?:an?\s+|the\s+)?(?P<b>[^?]{2,50}?)\s*\??$",
    # task #843: "What are contango and backwardation?": two Glossary entries asked together (a single entry of that name is tried first, as a definition)
    r"^what\s+(?:is|are)\s+(?:an?\s+|the\s+)?(?P<a>[^?,]{2,40}?)\s+and\s+(?:an?\s+|the\s+)?(?P<b>[^?,]{2,40}?)\s*\??$",
)]


_OF_TAIL = re.compile(r"^(?P<x>.+?)\s+(?:breakdown|analysis|decomposition|split|formula|model)\s+of\s+.+$", re.I)


_BRACKETS = re.compile(r"\([^()]*\)")


def _no_brackets(text: str) -> str:
    """The text without its bracketed parts, spaces closed up. Linear: a bracket's inside holds no bracket, so nothing is scanned twice
    (CodeQL: no polynomial pattern on a member's question)."""
    return " ".join(_BRACKETS.sub(" ", text).split())


def term_written_otherwise(t: str) -> Optional[Dict[str, Any]]:
    """The Glossary entry for a term written another way (AI-CONTENT's head-to-head classification, 22 Dec 2026): examples in brackets left
    out ("factor ETFs (momentum, low volatility, quality)"), two names for one entry ("smart-beta or factor ETFs": both, or the first with the
    second's last word, must name the same entry), or "the DuPont breakdown of ROE" read as DuPont. Pure: tested."""
    t = _no_brackets(t or "")
    hit = term_of(t)
    if hit:
        return hit
    m = re.fullmatch(r"(?P<a>[^,]{2,40}?)\s+or\s+(?P<b>[^,]{2,40})", t, re.I)
    if m:
        b = term_of(m.group("b"))
        tail = m.group("b").split()[-1]
        a = term_of(m.group("a")) or term_of(f"{m.group('a')} {tail}")
        if a and b and a.get("id") == b.get("id"):
            return a
        return None
    m = _OF_TAIL.match(t)
    return term_of(m.group("x")) if m else None


def define_term(question: str) -> Optional[Dict[str, Any]]:
    q = " ".join((question or "").split())
    bare = _no_brackets(q)                         # examples in brackets ("factor ETFs (momentum, low volatility, quality)")
    for text in dict.fromkeys((q, bare)):
        for rx in _DEFINE:
            m = rx.match(text)
            if m:
                t = term_of(m.group("t")) or term_written_otherwise(m.group("t"))
                if t and (t.get("example") or not re.search(r"\bexample\b", q, re.I)):   # an example asked for and none kept: no card
                    return t
    plain = _IN_CONTEXT.sub(r"\1", q)               # "What is GMP in an IPO?" is "What is GMP?" (the coordinator, 28 Dec 2026, #2873 point B)
    if plain != q and not re.search(r"\b(?:[A-Z][a-z]+|US|UK|EU|USA)\b|\b(?:now|today|currently|this|last|next)\b", _IN_CONTEXT.match(q).group(2)):
        t = define_term(plain)                       # a place or a time asks the level ("the repo rate in India"), never the meaning
        if t and _context_is_its_own(_IN_CONTEXT.match(q).group(2), t):
            return t                                 # "in an IPO": GMP's own meaning names IPOs; never "the lock-in period for ELSS funds"
    owned = _OWNED.match(q)
    if owned:                                        # "What is a company's order book?" asks the meaning of Order book, whose meaning names
        from .ladder import branch_rules             # companies (the coordinator, 30 Dec 2026, point 7); never "a bank's NPA ratio now"
        t = define_term(f"{owned.group(1)} {owned.group(3)}{owned.group(4) or ''}?") if branch_rules() else None
        if t and owned.group(2).lower() in _OWNERS and _context_is_its_own(owned.group(2), t):
            return t                                 # a generic owner only: "India's unemployment rate" asks India's level
    return None


_OWNERS = frozenset({"company", "companies", "fund", "funds", "bank", "banks", "firm", "firms", "business", "businesses", "stock", "stocks",
                     "share", "shares", "scheme", "schemes", "bond", "bonds", "investor", "investors", "portfolio", "etf", "insurer", "nbfc"})


_OWNED = re.compile(r"^((?:what|wat)(?:'s|\s(?:is|are|does))\s)(?:an?\s|the\s)?([a-z]{2,20})(?:'s|s')\s([a-z][a-z-]{1,30}(?:\s[a-z][a-z-]{1,30}){0,2})"
                    r"(\smean)?\s?\??$", re.I)


def _context_is_its_own(context: str, t: Dict[str, Any]) -> bool:
    """Whether every word of a question's context ("in an IPO", "of a stock") is in the term's own Glossary meaning, so the context asks
    nothing the meaning does not already say. Pure."""
    said = {w.lower().rstrip("s")[:5] for w in re.findall(r"[A-Za-z]{2,}", " ".join(str(t.get(k) or "") for k in ("term", "meaning")))}
    words = [w for w in re.findall(r"[A-Za-z&]{2,}", context) if w.lower() not in ("in", "for", "of", "during", "when", "on", "an", "the")]
    return bool(words) and all(w.lower().rstrip("s")[:5] in said for w in words)


_IN_CONTEXT = re.compile(r"^((?:what|wat)(?:'s|\s(?:is|are))\s(?:an?\s|the\s)?[^?\s]{2,30}(?:\s[^?\s]{2,30})?|what\sdoes\s(?:an?\s|the\s)?"
                         r"[^?\s]{2,30}(?:\s[^?\s]{2,30})?\smean)\s((?:in|for|of|during|when|on)\s(?:an?\s|the\s)?[^?\s]{2,30}(?:\s[^?\s]{2,30}){0,2})"
                         r"\s?\?$", re.I)


def inside_term(text: str) -> Optional[Dict[str, Any]]:
    """For a word not held as a term ("futures"): the held entry whose name is that word and one more ("Futures contract"); of several
    ("Futures contract", "Futures price"), the one whose meaning names none of the others (a futures price is defined through the contract).
    With the explained answers on (the coordinator, 30 Dec 2026, point 8). Pure over the data file: tested."""
    from .ladder import branch_rules
    t = re.sub(r"^(?:an?|the) ", "", " ".join((text or "").split()).strip("?.!\"' ").lower())   # words joined by one space: linear
    if not branch_rules() or not re.fullmatch(r"[a-z][a-z-]{2,30}", t):
        return None
    heads = {t, t[:-1] if t.endswith("s") else t + "s"}
    found: Dict[str, Dict[str, Any]] = {}
    for e in glossary_index().values():
        bare = re.sub(r" ?\([^()]{0,120}\)$", "", " ".join(str(e.get("term") or "").split())).lower()
        words = bare.split()
        if len(words) == 2 and words[0] in heads:
            found[bare] = e
    plain = [e for name, e in found.items() if not any(other in str(e.get("meaning") or "").lower() for other in found if other != name)]
    return plain[0] if len(plain) == 1 else None


def two_terms(question: str) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    q = " ".join((question or "").split())
    for rx in _TERMS:
        m = rx.match(q)
        if m:
            a, b = term_of(m.group("a")), term_of(m.group("b"))
            if bool(a) != bool(b):                      # one side held only inside a held entry's name ("futures": Futures contract)
                a, b = a or inside_term(m.group("a")), b or inside_term(m.group("b"))
            if not a and " " in m.group("b").strip():   # a shared last word: "growth and IDCW options" = growth option, IDCW option
                words = m.group("b").strip().split()
                tail = words[-1]
                a = term_of(f"{m.group('a')} {tail}") or term_of(f"{m.group('a')} {tail.rstrip('s')}")
                b = b or term_of(" ".join(words[:-1]) + " " + tail.rstrip("s")) or term_of(" ".join(words[:-1]))
            if a and b:
                return a, b             # the same entry for both ("CPI and WPI"): that entry explains both, as one definition
    return None


def _gloss_link(t: Dict[str, Any]) -> Dict[str, str]:
    return {"to": f"/glossary#{t.get('id')}", "label": f"Glossary: {str(t.get('term'))[:48]}"}


def define_card(t: Dict[str, Any]) -> Dict[str, Any]:
    src = f"[{GLOSSARY_SOURCE}: {t.get('term')}]"
    lines = [f"{t.get('term')}: {t.get('meaning')} {src}"]
    if t.get("why"):
        lines.append(f"- Why it matters: {t['why']} {src}")
    if t.get("how"):
        lines.append(f"- How to read it: {t['how']} {src}")
    if t.get("formula"):
        lines.append(f"- Formula: {t['formula']} {src}")
    ex = t.get("example")
    if ex:      # the Glossary's Worked example is 3 to 5 numbered steps (glossary_parts.py); an older entry may keep one sentence
        steps = [" ".join(str(x).split()) for x in ex] if isinstance(ex, list) else [" ".join(str(ex).split())]
        lines.append("- Example: " + " ".join(steps) + f" {src}")     # the steps in order, as one line (no step numbers: every figure is the entry's own)
    if t.get("finlit"):
        lines.append(f"- On FinLit: {t['finlit']} {src}")
    card = {"kind": "define", "text": "\n".join(lines), "pages": [_gloss_link(t)], "sources": ["lookup_glossary"], "shared": True,
            "subject": {"kind": "concept", "id": str(t.get("id") or "")[:80]}, "term": str(t.get("term") or "")[:80]}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on
    if answershape.enabled():
        from .service import DEFINE_ONLY
        term = str(t.get("term") or "")
        card = shapedcards.shaped(card, shapedcards.define_parts(t, glossary_index(), GLOSSARY_SOURCE), "",
                                  term if term.strip().lower() in DEFINE_ONLY else None)
    return card


def terms_card(*ts: Dict[str, Any]) -> Dict[str, Any]:
    """Two to four Glossary entries side by side."""
    def cell(s: Any) -> str:
        return " ".join(str(s or "—").replace("|", "/").split())
    rows = [("What it is", "meaning"), ("Why it matters", "why"), ("How to read it", "how")]
    if any(t.get("formula") for t in ts):
        rows.append(("Formula", "formula"))
    names = [str(t.get("term")) for t in ts]
    lines = [f"{', '.join(names[:-1])} and {names[-1]}, side by side from the FinLit Glossary. [{GLOSSARY_SOURCE}]",
             "| | " + " | ".join(cell(n) for n in names) + " |", "|---|" + "---|" * len(ts)]
    lines += [f"| {name} | " + " | ".join(cell(t.get(k)) for t in ts) + " |" for name, k in rows]
    card = {"kind": "terms", "text": "\n".join(lines), "pages": [_gloss_link(t) for t in ts], "sources": ["lookup_glossary"], "shared": True,
            "subject": {"kind": "concept", "id": str(ts[0].get("id") or "")[:80]}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on: two entries only
    if answershape.enabled():
        card = shapedcards.shaped(card, shapedcards.terms_parts(list(ts), lines[1:], GLOSSARY_SOURCE, sentences))
    return card


# The question is matched after its whitespace is collapsed to single spaces, so the patterns use one literal space (no \s* round a lazy group:
# CodeQL's polynomial-backtracking check, PR #1864).
_MANY = re.compile(r"^(?:(?:what(?:'s| is| are) |explain )?(?:the )?differences? between|compare) (?P<l>[^?]{5,160}?) ?[?.]?$", re.I)


def many_terms(question: str) -> Optional[List[Dict[str, Any]]]:
    """Three or four Glossary entries a question asks to tell apart ("the difference between revenue, EBITDA, operating profit and net
    profit"): every one must be a Glossary entry, each a different one, and nothing else asked. Pure over the data file: tested."""
    m = _MANY.match(" ".join((question or "").split()))
    if not m:
        return None
    parts = [p.strip() for p in re.split(r" ?, ?(?:and )?| and ", m.group("l")) if p.strip()]
    if not 3 <= len(parts) <= 4:
        return None
    out: List[Dict[str, Any]] = []
    for p in parts:
        t = term_of(re.sub(r"^(?:an?|the)\s+", "", p, flags=re.I))
        if not t or any(t.get("id") == o.get("id") for o in out):
            return None
        out.append(t)
    return out


# ------------------------------------------------------------------------------------------------ the Learn library (docs, FAQ pairs)
LEVEL_RANK = {"industry": 0, "sector": 1, "sub": 2, "macro": 3, "economy": 4, "index": 5, "tool": 6}
GENERIC = {_stem(w) for w in "product products service services other related misc & and miscellaneous".split()}


@dataclass
class Doc:
    doc_id: str
    name: str
    title: str
    slug: str
    level: str
    keys: frozenset


@dataclass
class Pair:
    doc_id: str
    view: str
    section_key: str
    section: str
    access: str
    as_of: Any
    question: str
    answer: str
    words: frozenset


@dataclass
class Library:
    docs: Dict[str, Doc] = field(default_factory=dict)
    pairs: List[Pair] = field(default_factory=list)
    at: float = 0.0


def doc_keys(name: str) -> frozenset:
    return frozenset(w for w in content(name) if w not in GENERIC)


_SUMMARY = re.compile(r"<details[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>", re.I | re.S)


def faq_pairs(body_html: str) -> List[Tuple[str, str]]:
    """(question, answer) of every <details><summary>question?</summary>answer</details> in a section. Pure: tested."""
    out = []
    for q, a in _SUMMARY.findall(body_html or ""):
        q, a = _plain(q), _plain(a)
        if q.endswith("?") and a:
            out.append((q, a))
    return out


_LIB = Library()


async def library(conn: Any, fresh: bool = False) -> Library:
    """Every live doc's name and every FAQ pair, read once per half hour per process (about 2,600 short pairs)."""
    if not fresh and _LIB.docs and time.monotonic() - _LIB.at < LIBRARY_SECONDS:
        return _LIB
    lib = Library(at=time.monotonic())
    for r in await conn.fetch("SELECT doc_id, name, coalesce(title, name) AS title, slug, level FROM doc WHERE status = 'live'"):
        lib.docs[r["doc_id"]] = Doc(r["doc_id"], r["name"], r["title"], r["slug"], r["level"], doc_keys(r["name"]))
    rows = await conn.fetch(
        "SELECT doc_id, view, section_key, title, access, as_of, body_html FROM doc_section "
        "WHERE is_current AND NOT coalesce(held, false) AND section_key = ANY($1::text[]) AND body_html LIKE '%<summary%'", list(FAQ_KEYS))
    for r in rows:
        if r["doc_id"] not in lib.docs:
            continue
        for q, a in faq_pairs(r["body_html"]):
            lib.pairs.append(Pair(r["doc_id"], r["view"], r["section_key"], r["title"], r["access"], r["as_of"], q, a, frozenset(content(q))))
    _LIB.docs, _LIB.pairs, _LIB.at = lib.docs, lib.pairs, lib.at
    return _LIB


def named_docs(words: Set[str], lib: Library) -> List[Doc]:
    """The docs whose whole name (its distinctive words) is in the question, most specific first. Pure: tested."""
    hits = [d for d in lib.docs.values() if d.keys and d.keys <= words]
    hits.sort(key=lambda d: (-len(d.keys), LEVEL_RANK.get(d.level, 9), d.doc_id))
    return hits


def one_doc(words: Set[str], lib: Library) -> Optional[Doc]:
    """The doc the question names, when it names one clearly: the most specific name, and no other doc with an equally specific one of another
    level ranking first."""
    hits = named_docs(words, lib)
    if not hits:
        return None
    best = hits[0]
    rivals = [d for d in hits[1:] if len(d.keys) == len(best.keys) and LEVEL_RANK.get(d.level, 9) == LEVEL_RANK.get(best.level, 9)]
    return None if rivals else best


def cite(doc: Doc, section: str, heading: str, as_of: Any) -> str:
    from ..learn.search import cite_of
    return cite_of(doc.title, section, heading, as_of)


# The subject rule (22 Dec 2026, OWN-AI's measurement: on 470 unseen questions 4 of faq_match's 6 matches were another industry's FAQ). No page
# context reaches a card on the member path, so a question that points at a page ("this industry", "here", "they") has no subject here, and
# words that only name a measure ("grew", "fastest", "capacity") are not a subject. Shared with OWN-AI's FAQ matcher (ask/faq.py), so the two
# never answer one question differently.
_POINTS = re.compile(r"\b(?:this|these|they|them|their|here|its)\b", re.I)   # OWN-AI's shared list (ask/faq.py adds advice and "my" terms on top)


def points_at_page(question: str) -> bool:
    """True when the question points at a page or something said before ("this industry", "here", "they", "its") instead of naming it. "it" alone
    is not on the list: it is common in self-contained questions ("is it taxed?")."""
    return bool(_POINTS.search(question or ""))


def names_subject(question: str, keys: Any) -> bool:
    """True when the member's own question names the doc's subject (one of its name's words), not only words it shares with a pair."""
    return bool(set(content(question)) & set(keys))


def faq_match(question: str, lib: Library, levels: Sequence[str]) -> Optional[Pair]:
    """The FAQ pair that is this question: every word of the question is in the pair's question or its doc's name, the pair's own words are all
    asked (one may be missing from a long one), and the member's question itself names the doc's subject (the subject rule above). Questions
    about now ("today", "current") are left to the live answer, and a question that points at a page matches nothing. Pure over the library:
    tested."""
    if _LIVE.search(question or "") or points_at_page(question):
        return None
    q = {w for w in content(question) if w not in SOFT}
    if len(q) < 2:
        return None
    from .ladder import _WHICH_ASKED, _WHICH_ROW, branch_rules
    which = bool(branch_rules() and _WHICH_ASKED.match(" ".join((question or "").split())))   # #2900 B3, switch on only: "Which countries
    best: List[Tuple[int, int, Pair]] = []                                                  # ...?" is never a "How much ...?" pair
    for p in lib.pairs:
        if p.access not in levels:
            continue
        if which and not _WHICH_ROW.match(p.question.strip()):
            continue
        d = lib.docs.get(p.doc_id)
        if d is None:
            continue
        own = {w for w in p.words if w not in SOFT}
        if not (q <= own | d.keys) or not (q & d.keys or own & d.keys):
            continue
        missing = own - q - d.keys
        if len(missing) > (1 if len(own) >= 4 else 0):
            continue
        if not d.keys <= q | own:        # the doc's whole subject is in the question or in the pair's own question
            continue
        if not names_subject(question, d.keys):     # and the member's own question names it (the subject rule)
            continue
        full_named = 0 if d.keys <= q else 1
        best.append((full_named, len(missing), p))
    if not best:
        return None
    best.sort(key=lambda x: (x[0], x[1], LEVEL_RANK.get(lib.docs[x[2].doc_id].level, 9), 0 if x[2].view == "full" else 1, x[2].doc_id))
    top = best[0]
    rivals = {x[2].doc_id for x in best if x[:2] == top[:2] and LEVEL_RANK.get(lib.docs[x[2].doc_id].level, 9) == LEVEL_RANK.get(lib.docs[top[2].doc_id].level, 9)}
    if len(rivals) > 1:
        return None                      # two docs answer it the same way: not clear which the member means
    return top[2]


SUBJECT_OF_LEVEL = {"industry": "sector", "sector": "sector", "sub": "sector", "macro": "economy", "economy": "economy", "index": "market"}


def doc_subject(doc: Doc) -> Dict[str, str]:
    """What a document card is about, for the panel (ask/api.py answer_subject's kinds) and the disclaimer under it."""
    return {"kind": SUBJECT_OF_LEVEL.get(doc.level, "general"), "id": re.sub(r"[^a-z0-9-]+", "-", doc.name.lower()).strip("-")[:80]}


def faq_card(p: Pair, lib: Library) -> Dict[str, Any]:
    d = lib.docs[p.doc_id]
    c = cite(d, p.section, p.question, p.as_of)
    lines = [f"{p.question}", f"{p.answer} [{c}]"]
    link = {"to": f"{d.slug}{'?view=full' if p.view == 'full' else ''}#{p.section_key}", "label": f"Learn: {d.name}"[:60]}
    return {"kind": "faq", "text": "\n".join(lines), "pages": [link], "sources": ["search_documents"], "shared": True,
            "access": p.access, "subject": doc_subject(d)}


# Section topics: the words that ask for a section, and the section keys that hold it (docs/finlit-ai: the Learn templates' keys).
TOPICS: List[Tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in (
    ("risk", r"\b(?:key |main |major |biggest )?(?:risks?|threats?|shocks?|headwinds|what could go wrong)\b"),
    ("drivers", r"\b(?:key |main )?(?:growth )?(?:drivers?|tailwinds)\b|\bwhat drives\b"),
    ("money", r"\bmakes? (?:its |their )?money\b|\bbusiness model\b|\brevenue model\b|\bearns? (?:its |their )?(?:money|revenue|profits?)\b"),
    ("pol", r"\b(?:government )?(?:polic(?:y|ies)|regulations?|rules?|regulators?)\b(?: and (?:polic(?:y|ies)|regulations?|rules?))?"),
    ("changed", r"\bwhat(?:'s| has| have)? changed\b|\b(?:recent|latest) changes\b"),
    ("demand", r"\bmarket size\b|\bhow big is\b|\bsize of (?:the )?market\b"),
    ("cal", r"\bdates ahead\b|\bupcoming (?:events|dates)\b|\bevent calendar\b|\b(?:key |important |upcoming )?dates\b|\bcalendar\b|"
            r"\b(?:data |economic )?releases?(?: dates?)?\b|\bwhat(?:'s| is) due\b|\bdue dates?\b"),
    ("ind", r"\bindicators? to watch\b|\bkey indicators\b|\bwhat to watch\b|\bwatch\b"),
    ("gloss", r"\b(?:key |the )?terms used\b|\bjargon\b"),
    ("cos", r"\b(?:which|what) companies\b|\b(?:key|major|main|biggest|largest|top) (?:companies|players)\b|\bwho are the (?:players|companies)\b"),
)]
# The words around what to watch and when, removed with the topic (M6-29: "What should an investor watch in the next three months ...").
WATCH_WORDS = re.compile(r"\b(?:should |must |can )?(?:an? |the )?investors?\b|\bshould\b|\b(?:in |over )?(?:the )?(?:next|coming) (?:few |one |two |three |"
                         r"four |six |\d+ )?(?:days|weeks|months|quarters?)\b|\bdata\b|\bmatters?\b", re.I)
SECTION_LEAD = re.compile(r"^(?:what|which|who|how)\b|^(?:explain|list|describe|summari[sz]e|tell me about|give me)\b", re.I)


def section_ask(question: str, lib: Library) -> Optional[Tuple[str, Doc]]:
    """(section key, doc) when the question asks for one topic of one named doc and nothing else. Pure over the library: tested."""
    q = " ".join((question or "").split())
    if _LIVE.search(q) or not SECTION_LEAD.search(q):
        return None
    found = [(k, rx.search(q)) for k, rx in TOPICS]
    found = [(k, m) for k, m in found if m]
    if [k for k, _ in found] == ["cal", "ind"]:          # M6-29: what to watch and its dates: the dates ahead (B3, 23 Dec 2026)
        found = found[:1]
    if len(found) != 1:
        return None
    key, rx = found[0][0], dict(TOPICS)[found[0][0]]
    rest = rx.sub(" ", q)
    if key in ("cal", "ind"):
        rest = dict(TOPICS)["ind"].sub(" ", WATCH_WORDS.sub(" ", rest))
    words = content(rest)
    doc = one_doc(words, lib)
    if doc is None:
        return None
    left = {w for w in words - doc.keys if w not in FILLER and w not in SOFT and w not in GENERIC}
    if left - {_stem(w) for w in "for of in on to the do does make money earn".split()}:
        return None
    return key, doc


async def section_card(conn: Any, key: str, doc: Doc, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    secs = await conn.fetch(
        "SELECT view, section_key, title, access, as_of, answer_line FROM doc_section WHERE doc_id = $1 AND section_key = $2 AND is_current "
        "AND NOT coalesce(held, false) AND access = ANY($3::text[]) ORDER BY (view = 'full') DESC LIMIT 1", doc.doc_id, key, list(levels))
    if not secs:
        return None
    s = secs[0]
    pieces = await conn.fetch(
        "SELECT heading, text, table_rows, as_of FROM ai_piece WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND access = ANY($4::text[]) "
        "ORDER BY piece_no", doc.doc_id, s["view"], key, list(levels))
    if not pieces:
        return None
    c = cite(doc, s["title"], "", s["as_of"])
    lead = lead_text(s["answer_line"], pieces[0]["text"])
    if not lead:
        return None
    lines = [f"{s['title']}: {doc.name} (FinLit Learn, {'Full report' if s['view'] == 'full' else 'Quick view'})", f"{lead} [{c}]"]
    rows = next((list(p["table_rows"]) for p in pieces if p["table_rows"]), [])
    subs = [p for p in pieces if p["heading"] and p["heading"] != s["title"] and "(part " not in p["heading"] and (p["text"] or "").strip()]
    if subs:
        for p in subs[:6]:
            lines.append(f"- {p['heading']}: {sentences(p['text'], 1)} [{cite(doc, s['title'], p['heading'], p['as_of'])}]")
    elif len(rows) >= 2:
        cells = [[x.strip().replace("|", "/") for x in r.split(" · ")] for r in rows[:9]]
        width = len(cells[0])
        cells = [r for r in cells if len(r) == width]
        if len(cells) < 2:
            return None
        lines.append("| " + " | ".join(cells[0]) + " |")
        lines.append("|" + "---|" * width)
        lines += ["| " + " | ".join(r) + " |" for r in cells[1:]]
        lines.append(f"Source: {c}")
    else:
        body = sentences(" ".join((p["text"] or "") for p in pieces), 5)
        if not body or body == lead:
            return None
        lines.append(f"- {body} [{c}]")
    link = {"to": f"{doc.slug}{'?view=full' if s['view'] == 'full' else ''}#{key}", "label": f"Learn: {doc.name}"[:60]}
    return {"kind": "section", "text": "\n".join(lines), "pages": [link], "sources": ["search_documents"], "shared": True, "access": s["access"],
            "subject": doc_subject(doc)}


# ------------------------------------------------------------------------------------------------ company figures (the member's own view)
# (key, where, the words people write); where: "quote" (the report's quote: price, market cap, 52-week range) or "ratios" (the report's ratios)
METRICS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("pe", "ratios", ("p e ratio", "p e", "pe ratio", "pe", "price to earnings ratio", "price to earnings", "price earnings ratio", "price earnings")),
    ("pb", "ratios", ("p b ratio", "p b", "pb ratio", "pb", "price to book ratio", "price to book", "price book")),
    ("ps", "ratios", ("p s ratio", "p s", "price to sales ratio", "price to sales")),
    ("ev_ebitda", "ratios", ("ev ebitda", "ev to ebitda", "enterprise value to ebitda")),
    ("roe", "ratios", ("roe", "return on equity")),
    ("roce", "ratios", ("roce", "return on capital employed")),
    ("roa", "ratios", ("roa", "return on assets")),
    ("net_margin", "ratios", ("net profit margin", "net margin", "profit margin", "npm")),
    ("operating_margin", "ratios", ("operating profit margin", "operating margin", "opm")),
    ("ebitda_margin", "ratios", ("ebitda margin",)),
    ("debt_to_equity", "ratios", ("debt to equity ratio", "debt to equity", "debt equity ratio", "debt equity", "d e ratio", "d e")),
    ("current_ratio", "ratios", ("current ratio",)),
    ("interest_coverage", "ratios", ("interest coverage ratio", "interest coverage")),
    ("dividend_yield", "ratios", ("dividend yield",)),
    ("dividend_payout", "ratios", ("dividend payout ratio", "dividend payout", "payout ratio")),
    ("revenue_cagr_3y", "ratios", ("3 year sales cagr", "3y sales cagr", "3 year revenue cagr", "3y revenue cagr", "3 year sales growth", "3 year revenue growth")),
    ("revenue_cagr_5y", "ratios", ("5 year sales cagr", "5y sales cagr", "5 year revenue cagr", "5y revenue cagr", "5 year sales growth", "5 year revenue growth",
                                   "sales cagr", "revenue cagr")),
    ("profit_cagr_3y", "ratios", ("3 year profit cagr", "3y profit cagr", "3 year profit growth")),
    ("profit_cagr_5y", "ratios", ("5 year profit cagr", "5y profit cagr", "5 year profit growth", "profit cagr")),
    ("sales_growth_latest", "ratios", ("sales growth", "revenue growth")),
    ("profit_growth_latest", "ratios", ("profit growth", "net profit growth")),
    ("price", "quote", ("current share price", "share price", "stock price", "market price", "current price", "price", "ltp")),
    ("market_cap", "quote", ("market capitalisation", "market capitalization", "market cap", "mcap", "m cap")),
    ("high52", "quote", ("52 week high", "52w high", "1 year high", "one year high")),
    ("low52", "quote", ("52 week low", "52w low", "1 year low", "one year low")),
    # B3's launch run (22 Dec 2026, the bank's COM-14 and COM-18): the report's own efficiency ratios and balance sheet. Working-capital days
    # is worked out from the three days figures (formula shown); "balance" is the annual balance sheet (get_financials).
    ("wc_days", "ratios", ("working capital days", "working capital cycle", "net working capital days", "cash conversion cycle")),
    ("debtor_days", "ratios", ("debtor days", "receivable days", "receivables days", "days sales outstanding", "dso", "collection period",
                               "take to collect cash from customers", "collect cash from customers", "collect money from customers")),
    ("inventory_days", "ratios", ("inventory days", "days inventory outstanding", "days of inventory", "inventory holding period")),
    ("payable_days", "ratios", ("payable days", "payables days", "creditor days", "creditors days", "days payable outstanding")),
    ("cash_investments", "balance", ("cash and investments", "cash and current investments", "cash and cash equivalents", "cash and bank balances",
                                     "cash and bank", "cash balance", "cash on its books", "cash on the books")),
]
WC_PARTS = ("debtor_days", "inventory_days", "payable_days")
LENDER_INDUSTRIES = {"Banks", "Finance"}       # NSE industries of banks and finance companies (NBFCs, housing finance, microfinance)
NOT_FOR_LENDERS = ("not worked out for a bank or finance company: its loans and deposits are its business, so it has no working capital in "
                   "this sense")
LENDER_RATIO_WHY = "not shown for a bank or finance company: borrowing is its raw material, so FinLit's company report leaves this ratio out"
# B3 (22 Dec 2026, the coordinator's follow-up to #2219): every figures measure the company report leaves out for a lender (snapshot.NOT_FOR_LENDERS,
# plus working-capital days, worked out here from three of them) says why on the card. tests/test_figures_lenders.py holds the list to the report's.
LENDER_LINES = {**{k: NOT_FOR_LENDERS for k in ("wc_days",) + WC_PARTS},
                **{k: LENDER_RATIO_WHY for k in ("debt_to_equity", "current_ratio", "interest_coverage", "ebitda_margin", "operating_margin", "ev_ebitda")}}
LABELS = {"price": "Share price", "market_cap": "Market cap", "high52": "52-week high", "low52": "52-week low",
          "wc_days": "Working-capital days (cash conversion cycle)", "debtor_days": "Debtor days", "inventory_days": "Inventory days",
          "payable_days": "Payable days", "cash_investments": "Cash and investments"}
# The labels of the lender lines (apart from LABELS, so the comparison card's "Not shown" wording stays as it was)
LENDER_LABELS = {"debt_to_equity": "Debt to equity", "current_ratio": "Current ratio", "interest_coverage": "Interest coverage",
                 "ebitda_margin": "EBITDA margin", "operating_margin": "Operating margin", "ev_ebitda": "EV / EBITDA"}
_RATIO_LABELS = {"pe": "P/E", "pb": "P/B", "roe": "ROE", "roce": "ROCE", "net_margin": "Net margin", "revenue_cagr_5y": "5Y sales CAGR",
                 "profit_cagr_5y": "5Y profit CAGR", "debt_to_equity": "Debt / equity"}


def _label_of(key: str) -> str:
    return _RATIO_LABELS.get(key, key.replace("_", " "))
COMPARE_SET = ("market_cap", "pe", "pb", "roe", "roce", "net_margin", "revenue_cagr_5y", "profit_cagr_5y", "debt_to_equity")
_PHRASES = sorted(((C.norm(p), k) for k, _, ps in METRICS for p in ps), key=lambda x: -len(x[0]))
# M9 task 2 (task #796, the owner's 25 Dec member run, Q4 "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt"):
# "business" in a comparison is a row with each company's NSE industry (FinLit's classification, /api/taxonomy/company); never a single-company
# measure (a company's business is its profile card).
WHERE = {**{k: w for k, w, _ in METRICS}, "business": "taxonomy"}
LABELS["business"] = "Business (NSE industry)"
BUSINESS_SRC = "NSE classification, FinLit"
LOOKUP_FILL = {w for w in """what whats is are was the a an of for s current currently latest today todays now right at moment how much its company
stock share shares and & ltd limited tell me give show please value figure ratio on in compare comparison versus vs v between with both kya hai h kitna
batao find check nse bse india rs inr side by its their were long does do take hold holds""".split()}
# Theme words for a comparison ("compare TCS, Infosys and HCL Tech on growth, margins and valuation"): each brings the measures FinLit's report
# shows for that theme; a theme measure blank for one company is left out and named, as long as one measure of every theme asked remains.
THEMES: Dict[str, Tuple[str, ...]] = {
    "growth": ("revenue_cagr_5y", "profit_cagr_5y"), "margins": ("operating_margin", "net_margin"), "margin": ("operating_margin", "net_margin"),
    "profitability": ("operating_margin", "net_margin", "roe"), "valuation": ("pe", "pb", "ev_ebitda"), "valuations": ("pe", "pb", "ev_ebitda"),
    "return ratios": ("roe", "roce"), "returns on capital": ("roe", "roce"), "leverage": ("debt_to_equity",), "debt": ("debt_to_equity",),
    "business": ("business",), "businesses": ("business",),
}
_COMPARE_WORD = re.compile(r"\b(compare|comparison|versus|vs\.?|v/s|between|against|side by side)\b", re.I)


@dataclass
class Ask:
    symbols: List[str]
    metrics: List[str]
    compare: bool
    chosen: bool = True        # the measures were named in the question (False: FinLit's standard comparison set)
    optional: Tuple[str, ...] = ()      # measures a theme word brought in ("margins", "valuation"): one blank for a company is left out and named
    dropped: Tuple[str, ...] = ()       # set by settle(): the optional measures left out
    demerged: Tuple[str, ...] = ()      # the two companies a demerged name ("Tata Motors") means, in a comparison with another company
    hidden: Tuple[str, ...] = ()        # measures read only to choose between them (their NSE industry), never shown


def figures_ask(question: str, names: List[Tuple[str, str, bool]], symbols: set) -> Optional[Ask]:
    """The companies and measures of a lookup ("TCS P/E", "compare TCS and Infosys ROE") when the question asks for nothing else. Pure: tested."""
    if not question or len(question) > 160:
        return None
    found = C.find(question, names, symbols, limit=3)
    if not found:
        return None
    q = f" {C.norm(question.replace('/', ' ').replace('-', ' '))} "
    def where(sym: str) -> int:               # the companies in the order the question names them
        keys = [k for k, s_, _ in names if s_ == sym] + [a for a, s_ in C.ALIASES.items() if sym in C.alias_symbols(s_)] + [sym.lower()]
        at = [q.find(f" {k} ") for k in keys if f" {k} " in q] + [q.find(f" {k}s ") for k in keys if f" {k}s " in q]
        return min(at) if at else 10 ** 6
    found.sort(key=where)
    for key, sym, _ in names:                       # the companies' own words go first (their names may hold a measure word: "Price")
        if sym in found and f" {key} " in q:
            q = q.replace(f" {key} ", " ")
    for alias, syms in C.ALIASES.items():
        if any(sym in found for sym in C.alias_symbols(syms)):
            q = q.replace(f" {alias} ", " ")
    for sym in found:
        q = re.sub(rf"\s{re.escape(sym.lower())}s?\s", " ", q)
    # "revenue and profit growth over the last five years" = the 5-year sales and profit CAGR the report shows
    q = re.sub(r"\s(sales|revenue) (?:and|&) profit growth\s", r" \1 growth profit growth ", q)
    five = re.search(r"\s(?:over |in )?(?:the )?(?:last|past) (?:five|5) years\s", q)
    if five:
        q = q.replace(five.group(0), " ")
        q = re.sub(r"(?<=\s)(sales|revenue|profit) growth(?=\s)", r"5 year \1 growth", q)
    metrics: List[str] = []
    q0, at = q, {}
    for phrase, key in _PHRASES:
        while f" {phrase} " in q:
            q = q.replace(f" {phrase} ", " ", 1)
            if key not in metrics:
                metrics.append(key)
                at[key] = q0.find(f" {phrase} ")
    themes: List[Tuple[str, ...]] = []
    if len(found) >= 2:                       # theme words only in a comparison
        seen: List[Tuple[int, Tuple[str, ...]]] = []
        for word in sorted(THEMES, key=len, reverse=True):
            while f" {word} " in q:
                seen.append((q.find(f" {word} "), THEMES[word]))
                q = q.replace(f" {word} ", " " * (len(word) + 1), 1)      # same length, so later positions hold
        for _, group in sorted(seen):                       # in the order the question names them
            if group not in themes:
                themes.append(group)
    metrics.sort(key=lambda k: at.get(k, 0))                 # in the order the question asks them
    optional: List[str] = []
    for group in themes:
        for k in group:
            if k not in metrics:
                metrics.append(k)
                optional.append(k)
    left = [w for w in q.split() if w not in LOOKUP_FILL and not (w.endswith("s") and w[:-1] in LOOKUP_FILL)]
    if left:
        return None
    pair = _demerged_pair(question, found)
    hidden: Tuple[str, ...] = ("business",) if pair and "business" not in metrics else ()
    if themes:
        return Ask(found, metrics[:10] + list(hidden), True, chosen=True, optional=tuple(optional) + hidden, dropped=(), demerged=pair, hidden=hidden)
    compare = len(found) >= 2
    if compare and not metrics and not _COMPARE_WORD.search(question):
        return None
    if not compare and not metrics:
        return None
    base = metrics[:8] or list(COMPARE_SET)
    return Ask(found, base + list(hidden), compare, chosen=bool(metrics), optional=hidden, demerged=pair, hidden=hidden)


def _demerged_pair(question: str, found: Sequence[str]) -> Tuple[str, ...]:
    """The two symbols of a demerged name the question uses ("Tata Motors"), when both were found beside at least one other company. Pure."""
    q = f" {C.norm(question)} "
    for name in C.DEMERGED:
        pair = C.alias_symbols(C.ALIASES.get(name))
        if f" {name} " in q and len(pair) == 2 and all(s in found for s in pair) and len(set(found) - set(pair)) >= 1:
            return tuple(pair)
    return ()


def _parse(tool_text: str) -> Optional[Dict[str, Any]]:
    try:
        env = json.loads(tool_text)
    except (TypeError, ValueError):
        return None
    return env if isinstance(env, dict) else None


def _day_of(v: Any) -> str:
    if not v:
        return ""
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return str(v)[:10]
    return day_text(d.date())


async def company_figures(gw: Any, sym: str, wanted: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The measures asked, as the member's plan shows them on the company report: figures {key: (label, shown, period, source line)}, the
    company's name, and the measures FinLit does not show for it (missing). None when its routes could not be read."""
    from . import tools
    need_q = True        # the quote also gives the company's name
    need_r = any(WHERE[k] == "ratios" for k in wanted)
    need_b = any(WHERE[k] == "balance" for k in wanted)
    taxonomy: Optional[Dict[str, Any]] = None
    if "business" in wanted:            # M9 task 2: the company's NSE industry (a classification not read: the measure is missing, never guessed)
        try:
            c = await gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")
            taxonomy = c if isinstance(c, dict) else None
        except Exception:
            taxonomy = None
    calls = ([tools.run(gw, "get_stock_quote", {"symbol": sym})] if need_q else []) + ([tools.run(gw, "get_ratios", {"symbol": sym})] if need_r else [])
    calls += [tools.run(gw, "get_financials", {"symbol": sym, "period": "annual", "limit": 2})] if need_b else []
    got = await asyncio.gather(*calls)
    qenv = _parse(got[0]["text"]) if need_q and not got[0]["error"] else None
    renv = _parse(got[1]["text"]) if need_r and not got[1]["error"] else None
    benv = _parse(got[-1]["text"]) if need_b and not got[-1]["error"] else None
    if (need_q and not qenv) or (need_r and not renv) or (need_b and not benv):
        return None
    out: Dict[str, Any] = {}
    missing: List[str] = []
    name = sym
    if qenv:
        qd = qenv.get("data") or {}
        name = qd.get("name") or sym
        quote = qd.get("quote") or {}
        when = quote.get("asOf") or qenv.get("asOf")
        try:
            t = datetime.fromisoformat(str(when).replace("Z", "+00:00")) if when else None
        except ValueError:
            t = None
        stamp = (f"{day_text(t.date())}, {time_ist(t)}" if t and t.tzinfo else _day_of(when)) if when else ""
        src = f"FinLit quote · {stamp}" if stamp else "FinLit quote"
        high, low, closes = range_of(qd)
        vals = {"price": (quote.get("price"), "₹"), "market_cap": (quote.get("marketCapCr"), "Cr"), "high52": (high, "₹"), "low52": (low, "₹")}
        for k in wanted:
            if WHERE[k] != "quote":
                continue
            v, unit = vals[k]
            if not isinstance(v, (int, float)):
                missing.append(k)
                continue
            shown = fmt_unit(float(v), "Cr") if unit == "Cr" else "₹" + fmt_unit(float(v))
            if closes and k in ("high52", "low52"):        # no range in the quote: the year of the share's own closes, said to be that
                out[k] = (f"{LABELS[k]} (daily closing prices)", shown, _day_of(when), "FinLit company report, price history")
                continue
            out[k] = (LABELS[k], shown, stamp, src)
    if renv:
        latest = (renv.get("data") or {}).get("latest") or {}
        upd = _day_of(renv.get("asOf"))
        src = "FinLit company report, ratios" + (f" · updated {upd}" if upd else "")
        days = {p: latest[p] for p in WC_PARTS if isinstance(latest.get(p), dict) and isinstance(latest[p].get("value"), (int, float))}
        lender: Optional[bool] = None
        for k in wanted:
            if WHERE[k] != "ratios":
                continue
            r = latest.get(k)
            if k == "wc_days" and len(days) == len(WC_PARTS):
                d, i, p = (float(days[x]["value"]) for x in WC_PARTS)
                out[k] = (LABELS[k], f"{fmt_unit(d + i - p, 'days')} = debtor days {d:g} + inventory days {i:g} - payable days {p:g}",
                          str(days["debtor_days"].get("period") or ""), src)
                continue
            if k != "wc_days" and isinstance(r, dict) and isinstance(r.get("value"), (int, float)):
                out[k] = (str(r.get("label") or LABELS.get(k) or k), fmt_unit(float(r["value"]), r.get("unit")), str(r.get("period") or ""), src)
                continue
            if k in LENDER_LINES:
                if lender is None:
                    lender = await _is_lender(gw, sym)
                if lender:          # the report leaves these out for a lender: say why, never a figure
                    opm = latest.get("opm")
                    if k == "operating_margin" and isinstance(opm, dict) and isinstance(opm.get("value"), (int, float)):
                        # a lender's operating margin is the report's own, after interest (task #789)
                        out[k] = (str(opm.get("label") or "Operating margin (after interest)"), fmt_unit(float(opm["value"]), opm.get("unit")),
                                  str(opm.get("period") or ""), src)
                        continue
                    if k == "debt_to_equity":       # an NBFC files its own (SEBI Regulation 52): the KPI registry's filed value, with its filing
                        filed = await _lender_filed_de(gw, sym)
                        if filed:
                            out[k] = filed
                            continue
                    out[k] = (LABELS.get(k) or LENDER_LABELS[k], LENDER_LINES[k], "", "FinLit company report")
                    continue
            missing.append(k)
    if benv:
        bs = ((benv.get("data") or {}).get("balanceSheet") or {})
        rows, periods = bs.get("rows") or {}, bs.get("periods") or []
        basis = (benv.get("data") or {}).get("statementBasis") or ""
        for k in wanted:
            if WHERE[k] != "balance":
                continue
            cash = (rows.get("cash") or [None])[-1] if periods else None
            if not isinstance(cash, (int, float)):
                missing.append(k)
                continue
            inv = (rows.get("investments") or [None])[-1]
            shown = f"{fmt_unit(float(cash), 'Cr')} in cash and bank balances ({periods[-1]} balance sheet)"
            if isinstance(inv, (int, float)):
                shown += (f"; investments {fmt_unit(float(inv), 'Cr')} are one total, long-term and current together, so they are not added "
                          f"to cash")
            out[k] = (LABELS[k], shown, "", "FinLit company report, balance sheet" + (f" · {basis}" if basis else ""))   # the period is in the line
    if "business" in wanted:
        ind = str((taxonomy or {}).get("basic_industry") or (taxonomy or {}).get("industry") or "").strip()
        if ind:
            out["business"] = (LABELS["business"], ind, "", BUSINESS_SRC)
        else:
            missing.append("business")
    return {"symbol": sym, "name": name, "figures": out, "missing": missing}


async def _lender_filed_de(gw: Any, sym: str) -> Optional[Tuple[str, str, str, str]]:
    """A lender's debt to equity as it files it (SEBI Regulation 52, an NBFC's results), from the KPI registry: the newest filed value, its
    quarter and its filing as the source; None when the registry holds none (the lender line stands). The coordinator, 22 Dec 2026."""
    from . import kpicards as KC
    try:
        block = await gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry")
    except Exception:
        return None
    cells = KC._filed((block or {}).get("company") or {}, "debt_equity")
    if not cells:
        return None
    c = cells[0]
    return ("Debt to equity, as the company files it (SEBI Regulation 52)", str(c["valueText"]), str(c.get("quarter") or ""), KC.cite(c))


async def _is_lender(gw: Any, sym: str) -> bool:
    """A bank or finance company by its NSE industry (its working-capital ratios are left out of the report); False when it cannot be read."""
    try:
        c = await gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")
    except Exception:
        return False
    return isinstance(c, dict) and c.get("industry") in LENDER_INDUSTRIES


def _gloss_for_metric(key: str) -> Optional[Dict[str, Any]]:
    for k, _, ps in METRICS:
        if k == key:
            for p in ps:
                t = term_of(p)
                if t:
                    return t
    return None


def settle(ask: Ask, rows: Sequence[Optional[Dict[str, Any]]]) -> Optional[Ask]:
    """The measures the card shows. A measure the member named must be there for every company, or there is no card (the written answer says why
    it is blank); from the standard comparison set, a measure FinLit does not show for one of the companies (a bank has no ROCE) is left out and
    the card says so, as long as four remain. Pure: tested."""
    if any(r is None for r in rows):
        return None
    gone = [k for k in ask.metrics if any(k in (r or {}).get("missing", []) for r in rows)]
    lost = [k for k in gone if k in ask.hidden]       # read only to choose (M9 task 2): not read, nothing is chosen, never a lost card
    if lost:
        ask = replace(ask, metrics=[k for k in ask.metrics if k not in lost], optional=tuple(k for k in ask.optional if k not in lost),
                      hidden=tuple(k for k in ask.hidden if k not in lost))
        gone = [k for k in gone if k not in lost]
    if not gone:
        return ask
    if ask.optional and not set(gone) - set(ask.optional):
        kept = [k for k in ask.metrics if k not in gone]
        themes = {g for g in THEMES.values() if set(g) & (set(ask.optional) - set(ask.hidden))}
        if kept and all(set(g) & set(kept) for g in themes):
            return replace(ask, metrics=kept, chosen=True, dropped=tuple(gone))
        return None
    if ask.chosen:
        return None
    kept = [k for k in ask.metrics if k not in gone]
    return replace(ask, metrics=kept, chosen=False) if len([k for k in kept if k not in ask.hidden]) >= 4 else None


def _demerged_choice(rows: List[Dict[str, Any]], ask: Ask) -> Tuple[List[Dict[str, Any]], str]:
    """M9 task 2: with a demerged name in a comparison, the one of its two companies in the same NSE industry as the others is compared and
    the line says which and names the other; when neither or both share it (or a classification was not read), both stay with the line.
    Pure: tested."""
    if len(ask.demerged) != 2:
        return rows, ""
    by = {r["symbol"]: r for r in rows}
    pair = [by[s] for s in ask.demerged if s in by]
    others = [r for r in rows if r["symbol"] not in ask.demerged]
    if len(pair) != 2 or not others:
        return rows, ""
    biz = lambda r: ((r.get("figures") or {}).get("business") or ("", "", "", ""))[1]       # noqa: E731
    word = next((n.title() for n in C.DEMERGED if tuple(C.alias_symbols(C.ALIASES.get(n))) == tuple(ask.demerged)), "The name")
    theirs = {biz(r) for r in others if biz(r)}
    same = [r for r in pair if biz(r) and biz(r) in theirs]
    if len(same) == 1 and all(biz(r) for r in pair):
        keep, gone = same[0], next(r for r in pair if r is not same[0])
        peer = next(r for r in others if biz(r) == biz(keep))
        note = (f"Since the {word} demerger, \"{word}\" is two listed companies. This compares {keep['name']} ({keep['symbol']}), in the "
                f"same NSE industry as {peer['name']} ({biz(keep)}); the other is {gone['name']} ({gone['symbol']}, {biz(gone)}), which can be "
                f"compared on its own.")
        return [r for r in rows if r is not gone], note
    a, b = pair
    return rows, (f"Since the {word} demerger, \"{word}\" is two listed companies, {a['name']} ({a['symbol']}) and {b['name']} "
                  f"({b['symbol']}); both are shown.")


def figures_card(rows: List[Dict[str, Any]], ask: Ask) -> Dict[str, Any]:
    pages = [{"to": f"/stocks/{r['symbol']}", "label": f"{r['symbol']} company report"} for r in rows]
    if not ask.compare:
        r = rows[0]
        lines = [f"{r['name']} ({r['symbol']}), from its FinLit company report:"]
        for k in ask.metrics:
            label, shown, period, src = r["figures"][k]
            lines.append(f"- {label}: {shown}" + (f" ({period})" if period and period not in src else "") + f" [{src}]")
        t = _gloss_for_metric(ask.metrics[0]) if len(ask.metrics) == 1 else None
        if t:
            lines.append(f"- What it measures: {t.get('meaning')} [{GLOSSARY_SOURCE}: {t.get('term')}]")
            pages.append(_gloss_link(t))
        card = {"kind": "figures", "text": "\n".join(lines), "pages": pages[:4], "sources": sorted({"get_ratios" if WHERE[k] == "ratios" else "get_stock_quote" for k in ask.metrics}),
                "shared": False, "subject": {"kind": "company", "id": r["symbol"]}}
        from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on: one company, one measure
        if answershape.enabled() and t:
            label, shown, period, src = r["figures"][ask.metrics[0]]
            card = shapedcards.shaped(card, shapedcards.figures_parts(r["name"], label, shown, period, src, t, GLOSSARY_SOURCE))
        return card
    rows, note = _demerged_choice(list(rows), ask)
    pages = [{"to": f"/stocks/{r['symbol']}", "label": f"{r['symbol']} company report"} for r in rows]
    syms = [r["symbol"] for r in rows]
    lines = [f"{', '.join(r['name'] for r in rows[:-1])} and {rows[-1]['name']}, side by side from their FinLit company reports:",
             "| Measure | " + " | ".join(syms) + " | Period |", "|---|" + "---|" * len(syms) + "---|"]
    srcs: List[str] = []
    why_lender: Dict[str, List[str]] = {}       # a lender's cell is short; the reason is said once under the table
    reasons = set(LENDER_LINES.values())
    for k in [m for m in ask.metrics if m not in ask.hidden]:
        cells = [r["figures"][k] for r in rows]
        dated = [(s, c[2]) for s, c in zip(syms, cells) if c[2]]
        period = dated[0][1] if len({p for _, p in dated}) == 1 and len(dated) == len(cells) else "; ".join(f"{s}: {p}" for s, p in dated)
        shown = []
        for s, c in zip(syms, cells):
            if c[1] in reasons:
                shown.append("not shown for a lender")
                if c[0] not in why_lender.setdefault(c[1], []):
                    why_lender[c[1]].append(c[0])
            else:
                shown.append(c[1])
        lines.append(f"| {cells[0][0]} | " + " | ".join(shown) + f" | {period} |")
        for c in cells:
            if c[3] not in srcs:
                srcs.append(c[3])
    left_out = [(k, [r["symbol"] for r in rows if k in r.get("missing", [])]) for k in COMPARE_SET if not ask.chosen and k not in ask.metrics]
    left_out += [(k, [r["symbol"] for r in rows if k in r.get("missing", [])]) for k in ask.dropped]
    left_out = [(k, who) for k, who in left_out if who]
    for why, labels in why_lender.items():
        lines.append(f"Not shown for a lender (a bank or finance company): {', '.join(labels)}: {why.split(': ', 1)[-1]}.")
    left_out = [(k, who) for k, who in left_out if k not in ask.hidden]
    if left_out:
        lines.append("Not shown: " + "; ".join(f"{LABELS.get(k) or _label_of(k)} (FinLit's report has no figure for {', '.join(who)})" for k, who in left_out) + ".")
    if note:
        lines.append(note)
    lines.append("Source: " + "; ".join(sorted(set(re.sub(r" · .*$", "", s) for s in srcs))) + " · " +
                 "; ".join(sorted({m.group(1) for s in srcs for m in [re.search(r" · (.*)$", s)] if m})))
    return {"kind": "compare", "text": "\n".join(lines), "pages": pages[:4],
            "sources": sorted({"get_ratios" if WHERE[k] == "ratios" else "get_stock_quote" for k in ask.metrics}), "shared": False,
            "subject": {"kind": "general", "id": "compare"}}


# ------------------------------------------------------------------------------------------------ India's economy (the India economy page)
# (the page's card key, the words people write); "GDP" alone is left out: the page has its growth, not its size.
INDICATORS: List[Tuple[str, Tuple[str, ...]]] = [
    ("real_rate", ("real repo rate", "real interest rate", "real policy rate")),
    ("repo", ("rbi repo rate", "repo rate", "policy rate", "rbi policy rate", "rbi rate")),
    ("cpi", ("cpi inflation rate", "cpi inflation", "retail inflation rate", "retail inflation", "consumer price inflation", "inflation rate", "inflation",
             "consumer price index", "cpi")),
    ("wpi", ("wpi inflation rate", "wpi inflation", "wholesale inflation rate", "wholesale inflation", "wholesale price inflation", "wholesale price index", "wpi")),
    ("gdp", ("gdp growth rate", "gdp growth", "real gdp growth", "economic growth rate", "economic growth", "growth rate of the economy")),
    ("iip", ("iip growth", "iip", "industrial production growth", "industrial production", "industrial output", "index of industrial production")),
    ("unemployment", ("unemployment rate in the latest periodic labour force survey", "unemployment rate in the latest labour force survey",
                      "unemployment rate", "unemployment", "jobless rate")),
    ("fx_reserves", ("foreign exchange reserves", "forex reserves", "fx reserves", "foreign reserves")),
    ("usdinr", ("rupee dollar exchange rate", "dollar rupee exchange rate", "rupee dollar rate", "dollar rupee rate", "usd inr rate", "usd inr", "usdinr",
                "inr usd", "rupee against the dollar", "rupee versus dollar", "rupee vs dollar", "rupee per dollar", "rupee per us dollar", "dollar rate",
                "rupee exchange rate", "exchange rate of the rupee", "dollar to rupee", "dollar to inr")),
    ("brent_d", ("brent crude oil price", "brent crude price", "brent crude", "brent oil price", "brent price", "brent", "crude oil price", "crude price",
                 "oil price", "price of crude oil", "price of crude", "price of oil")),
    ("credit_yoy", ("bank credit growth", "credit growth", "bank loan growth", "loan growth")),
]
_IND_PHRASES = sorted(((C.norm(p), k) for k, ps in INDICATORS for p in ps), key=lambda x: -len(x[0]))
ECON_FILL = LOOKUP_FILL | {w for w in """india indias indian rbi rate rates current today now latest level levels in s country nation economy economy's
official reading figure month this week year how high low last quarter was were large big growth""".split()}


def economy_ask(question: str) -> List[str]:
    """The India economy figures a question asks for ("what is the current repo rate?", "India's CPI inflation", "USD INR"), when it asks for
    nothing else; [] otherwise (another country, a forecast, a reason). Pure: tested."""
    if not question or len(question) > 160 or re.search(r"(why|will|forecast|expect|outlook|next|predict|should|history|trend|since|over the)", question, re.I):
        return []
    q = f" {C.norm(question.replace('/', ' ').replace('-', ' ').replace(chr(39) + 's', ' '))} "
    keys: List[str] = []
    for phrase, key in _IND_PHRASES:
        while f" {phrase} " in q:
            q = q.replace(f" {phrase} ", " ", 1)
            if key not in keys:
                keys.append(key)
    if not keys or [w for w in q.split() if w not in ECON_FILL]:
        return []
    return keys[:4]


# ------------------------------------------------------------------------------------------------ FII and DII flows (the FII & DII flows page)
# h2h MKT-17 ("How much did foreign investors (FIIs) buy or sell this month?"): FinLit holds the figure, so a card answers it from the page's own
# period totals (each with its basis), never a sum of the daily list and never a part-sum.
_FLOW_PERIODS = [("this financial year", "fy"), ("this fiscal year", "fy"), ("this fy", "fy"), ("fytd", "fy"), ("financial year to date", "fy"),
                 ("this calendar year", "cy"), ("this year", "cy"), ("ytd", "cy"), ("year to date", "cy"), ("this month", "month"),
                 ("month to date", "month"), ("mtd", "month"), ("this week", "week"), ("today", "latest"), ("todays", "latest"), ("latest", "latest")]
_FLOW_WHO = {"fii", "fiis", "fpi", "fpis", "dii", "diis"}
_FLOW_DID = {"buy", "buys", "bought", "buying", "sell", "sells", "sold", "selling", "flow", "flows", "inflow", "inflows", "outflow", "outflows", "net",
             "data", "figure", "figures", "activity", "invested", "pulled", "did", "do", "does", "have", "has", "had"}
_FLOW_FILL = _FLOW_WHO | _FLOW_DID | {w for w in """how much many were was is are the a an what s and or by of in from money total totals foreign domestic
institutional institutions investors investor portfolio india indian market markets equity equities cash segment rs inr crore cr me show tell give
please kya hai batao""".split()}
_FLOW_NOT = re.compile(r"\b(?:why|will|would|forecast|expect\w*|outlook|next|predict\w*|should|history|historical|trend|since|over the|stocks?|shares?|"
                       r"holdings?|holds?|stake|sector|sectors|vs|versus|compared?|reason|impact|affect\w*)\b", re.I)


def flows_ask(question: str) -> List[str]:
    """The FII and DII flow totals a question asks for: the page's periods ("this month" -> month, "this year" -> cy, "today" -> the latest
    session); the latest session and this month when no period is named. [] when it asks anything else (one stock's holders, a reason, a
    forecast, another month, a definition). Pure: tested."""
    if not question or len(question) > 160 or _FLOW_NOT.search(question):
        return []
    q = " " + " ".join(re.sub(r"[^a-z0-9 ]+", " ", question.lower().replace("'s", "s")).split()) + " "
    keys: List[str] = []
    for phrase, key in _FLOW_PERIODS:
        while f" {phrase} " in q:
            q = q.replace(f" {phrase} ", " ", 1)
            if key not in keys:
                keys.append(key)
    words = q.split()
    if not (set(words) & _FLOW_WHO) or [w for w in words if w not in _FLOW_FILL]:
        return []
    if not keys and not (set(words) & _FLOW_DID) and [w for w in words if w not in _FLOW_WHO]:
        return []                                  # "What is an FII?": a definition, not a figure
    order = {"latest": 0, "week": 1, "month": 2, "fy": 3, "cy": 4}
    return sorted(keys, key=order.get) if keys else ["latest", "month"]


def _flow_side(who: str, net: Optional[float], buy: Optional[float] = None, sell: Optional[float] = None) -> str:
    if net is None:
        return f"{who}: no total (a session in the period has no {who[:-1]} figure; FinLit never gives a part-sum)"
    how = "net sold" if net < 0 else "net bought" if net > 0 else "were flat, net"
    both = f" (bought {fmt_unit(buy, 'Cr')}, sold {fmt_unit(sell, 'Cr')})" if buy is not None and sell is not None else ""
    return f"{who} {how} {fmt_unit(abs(net), 'Cr')}{both}"


_FLOW_SRC = {"nse": "NSE's provisional FII/DII report", "nsdl": "NSDL's daily FPI and DII reports", "manual": "the exchanges' report, typed in by FinLit"}


def _iso_day(s: Any) -> str:
    try:
        return day_text(datetime.strptime(str(s)[:10], "%Y-%m-%d").date())
    except ValueError:
        return ""


def flows_lines(f: Dict[str, Any], keys: Sequence[str]) -> Optional[List[str]]:
    """One line per period asked, from the flows page's own totals and their basis; None when any period asked is not on the page or has no
    total at all. Pure: tested."""
    by = {p.get("key"): p for p in (f.get("periods") or []) if isinstance(p, dict)}
    out: List[str] = []
    for k in keys:
        if k == "latest":
            la = f.get("latest") or {}
            fii, dii = la.get("fii") or {}, la.get("dii") or {}
            if not la.get("d") or (fii.get("net") is None and dii.get("net") is None):
                return None
            src = "; ".join(dict.fromkeys(_FLOW_SRC.get(str(x.get("src")), "the publishers' report") for x in (fii, dii) if x))
            out.append(f"{_iso_day(la['d'])} (latest session): {_flow_side('FIIs', fii.get('net'), fii.get('buy'), fii.get('sell'))}; "
                       f"{_flow_side('DIIs', dii.get('net'), dii.get('buy'), dii.get('sell'))} [FinLit FII & DII flows page; {src}]")
            continue
        p = by.get(k)
        if not p or not p.get("days") or (p.get("fii") is None and p.get("diiNet") is None):
            return None
        a, b, n = _iso_day(p.get("from")), _iso_day(p.get("to")), int(p["days"])
        span = f"{a}, 1 session" if a == b else f"{a} to {b}, {n} session{'' if n == 1 else 's'}"
        out.append(f"{p.get('label')} ({span}): {_flow_side('FIIs', p.get('fii'), p.get('fiiBuy'), p.get('fiiSell'))}; "
                   f"{_flow_side('DIIs', p.get('diiNet'))} [FinLit FII & DII flows page; {p.get('basis')}]")
    return out


async def flows_card(gw: Any, keys: Sequence[str]) -> Optional[Dict[str, Any]]:
    f = await gw.json("/api/flows", subject="Institutional flows")
    lines = flows_lines(f or {}, keys)
    if not lines:
        return None
    # the answer first (a header line is never the answer: the head-to-head grader's rule, 22 Dec 2026), where it comes from after
    text = ([lines[0]] + [f"- {x}" for x in lines[1:]] +
            ["- From FinLit's FII & DII flows page: cash market, provisional, revised by the publishers.",
             "- Source: NSE's provisional FII/DII report by trade date, NSDL's daily FPI and DII reports where NSE's is missing. IPO and QIP "
             "allotments are not in these figures."])
    return {"kind": "flows", "text": "\n".join(text), "pages": [{"to": "/fii-dii", "label": "FII and DII flows"}], "sources": ["get_fii_dii_flows"],
            "shared": False, "subject": {"kind": "market", "id": "fii_dii"}}


# ------------------------------------------------------------------------------------------------ an index against its high (the index history)
# h2h MKT-03 ("How far is the Nifty from its all-time high?"): FinLit holds five years of an index's daily closes (indices.HISTORY_YEARS), not its
# whole life, so the card gives the latest close against the highest close in the years held, both dated, and says an earlier, higher close cannot
# be ruled out. A 52-week high is inside what is held, so it is answered whole.
_INDEX_NAMES = [("bank nifty", "NIFBAN"), ("nifty bank", "NIFBAN"), ("nifty 50", "NIF50"), ("nifty50", "NIF50"), ("nifty", "NIF50")]
_HIGH = re.compile(r"\b(?P<w>52[- ]?week|one[- ]year)\s+high\b|\b(?:all[- ]?time|record|lifetime|peak)\s+high\b|\bfrom\s+(?:its|the)\s+(?:peak|high)\b",
                   re.I)
_HIGH_NOT = re.compile(r"\b(?:why|will|would|should|forecast|expect\w*|predict\w*|next|hit|cross\w*|break\w*|when|target|in\s+\d{4})\b", re.I)
_HIGH_FILL = set("""how far is the a from its distance away below off down much percent per cent what s current currently now today index level
are we how's hows it""".split())


def index_high_ask(question: str) -> Optional[Tuple[str, str]]:
    """(index code, "all" or "52w") for "how far is the Nifty from its all-time / 52-week high", when it asks nothing else; None otherwise
    (a company, another index FinLit's card does not cover, a forecast, a past year). Pure: tested."""
    if not question or len(question) > 120 or _HIGH_NOT.search(question):
        return None
    m = _HIGH.search(question)
    if not m:
        return None
    kind = "52w" if m.group("w") else "all"
    q = " " + " ".join(re.sub(r"[^a-z0-9 ]+", " ", _HIGH.sub(" ", question.lower().replace("'s", ""))).split()) + " "
    code = None
    for name, c in _INDEX_NAMES:
        if f" {name} " in q:
            q, code = q.replace(f" {name} ", " ", 1), c
            break
    if not code or [w for w in q.split() if w not in _HIGH_FILL]:
        return None
    return code, kind


def _pts(v: float) -> str:
    return f"{v:,.2f}"


def index_high_lines(h: Dict[str, Any], kind: str) -> Optional[List[str]]:
    """The latest close against the highest close held ("all": every year held; "52w": the last 52 weeks), both dated; for "all", a line that
    names where the history starts. None when the history is empty. Pure: tested."""
    rows = [r for r in (h.get("rows") or []) if isinstance(r.get("c"), (int, float)) and r.get("d")]
    if not rows:
        return None
    rows.sort(key=lambda r: r["d"])
    last = rows[-1]
    if kind == "52w":
        cut = (datetime.strptime(last["d"], "%Y-%m-%d") - timedelta(days=364)).strftime("%Y-%m-%d")
        rows = [r for r in rows if r["d"] >= cut]
    top = max(rows, key=lambda r: (r["c"], r["d"]))
    name = f"The {h.get('name') or h.get('code') or 'index'}"
    what = "its 52-week high close" if kind == "52w" else "its highest close in the years FinLit holds"
    src = " [FinLit index history, daily closes]"
    if top["d"] == last["d"]:
        lines = [f"{name} closed at {_pts(last['c'])} on {_iso_day(last['d'])}, {what}.{src}"]
    else:
        pct = (top["c"] - last["c"]) / top["c"] * 100
        lines = [f"{name} closed at {_pts(last['c'])} on {_iso_day(last['d'])}, {pct:.2f}% below {what}: {_pts(top['c'])} on {_iso_day(top['d'])}.{src}"]
    if kind == "all":
        start = _iso_day(h.get("from") or rows[0]["d"])
        lines.append(f"- Whether {_pts(top['c'])} is the all-time high FinLit cannot say: its {h.get('name') or 'index'} history starts on {start}, "
                     "and it holds no earlier closes.")
    return lines


async def index_high_card(gw: Any, code: str, kind: str) -> Optional[Dict[str, Any]]:
    h = await gw.json(f"/api/indices/{code}/history", subject="The index history")
    lines = index_high_lines(h or {}, kind)
    if not lines:
        return None
    return {"kind": "index_high", "text": "\n".join(lines), "pages": [{"to": "/premium/markets", "label": "Index valuations"}],
            "sources": ["get_market_overview"], "shared": False, "subject": {"kind": "market", "id": code}}


# ------------------------------------------------------------------------------------------------ technicals (the index history, market breadth)
# The coordinator (22 Dec 2026), from OWN-AI's no-key gap list (19 of 23 technical questions unanswered): described, never called (no buy or sell word,
# no "uptrend means"), dated, with the basis; what FinLit does not hold is said, not guessed.
_TREND = re.compile(r"\b(?:up[- ]?trend|down[- ]?trend|trend|daily chart|(?:50|100|200)[- ]?(?:day|dma|d)\b|moving averages?|dmas?|rsi|"
                    r"technicals?|technically|chart)\b", re.I)
_TREND_NOT = re.compile(r"\b(?:why|will|would|should|buy|sell|target|forecast|predict\w*|next|expect\w*|all[- ]?time|record|52[- ]?week)\b", re.I)
_TREND_FILL = set("""is are the a an in on its it above below against where what how s view of daily chart trend uptrend downtrend up down
moving average averages day dma dmas d rsi technical technicals technically 50 100 200 now today currently index level and or with""".split())


def index_trend_ask(question: str) -> Optional[str]:
    """The index code for "is Bank Nifty in an uptrend", "Nifty above its 200-day average", "Nifty RSI", when that is all it asks; None
    otherwise (a company, a forecast, advice, an index high: index_high_ask). Pure: tested."""
    if not question or len(question) > 120 or _TREND_NOT.search(question) or not _TREND.search(question):
        return None
    q = " " + " ".join(re.sub(r"[^a-z0-9 ]+", " ", question.lower().replace("'s", "")).split()) + " "
    code = None
    for name, c in _INDEX_NAMES:
        if f" {name} " in q:
            q, code = q.replace(f" {name} ", " ", 1), c
            break
    if not code or [w for w in q.split() if w not in _TREND_FILL]:
        return None
    return code


def _rsi(closes: List[float], n: int = 14) -> Optional[float]:
    """Wilder's RSI over n sessions; None with fewer than n + 1 closes."""
    if len(closes) < n + 1:
        return None
    gains = [max(0.0, b - a) for a, b in zip(closes, closes[1:])]
    losses = [max(0.0, a - b) for a, b in zip(closes, closes[1:])]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    for g, l in zip(gains[n:], losses[n:]):
        ag, al = (ag * (n - 1) + g) / n, (al * (n - 1) + l) / n
    return 100.0 if al == 0 else round(100 - 100 / (1 + ag / al), 1)


def index_trend_lines(h: Dict[str, Any]) -> Optional[List[str]]:
    """The last close against the 50- and 200-day averages, the two averages, the 14-day RSI and the 52-week range of closes, from the index
    history's daily closes; None with fewer than 200 closes. Pure: tested."""
    rows = sorted((r for r in (h.get("rows") or []) if isinstance(r.get("c"), (int, float)) and r.get("d")), key=lambda r: r["d"])
    if len(rows) < 200:
        return None
    closes = [float(r["c"]) for r in rows]
    last, day = closes[-1], rows[-1]["d"]
    s50, s200 = sum(closes[-50:]) / 50, sum(closes[-200:]) / 200
    side = lambda v: "above" if last > v else "below" if last < v else "at"          # noqa: E731
    name = f"The {h.get('name') or h.get('code') or 'index'}"
    lines = [f"{name} closed at {_pts(last)} on {_iso_day(day)}: {side(s50)} its 50-day average ({_pts(s50)}) and {side(s200)} its 200-day average "
             f"({_pts(s200)}). [FinLit index history, daily closes]",
             f"- Its 50-day average is {'above' if s50 > s200 else 'below' if s50 < s200 else 'level with'} its 200-day average."]
    rsi = _rsi(closes)
    if rsi is not None:
        lines.append(f"- 14-day RSI: {rsi:.1f} (on a scale of 0 to 100).")
    cut = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=364)).strftime("%Y-%m-%d")
    year = [r for r in rows if r["d"] >= cut]
    hi, lo = max(year, key=lambda r: (r["c"], r["d"])), min(year, key=lambda r: (r["c"], r["d"]))
    where = "at the high" if hi["d"] == day else f"{(hi['c'] - last) / hi['c'] * 100:.2f}% below the high"
    lines.append(f"- 52-week range of closes: {_pts(lo['c'])} ({_iso_day(lo['d'])}) to {_pts(hi['c'])} ({_iso_day(hi['d'])}); the last close is {where}.")
    lines.append("- Worked out from daily closes; it describes past prices, not where they go next.")
    return lines


async def index_trend_card(gw: Any, code: str) -> Optional[Dict[str, Any]]:
    h = await gw.json(f"/api/indices/{code}/history", subject="The index history")
    lines = index_trend_lines(h or {})
    if not lines:
        return None
    return {"kind": "index_trend", "text": "\n".join(lines), "pages": [{"to": "/premium/markets", "label": "Index valuations"}],
            "sources": ["get_market_overview"], "shared": False, "subject": {"kind": "market", "id": code}}


_BREADTH = re.compile(r"\b(?:market\s+)?breadth\b|\bstocks?\b.{0,40}\b(?:above|below|crossed|cross)\b.{0,30}\b(?:200|50|20)[- ]?(?:day|dma|d)\b", re.I)
_BREADTH_NOT = re.compile(r"\b(?:why|will|would|should|buy|sell|target|forecast|predict\w*|next|expect\w*|nifty|sensex)\b", re.I)
_CROSSED = re.compile(r"\b(?:which|crossed|cross|crossing|names?|list)\b", re.I)
# MKT-13 (B3, 23 Dec 2026): "What was today's advance-decline ratio?" is a breadth question without the word stocks
# Whitespace runs are bounded (at most 3), so a long run of tabs or spaces is read in linear time (CodeQL, 24 Dec 2026).
_ADVANCE_DECLINE = re.compile(r"\badvance\s{0,3}[-/]?\s{0,3}decline\b|\badvances?\s{1,3}(?:and|vs\.?|versus|to)\s{1,3}declines?\b"
                              r"|\ba\s{0,3}/\s{0,3}d\s{1,3}ratio\b", re.I)


def breadth_ask(question: str) -> Optional[Dict[str, bool]]:
    """{"crossed": asks which stocks crossed} for a market-breadth question ("how many stocks are above their 200-day average", "which stocks
    crossed above their 200-day moving average today", "market breadth"); None for one company, an index (index_trend_ask) or a reason. Pure: tested."""
    if not question or len(question) > 140 or _BREADTH_NOT.search(question) or re.search(r"\bbeat\b", question, re.I):
        return None
    if _ADVANCE_DECLINE.search(question):
        return {"crossed": False, "ad": True}
    if not _BREADTH.search(question):
        return None
    if not re.search(r"\b(?:stocks|shares|companies|breadth)\b", question, re.I):
        return None
    return {"crossed": bool(_CROSSED.search(question))}


def _share(a: Any, n: Any) -> str:
    return f"{a / n * 100:.1f}%" if isinstance(a, int) and isinstance(n, int) and n else "—"


def breadth_lines(b: Dict[str, Any], crossed: bool, ad: bool = False) -> Optional[List[str]]:
    """The latest session's counts against the session before (above the 200-, 50- and 20-day averages; rose and fell; new 52-week highs and
    lows), from Sector Pulse's breadth; for "which stocks crossed", a line that the counts name no stock. None when not shown. Pure: tested."""
    days = [d for d in (b.get("days") or []) if isinstance(d, dict) and d.get("d")] if b.get("available") else []
    if not days or not isinstance(days[-1].get("a200"), int) or not days[-1].get("n200"):
        return None
    t = days[-1]
    p = days[-2] if len(days) > 1 else None
    line = (f"On {_iso_day(t['d'])}, {t['a200']:,} of the {t['n200']:,} stocks with 200 sessions of prices ({_share(t['a200'], t['n200'])}) closed "
            f"above their 200-day average")
    if p and isinstance(p.get("a200"), int) and p.get("n200"):
        line += f", against {p['a200']:,} of {p['n200']:,} ({_share(p['a200'], p['n200'])}) on {_iso_day(p['d'])}"
    lines = [line + ". [FinLit market breadth, Sector Pulse's stocks]"]
    if ad and isinstance(t.get("rose"), int) and isinstance(t.get("fell"), int):      # MKT-13: the ratio first, for its own session
        src = "[FinLit market breadth, Sector Pulse's stocks]"
        lines.insert(0, f"On {_iso_day(t['d'])}, {t['rose']:,} stocks rose and {t['fell']:,} fell: an advance-decline ratio of "
                        f"{t['rose'] / t['fell']:.2f} (rose ÷ fell). {src}" if t["fell"] else
                        f"On {_iso_day(t['d'])}, {t['rose']:,} stocks rose and none fell, so there is no advance-decline ratio to work out. {src}")
    if isinstance(t.get("a50"), int) and t.get("n"):
        lines.append(f"- Above their 50-day average: {t['a50']:,} of {t['n']:,} ({_share(t['a50'], t['n'])})"
                     + (f"; above their 20-day average: {t['a20']:,} ({_share(t['a20'], t['n'])})." if isinstance(t.get("a20"), int) else "."))
    if all(isinstance(t.get(k), int) for k in ("rose", "fell", "hi52", "lo52")):
        lines.append(f"- Rose: {t['rose']:,}, fell: {t['fell']:,}; new 52-week highs: {t['hi52']:,}, new 52-week lows: {t['lo52']:,}.")
    if crossed:
        net = f": the count rose by a net {t['a200'] - p['a200']:,}." if p and isinstance(p.get("a200"), int) and t["a200"] >= p["a200"] else \
            (f": the count fell by a net {p['a200'] - t['a200']:,}." if p and isinstance(p.get("a200"), int) else ".")
        lines.append("- FinLit's breadth counts do not name the stocks, so which ones crossed above the 200-day average is not held" + net)
        # B3 (23 Dec 2026, TRD-03): where the stocks above a 200-day average are listed now, and that it is another average, never the crossers
        lines.append("- The Stock screener lists the stocks now above their 200-day exponential average (its \"Price against 200-day average\" "
                     "filter above 0), a different average from the simple one counted above; it keeps no record of the day each stock crossed. "
                     "[FinLit Stock screener]")
    return lines


async def breadth_card(gw: Any, crossed: bool, ad: bool = False) -> Optional[Dict[str, Any]]:
    b = await gw.json("/api/sectors/breadth", subject="Market breadth")
    return breadth_card_of(b or {}, crossed, ad)


def breadth_card_of(b: Dict[str, Any], crossed: bool, ad: bool = False) -> Optional[Dict[str, Any]]:
    """The breadth card from Sector Pulse's breadth payload, or None. Pure: tested."""
    lines = breadth_lines(b or {}, crossed, ad)
    if not lines:
        return None
    card = {"kind": "breadth", "text": "\n".join(lines), "pages": [{"to": "/sectors", "label": "Sector Pulse"}], "sources": ["get_market_overview"],
            "shared": False, "subject": {"kind": "market", "id": "breadth"}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on; "which crossed" keeps its lines
    if answershape.enabled() and not crossed:
        days = [d for d in (b.get("days") or []) if isinstance(d, dict) and d.get("d")]
        card = shapedcards.shaped(card, shapedcards.breadth_parts(lines, days[-1], days[-2] if len(days) > 1 else None, ad))
    return card


async def breadth_card_gated(store: Any, crossed: bool, sector_ok: bool, ad: bool = False) -> Optional[Dict[str, Any]]:
    """The breadth card read from the breadth job's store (breadth.payload), as Sector Pulse's header and Today card read it whatever the old
    page's p2_breadth switch says, behind Sector Pulse's plan gate (sector_api.opens_sectors): the gate's answer for a plan without it, and no
    card before the first count (B3, 23 Dec 2026, the coordinator; B7's dry run 2: a "not counted yet" card grades a fail, the honest not-held
    reply a gap)."""
    from .. import breadth as BR
    from ..sector_api import PLAN_REQUIRED
    if not sector_ok:
        return {"kind": "breadth_gate", "text": "Market breadth (how many stocks closed above their 200-day average) is part of Sector Pulse. "
                f"{PLAN_REQUIRED['detail']} [FinLit plans]", "pages": [{"to": "/plans", "label": "See the plans"}], "sources": [], "shared": False,
                "subject": {"kind": "market", "id": "breadth"}}
    b = await BR.payload(store)
    if b is None:                     # before the first count: no card, the written answer says plainly it is not held (B7's dry run 2)
        return None
    return breadth_card_of({**b, "available": True}, crossed, ad)


def _num(v: float, unit: str) -> str:
    if unit == "%":
        return f"{v:.2f}%".replace("-", "−")
    if unit == "pp":
        return f"{v:+.2f} pp".replace("-", "−")
    if unit == "₹":
        return f"₹{v:.2f}"
    if unit == "US$ bn":
        return f"US${v:,.1f} bn"
    return f"{v:,.2f} {unit}"


def economy_lines(m: Dict[str, Any], keys: Sequence[str]) -> Optional[List[str]]:
    """One line per figure from the India economy page's own cards: the value, its period and publisher, and the reading before it. None when
    any figure asked is not on the page. Pure: tested."""
    cards_ = {c.get("key"): c for c in (m.get("cards") or []) if isinstance(c, dict)}
    upd = _day_of(m.get("updatedAt"))
    out: List[str] = []
    for k in keys:
        c = cards_.get(k)
        if not c or not isinstance(c.get("value"), (int, float)):
            return None
        unit = str(c.get("unit") or "")
        src = f"{c.get('source')}, via FinLit's India economy page" + (f" · updated {upd}" if upd else "")
        period = str(c.get("period") or "")
        line = f"{c.get('label')}: {_num(float(c['value']), unit)}" + (f", {period}" if "(" in period else f" ({period})" if period else "")
        if isinstance(c.get("prev"), (int, float)) and c.get("prevPeriod"):
            pp = str(c["prevPeriod"])
            avg = "monthly average " if "monthly average" in str(c.get("what") or "").lower() and re.fullmatch(r"[A-Z][a-z]{2} \d{4}", pp) else ""
            word = "" if pp.startswith(("before", "previous")) else "on " if re.match(r"\d{1,2} [A-Z][a-z]{2} \d{4}$", pp) else "in "
            line += f"; {_num(float(c['prev']), unit)} {avg}{word}{pp}"
        if isinstance(c.get("yearAgo"), (int, float)):
            line += f"; {_num(float(c['yearAgo']), unit)} a year earlier"
        out.append(f"{line} [{src}]")
    return out


async def economy_card(gw: Any, keys: Sequence[str]) -> Optional[Dict[str, Any]]:
    m = await gw.json("/api/macro", subject="The India economy page")
    lines = economy_lines(m or {}, keys)
    if not lines:
        return None
    cards_ = {c.get("key"): c for c in (m.get("cards") or []) if isinstance(c, dict)}
    text = ["From FinLit's India economy page:"] + [f"- {x}" for x in lines]
    if len(keys) == 1 and cards_[keys[0]].get("what"):
        text.append(f"- What it measures: {cards_[keys[0]]['what']} [FinLit's India economy page]")
    return {"kind": "economy", "text": "\n".join(text), "pages": [{"to": "/macro", "label": "India economy"}], "sources": ["get_india_economy"],
            "shared": False, "subject": {"kind": "economy", "id": keys[0]}}


def indicators_of_term(t: Dict[str, Any]) -> List[str]:
    """The India economy figures a Glossary entry is about ("Repo rate" -> repo; "CPI and WPI" -> cpi, wpi). Pure: tested."""
    names = {_gkey(n) for n in [t.get("term", ""), *(t.get("aliases") or [])]}
    out = []
    for k, ps in INDICATORS:
        if any(_gkey(p) in names for p in ps) and k not in out:
            out.append(k)
    return out[:2]


# ------------------------------------------------------------------------------------------------ one question
def passes_guard(card: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The advice guard (the same rule as every written answer): a card that reads like advice is never given."""
    from .service import reads_like_advice
    if not card or not card.get("text") or reads_like_advice(card["text"]):
        return None
    return card


def define_guard(t: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A Glossary definition card through the advice guard. A term the guard holds by name (service.DEFINE_ONLY: "target price", AI-CONTENT's
    EST-11 entry) is judged as that term's definition (service.reads_like_advice with glossary_term), and without its worked example (a
    company's target is a target, whatever explains it); every other term goes through passes_guard as always. Pure over the data file apart
    from the company index: tested."""
    from .service import DEFINE_ONLY, reads_like_advice
    term = str(t.get("term") or "").strip()
    if term.lower() not in DEFINE_ONLY:
        return passes_guard(define_card(t))
    card = define_card(dict(t, example=None))
    return None if reads_like_advice(card["text"], glossary_term=term) else card


async def glossary_answer(gw: Any, question: str) -> Optional[Dict[str, Any]]:
    """The Glossary card for a question. A question naming a DEFINE_ONLY term reads FinLit's company list first (within LIST_SECONDS): the
    advice guard frees that term's definition only once it can rule out a company, so with no list (a failed or slow read) the definition is
    held back, never served unchecked, and never an error. Tested."""
    from .service import _DEFINE_ONLY_NAME
    if _DEFINE_ONLY_NAME.search(question or ""):
        try:
            await asyncio.wait_for(C.load(gw), timeout=LIST_SECONDS)
        except Exception:                     # no company list (or too slow): the definition stays held back
            log.warning("ask cards: the company list was not read for a definition", exc_info=True)
    return glossary_card(question)


def glossary_card(question: str) -> Optional[Dict[str, Any]]:
    """A card from the Glossary alone (the same for every member): define or terms. Pure over the data file: tested."""
    t = define_term(question)
    if t:
        return define_guard(t)
    pair = two_terms(question)
    if pair:
        return passes_guard(define_card(pair[0]) if pair[0].get("id") == pair[1].get("id") else terms_card(*pair))
    many = many_terms(question)
    if many:
        return passes_guard(terms_card(*many))
    return None


async def document_card(conn: Any, question: str, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """A card from the Glossary or the Learn docs only (the same for every member of a tier): define, terms, faq or section."""
    return passes_guard(_calc_card(question)) or glossary_card(question) or await library_card(conn, question, levels)


async def library_card(conn: Any, question: str, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """A card from the Learn docs: a documented question (faq) or one topic of one doc (section)."""
    from .ownreports import sums_card      # task #868: an industry's combined figure, from its Full report's Key highlights
    own = await sums_card(conn, question, levels)
    if own is not None:
        return passes_guard(own)
    cyc = await cyclical_card(conn, question)          # M6-21: the industries' profit swings over the quarters FinLit holds
    if cyc is not None:
        return passes_guard(cyc)
    lib = await library(conn)
    p = faq_match(question, lib, levels)
    if p is not None:
        return passes_guard(faq_card(p, lib))
    from .sectorcard import sector_ask, sector_card      # train-36 item 4 (M9 O2, Q7): two or more parts of one sector's doc
    sa = sector_ask(question, lib)
    if sa is not None:
        got = passes_guard(await sector_card(conn, sa[0], sa[1], levels))
        if got is not None:
            return got
    s = section_ask(question, lib)
    if s is not None:
        return passes_guard(await section_card(conn, s[0], s[1], levels))
    return None


async def live_card(gw: Any, question: str, store: Any = None, sector_ok: Optional[bool] = None) -> Optional[Dict[str, Any]]:
    """A card of live figures: India's economy (the India economy page), or the company figures the member's plan shows (figures or compare).
    A route that does not answer is no card, never an error (B3's pass of 23 Dec 2026: MKT-17's flows read raised out of card_for, so every card
    rung after this one was skipped): the ladder goes on, as with the page figures card."""
    try:
        return await _live_card(gw, question, store, sector_ok)
    except Exception as e:
        log.warning("ask cards: the live figures were not read (%s)", type(e).__name__)
        return None


async def _live_card(gw: Any, question: str, store: Any = None, sector_ok: Optional[bool] = None) -> Optional[Dict[str, Any]]:
    keys = economy_ask(question)
    if keys:
        return passes_guard(await economy_card(gw, keys))
    fk = flows_ask(question)
    if fk:
        return passes_guard(await flows_card(gw, fk))
    ih = index_high_ask(question)
    if ih:
        return passes_guard(await index_high_card(gw, *ih))
    it = index_trend_ask(question)
    if it:
        return passes_guard(await index_trend_card(gw, it))
    br = breadth_ask(question)
    if br:
        if store is not None and sector_ok is not None:      # B3 (23 Dec 2026): the counts from the store, behind Sector Pulse's plan gate
            return passes_guard(await breadth_card_gated(store, br["crossed"], sector_ok, br.get("ad", False)))
        return passes_guard(await breadth_card(gw, br["crossed"], br.get("ad", False)))
    names, symbols = await C.load(gw)
    ask = figures_ask(question, names, symbols)
    if ask is not None:
        rows = await asyncio.gather(*[company_figures(gw, s, ask.metrics) for s in ask.symbols])
        ask = settle(ask, rows)
        if ask is None:
            return None
        return passes_guard(figures_card(list(rows), ask))
    return None


# "the bank's", "its", "this company's": the page's company (B3's launch pass, 23 Dec 2026: "What is the bank's debt to equity?" asked on a bank's
# page got no card, where the same question naming the bank gets the lender line).
PAGE_POINT = re.compile(r"\b(?:its|(?:the|this) (?:company|bank|stock|business|lender|firm|nbfc)(?:'s|s'|')?)(?=[\s?,.!]|$)", re.I)


async def page_figures_card(gw: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """The figures card for the page's company when the question points at it ("What is its ROE?") and names no other company, the member, a
    regulator, a related company or another period; the same card, lender lines and all, as the question naming the company gets."""
    from . import pagecards as PG
    q = (question or "").replace("\u2019", "'")
    if not page_symbol or not PAGE_POINT.search(q) or PG.OTHER_NAME.search(q) or PG.wrong_subject(q):
        return None
    names, symbols = await C.load(gw)
    sym = page_symbol.upper()
    if sym not in symbols or C.find(q, names, symbols, limit=1):
        return None
    ask = figures_ask(PAGE_POINT.sub(f" {sym} ", q), names, symbols)
    if ask is None or ask.symbols != [sym]:
        return None
    rows = [await company_figures(gw, sym, ask.metrics)]
    settled = settle(ask, rows)
    return passes_guard(figures_card(rows, settled)) if settled is not None else None


async def holders_card(gw: Any, question: str) -> Optional[Dict[str, Any]]:
    """Institutions' holding of ONE named company, asked with no page or on another company's page (B3, 23 Dec 2026, the coordinator after #2113):
    the page holders card's own lines (pagecards.holder_lines) from the company's shareholding pattern; None for no company or two."""
    from . import pagecards as PG
    if not PG.asks_holders(question):
        return None
    try:
        names, symbols = await C.load(gw)
        found = C.find(question, names, symbols, limit=2)
        if len(found) != 1:
            return None
        sym = found[0]
        own = await gw.json(f"/api/stocks/{sym}/ownership", subject="The shareholding")
        lines = PG.holder_lines(own, question)
        if not lines:
            return None
        try:
            name = ((await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}") or {}).get("profile") or {}).get("name") or sym
        except Exception:            # the name only: the lines stand without it
            name = sym
    except Exception as e:           # the pattern not read: the ladder goes on
        log.warning("ask cards: the holders card was not read (%s)", type(e).__name__)
        return None
    card = {"kind": "holders", "text": "\n".join([f"{name} ({sym}): what institutions hold, from its shareholding pattern:"] + lines),
            "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}], "sources": ["get_shareholding"], "shared": False,
            "subject": {"kind": "company", "id": sym}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on
    if answershape.enabled():
        card = shapedcards.shaped(card, shapedcards.holders_parts(name, sym, own, lines, question), question)
    return passes_guard(card)


async def versus_card(gw: Any, question: str) -> Optional[Dict[str, Any]]:
    """CMD-10: a commodity against an index over the span FinLit holds both (ask/versuscards.py); never kept (prices move)."""
    from . import versuscards as VC
    if VC.versus_ask(question) is None:
        return None
    try:
        return passes_guard(await VC.versus_card(gw, question))
    except Exception as e:       # a history not read: the ladder goes on
        log.warning("ask cards: the versus card was not read (%s)", type(e).__name__)
        return None


async def document_figure_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """Task #961, fix 2: a figure asked of one company's document, found with its page or "I could not find this in the documents I read."
    (ask/secondread.py)."""
    from . import secondread as SR
    if not SR.names_document(question) or not SR.measures_asked(question):
        return None
    try:
        names, symbols = await C.load(gw)
        return passes_guard(await SR.document_card(conn, question, names, symbols))
    except Exception as e:       # the documents not read: the ladder goes on
        log.warning("ask cards: the document figure card was not read (%s)", type(e).__name__)
        return None


async def bank_question_card(gw: Any, store: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Task #961, fix 3: one of the four questions the panel suggests for a bank, answered from its kept filings; never kept (a filing is added)."""
    from . import businessquestions as BQ
    if store is None or BQ.asked(question) is None:
        return None
    try:
        names, symbols = await C.load(gw)
        async with store.pool.acquire() as conn:
            return passes_guard(await BQ.card(conn, question, names, symbols, page_symbol))
    except Exception as e:       # the documents not read: the ladder goes on
        log.warning("ask cards: the bank question was not answered (%s)", type(e).__name__)
        return None


async def kpi_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """Task #868 part 3: one company's KPI from FinLit's KPI registry, filed cells only (ask/kpicards.py); never kept (the figures move). A ranking
    or comparison across companies of a KPI the registry marks not comparable (NIM, PCR, credit cost) gets the card saying why instead; named
    companies with no ranking word get it side by side, each on its own basis (M6-04), when the registry holds two filed figures."""
    from . import kpicards as KC
    from . import kpitable as KT
    table = KT.asks_table(question)
    if not KC.not_comparable(question) and not KC.asks_kpi(question) and not table:
        return None
    try:
        names, symbols = await C.load(gw)
        found = C.find(question, names, symbols, limit=3)
        n = len(found)
        if n >= 2 and conn is not None and not KC.RANK.search(KC.norm(question)):
            try:                                       # S2 (23 Dec 2026): counted only the companies with the KPI asked, so one bank's own NIM
                n = len(await KC.with_kpi(conn, question, found, names))        # over time is never taken for a cross-company ask
            except Exception as e:                     # not read: counted as named, as before
                log.warning("ask cards: the companies' industries were not read (%s)", type(e).__name__)
        if table and KC.not_comparable(question) and KT.side_by_side_ok(question, n, KT.group_of(question) is not None):
            try:                                       # M6-04 (23 Dec 2026): named companies, each on its own basis, side by side, never ranked
                t = await KT.kpi_table_card(conn, question, names, symbols)
            except Exception as e:                     # not read: the card saying why it is not ranked, as before
                log.warning("ask cards: the side-by-side KPI table was not read (%s)", type(e).__name__)
                t = None
            if t is not None:
                return passes_guard(t)
        why = KC.not_ranked_card(question, n)          # a KPI each company prints on its own base is never ranked (registry: comparable)
        if why is not None:
            return passes_guard(why)
        if table:                                      # M6 (B3, 22 Dec 2026): several companies of one industry, or an NSE group
            t = await KT.kpi_table_card(conn, question, names, symbols)
            if t is not None:
                return passes_guard(t)
        if not KC.asks_kpi(question):
            return None
        return passes_guard(await KC.kpi_card(conn, question, names, symbols))
    except Exception as e:       # the registry tables missing on an older database: the ladder goes on
        log.warning("ask cards: the KPI card was not read (%s)", type(e).__name__)
        return None


async def profile_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """COM: one company's profile (what it does, from its published brief) or its revenue mix by segment or geography (from its own results
    filings), ask/profilecards.py; never kept (a brief is republished, a new quarter is filed)."""
    from . import profilecards as PC
    if PC.asks_profile(question) is None:
        return None
    try:
        return passes_guard(await PC.profile_card(gw, question, page_symbol))
    except Exception as e:       # a route that does not answer: the ladder goes on
        log.warning("ask cards: the profile card was not read (%s)", type(e).__name__)
        return None


def with_meaning(card: Dict[str, Any], gloss: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The company's own card with the Glossary's meaning as its last line ("- What a contingent liability is: ..."), or the card as it was when
    the Glossary has no entry. Pure: tested."""
    first = ((gloss or {}).get("text") or "").split("\n", 1)[0]
    term, _, meaning = first.partition(": ")
    if not term or not meaning:
        return card
    shown = term[0].lower() + term[1:] if term[1:2].islower() else term
    article = "an" if shown[0].lower() in "aeiou" else "a"
    return dict(card, text=card["text"] + f"\n- What {article} {shown} is: {meaning}",
                pages=(card.get("pages") or []) + [p for p in (gloss or {}).get("pages") or [] if p not in (card.get("pages") or [])])


async def group_growth_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """M6-10: an NSE group's fastest revenue growers and the ones that shrank in the latest quarter, from FinLit's results page
    (ask/groupresults.py); never kept (results are declared through the season)."""
    from . import groupresults as GR
    if GR.asks_group_growth(question) is None:
        return None
    try:
        return passes_guard(await GR.group_growth_card(gw, conn, question))
    except Exception as e:       # the results or the classification not read: the ladder goes on
        log.warning("ask cards: the group results card was not read (%s)", type(e).__name__)
        return None


async def ipo_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """M6-25: the IPOs of one sector that listed in a year, from FinLit's IPO records (ask/ipocards.py); never kept (prices move)."""
    from . import ipocards as IC
    if not IC.IPO.search(IC.norm(question)):
        return None
    try:
        return passes_guard(await IC.ipo_card(gw, conn, question))
    except Exception as e:       # the records or the classification not read: the ladder goes on
        log.warning("ask cards: the IPO card was not read (%s)", type(e).__name__)
        return None


def with_page_figure(card: Dict[str, Any], question: str, page_symbol: Optional[str]) -> Optional[str]:
    """The measure a definition is about, when FinLit shows it for the page's company ("what is ROE?" asked on TCS's page). Pure: tested."""
    if card.get("kind") != "define" or not page_symbol:
        return None
    t = define_term(question)
    if not t:
        return None
    names = {_gkey(n) for n in [t.get("term", ""), *(t.get("aliases") or [])]}
    for k, _, ps in METRICS:
        if any(_gkey(p) in names for p in ps):
            return k
    return None


async def page_card(gw: Any, question: str, page_symbol: Optional[str], store: Any = None) -> Optional[Dict[str, Any]]:
    """A question naming no company, asked on a company's page, about figures FinLit holds only for a company (dividends, the 52-week range,
    insider trades, institutions' holdings, the next results and record dates, the last call's words, the company's own KPIs), answered for the
    page's company (ask/pagecards.py); never kept (the figures move)."""
    from . import pagecards as PG
    if not page_symbol or (PG.asks_page(question) is None and PG.asks_page_kpi(question) is None):
        return None
    try:
        return passes_guard(await PG.page_card(gw, question, page_symbol, store))
    except Exception as e:       # a route that does not answer: the ladder goes on
        log.warning("ask cards: the page card was not read (%s)", type(e).__name__)
        return None


async def results_card(gw: Any, store: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """A company's latest quarterly results (ask/resultscard.py): the figures beside a year earlier and the quarter before, and the results
    filing's own words checked on their pages; never kept (the figures move)."""
    from . import resultscard as RC
    if not RC.asks_results(question):
        return None
    try:
        return passes_guard(await RC.results_card(gw, store, question, page_symbol))
    except Exception as e:       # a route that does not answer: the ladder goes on
        log.warning("ask cards: the results card was not read (%s)", type(e).__name__)
        return None


async def value_card(gw: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """A company's debt, one measure against its peers, or its P/E against its own past (ask/valuecards.py); never kept (the figures move)."""
    from . import valuecards as V
    if V.asks_value(question) is None:
        return None
    try:
        return passes_guard(await V.value_card(gw, question, page_symbol))
    except Exception as e:       # a route that does not answer: the ladder goes on
        log.warning("ask cards: the value card was not read (%s)", type(e).__name__)
        return None


def _live_only(question: str) -> bool:
    """A question only a live card answers, so no kept (nightly) card is read or made for it: a group's revenue growth in the latest quarter
    (M6-10, ask/groupresults.py), whose kept document card was the industry's combined figure, never the companies' ranking."""
    from .groupresults import asks_group_growth
    return bool(asks_group_growth(question or ""))


async def passes_guard_async(got: Any) -> Optional[Dict[str, Any]]:
    return passes_guard(await got)


async def _step(name: str, make: Callable[[], Any], seconds: float = CARD_MAX_SECONDS) -> Optional[Dict[str, Any]]:
    """A1 (the coordinator, 24 Dec 2026): one card of card_for's chain, in its own try. A card that fails is logged by name and gives no card,
    so the next one is tried (card_lookup's single try turned any card's fault into no card at all, with nothing saying which); a card taking more
    than a second is logged with its time, so the live log shows which card stalls, and a card that runs past its share gives way to the next
    when its share of the lookup's time (`seconds`, from card_for) runs out. The whole lookup's limit (card_lookup's wait) is never caught here: its cancellation still ends the chain. The log line holds the card's name,
    the error's class and the time, never the member's question."""
    t0 = time.monotonic()
    try:
        got = make()
        if inspect.isawaitable(got):
            got = await asyncio.wait_for(got, seconds)
        return got
    except asyncio.TimeoutError:     # this card's own share of the time (a cancellation of the whole lookup is never caught here)
        log.warning("ask cards: the %s card took longer than its %.1f s; the next card is tried", name, seconds)
        return None
    except Exception as e:
        log.warning("ask cards: the %s card failed (%s); the next card is tried", name, type(e).__name__)
        return None
    finally:
        took = time.monotonic() - t0
        if took > 1.0:
            log.info("ask cards: the %s card took %.1f s", name, took)


async def card_for(store: Any, gw: Any, question: str, levels: Sequence[str], page_symbol: Optional[str] = None,
                   sector_ok: Optional[bool] = None) -> Optional[Dict[str, Any]]:
    """The card for a question, or None: a kept document card first (nightly, or from an earlier ask of the same tier), then the Glossary, the live
    figures (India's economy, FII and DII flows, the company's report), then a company's KPI from FinLit's KPI registry (task #868), then the Learn docs. A Glossary or document card is kept for its tier; live figures never."""
    if not enabled() or not question or len(question) > 300:
        return None
    key = KEY.format(v=version(), tier=tier_of(levels), h=qhash(question))
    card: Optional[Dict[str, Any]] = None
    try:
        # M6-10 (B3, 24 Dec 2026): a group's revenue growth in the latest quarter is the live ranking (groupresults); a kept document card (the
        # industry's combined figure) never stands in for it
        raw = None if _live_only(question) else await store.redis.get(key)
        card = json.loads(raw) if raw else None
    except Exception:
        card = None
    fresh = card is None
    # A1 (the coordinator, 24 Dec 2026, from the owner's M9 run: the right company was found, yet no card answered): each card in its own try
    # (_step), so one card's fault never sinks the cards after it, and the live log names a card that fails or stalls. Each card's share of the
    # lookup's time: what is left of LOOKUP_SECONDS, less EXPLAINER_SECONDS kept for the explainer at the end, at most CARD_MAX_SECONDS.
    deadline = time.monotonic() + LOOKUP_SECONDS

    def share(last: bool = False) -> float:
        left = deadline - time.monotonic() - (0.0 if last else EXPLAINER_SECONDS)
        return max(0.05, min(CARD_MAX_SECONDS, left))
    if card is None:
        card = await _step("calc", lambda: passes_guard(_calc_card(question)), share())
    if card is None:                          # task #961, fix 3: a bank's four suggested questions, from its own filings (ask/businessquestions.py)
        card = await _step("bank question", lambda: bank_question_card(gw, store, question, page_symbol), share())
    from . import pagecards as PG
    if card is None and page_symbol and PG.doc_first(question):    # B3 (23 Dec 2026): "What are the contingent liabilities?" on a page
        card = await _step("page document", lambda: page_card(gw, question, page_symbol, store), share())
        if card is not None:
            words = (PG.doc_ask(question) or ("", (), ""))[2]
            card = with_meaning(card, glossary_card(question) or (glossary_card(f"What is {words}?") if words else None))
    if card is None:                          # B3 (23 Dec 2026, PFT-17): old against new tax regime, the formula and the steps (ask/taxcards.py)
        from .taxcards import regime_card
        card = await _step("tax regime", lambda: passes_guard(regime_card(question)), share())
    if card is None:
        card = await _step("glossary", lambda: glossary_answer(gw, question), share())
    if card is None and page_symbol:          # B3 (22 Dec 2026): figures FinLit holds only for a company, for the page's company (ask/pagecards.py)
        card = await _step("page", lambda: page_card(gw, question, page_symbol, store), share())
    if card is None:                          # B3 (23 Dec 2026): institutions' holding of one named company, no page needed
        card = await _step("holders", lambda: holders_card(gw, question), share())
    if card is None:
        card = await _step("live", lambda: live_card(gw, question, store, sector_ok), share())
    if card is None and page_symbol:          # B3 (23 Dec 2026): a figure asked of the page's company ("What is the bank's debt to equity?")
        card = await _step("page figures", lambda: page_figures_card(gw, question, page_symbol), share())
    if card is None:                          # B3 (23 Dec 2026, CMD-10): gold or silver against the Nifty, over the span FinLit holds both
        card = await _step("versus", lambda: versus_card(gw, question), share())
    if card is None:                          # B3 (22 Dec 2026): a company's latest quarterly results, figures and the filing's checked words
        card = await _step("results", lambda: results_card(gw, store, question, page_symbol), share())
    if card is None:                          # B3 (22 Dec 2026): debt, one measure against peers, P/E against its own past (ask/valuecards.py)
        card = await _step("value", lambda: value_card(gw, question, page_symbol), share())
    if card is None:
        try:
            async with store.pool.acquire() as conn:
                card = await _step("document figure", lambda: document_figure_card(gw, conn, question), share())     # task #961, fix 2
                if card is None:
                    card = await _step("kpi", lambda: kpi_card(gw, conn, question), share())
                if card is None:
                    card = await _step("profile", lambda: profile_card(gw, question, page_symbol), share())   # COM (B3, 22 Dec 2026): what a company does, its mix
                if card is None:
                    card = await _step("ipo", lambda: ipo_card(gw, conn, question), share())   # M6-25 (B3, 23 Dec 2026): one sector's IPOs of a year
                if card is None:
                    card = await _step("group growth", lambda: group_growth_card(gw, conn, question), share())   # M6-10 (B3, 23 Dec 2026): a group's revenue growth
                if card is None:
                    card = await _step("library", lambda: library_card(conn, question, levels), share())
        except (asyncpg.exceptions.PostgresError, asyncpg.exceptions.InterfaceError, OSError) as e:   # the pool not reached: the written answer
            log.warning("ask cards: the store was not reached for the KPI, profile, IPO, group and library cards (%s)", type(e).__name__)
    if card is None:                          # B7 (25 Dec 2026, A2): a broad company ask, explained from FinLit's figures (ask/companyexplain.py; switch
        from .companyexplain import company_card   # on); last, with the time kept back for it (the coordinator's order for A1)
        card = await _step("company explainer", lambda: passes_guard_async(company_card(gw, store, question, page_symbol)), share(last=True))
    if fresh and card is not None and card.get("shared"):
        try:
            await store.redis.set(key, json.dumps(card), ex=LIVE_SECONDS)
        except Exception:   # nosec B110 - a cache write never breaks an answer
            pass
    if card is not None and card.get("kind") == "define":
        t = define_term(question) or (two_terms(question) or (None, None))[0]
        keys = indicators_of_term(t) if t else []
        if keys:
            try:
                m = await gw.json("/api/macro", subject="The India economy page")
            except Exception:       # the definition stands without today's figure
                m = None
            now = economy_lines(m or {}, keys)
            if now:
                card = passes_guard(dict(card, text=card["text"] + "".join(f"\n- Now: {x}" for x in now),
                                         pages=(card.get("pages") or []) + [{"to": "/macro", "label": "India economy"}]))
    if card is not None and page_symbol:
        k = with_page_figure(card, question, page_symbol)
        if k:
            try:
                fig = await company_figures(gw, page_symbol, [k])
            except Exception:       # the definition stands without the company's figure
                fig = None
            if fig and k in fig["figures"]:
                label, shown, period, src = fig["figures"][k]
                card = dict(card, text=card["text"] + f"\n- {fig['name']} ({page_symbol}): {label} {shown}" +
                            (f" ({period})" if period and period not in src else "") + f" [{src}]",
                            pages=(card.get("pages") or []) + [{"to": f"/stocks/{page_symbol}", "label": f"{page_symbol} company report"}])
                card = passes_guard(card)
    return card


# ------------------------------------------------------------------------------------------------ nightly: the most-asked questions
async def most_asked(conn: Any, n: int = TOP, days: int = LOG_DAYS) -> Tuple[List[str], Dict[str, int]]:
    """The n questions asked most in the last `days` days (FinLit AI's question memory and the Learn question log), counted by their words; the
    team's question bank fills the list when fewer were asked. Only the questions' words are read: never who asked."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    counts: Dict[str, int] = {}
    text_of: Dict[str, str] = {}
    sources = {"memory": 0, "learn": 0, "bank": 0}
    for table, col, src in (("ai_question_memory", "asked_at", "memory"), ("doc_question_log", "asked_at", "learn")):
        if not await conn.fetchval("SELECT to_regclass($1) IS NOT NULL", table):
            continue
        rows = await conn.fetch(f"SELECT question FROM {table} WHERE {col} >= $1 ORDER BY {col} DESC LIMIT 50000", since)  # nosec B608 - fixed names
        for r in rows:
            q = " ".join(str(r["question"] or "").split())[:300]
            k = qkey(q)
            if len(k) < 3:
                continue
            counts[k] = counts.get(k, 0) + 1
            text_of.setdefault(k, q)
            sources[src] += 1
    ranked = sorted(counts, key=lambda k: (-counts[k], k))[:n]
    out = [text_of[k] for k in ranked]
    if len(out) < n:
        from .qbank import bank
        have = set(ranked)
        for q in bank()["questions"]:
            k = qkey(q["question"])
            if k not in have:
                out.append(q["question"])
                have.add(k)
                sources["bank"] += 1
            if len(out) >= n:
                break
    return out, sources


async def precompute(store: Any, n: int = TOP, max_minutes: float = 20.0) -> Dict[str, Any]:
    """Job "ask-cards": the document cards of the most-asked questions, for both tiers, kept in Redis until after the next night."""
    started = time.monotonic()
    async with store.pool.acquire() as conn:
        questions, sources = await most_asked(conn, n)
        await library(conn, fresh=True)
        made = {"free": 0, "paid": 0}
        kinds: Dict[str, int] = {}
        done = 0
        for q in questions:
            if time.monotonic() - started > max_minutes * 60:
                break
            if _live_only(q):                  # M6-10: answered live, never kept (card_for reads no kept card for it)
                done += 1
                continue
            for tier, levels in (("free", ["free"]), ("paid", ["free", "paid"])):
                try:
                    card = await document_card(conn, q, levels)
                except Exception:
                    log.warning("ask-cards: a card could not be built", exc_info=True)
                    card = None
                if card is None:
                    continue
                await store.redis.set(KEY.format(v=version(), tier=tier, h=qhash(q)), json.dumps(card), ex=NIGHT_SECONDS)
                made[tier] += 1
                if tier == "paid":
                    kinds[card["kind"]] = kinds.get(card["kind"], 0) + 1
            done += 1
    res = {"status": "ok" if done == len(questions) else "partial", "questions": len(questions), "checked": done, "cards": made, "kinds": kinds,
           "sharePaid": round(100.0 * made["paid"] / done, 1) if done else 0.0, "from": sources, "seconds": round(time.monotonic() - started, 1)}
    try:
        await store.redis.set(RUN_KEY, json.dumps({**res, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}), ex=8 * 86400)
    except Exception:   # nosec B110 - the summary is a convenience
        pass
    return res


async def has_work(store: Any) -> Optional[bool]:
    """Probe: no run in the last 20 hours."""
    try:
        raw = await store.redis.get(RUN_KEY)
    except Exception:
        return None
    if not raw:
        return True
    try:
        at = datetime.fromisoformat(json.loads(raw)["at"])
    except (ValueError, KeyError, TypeError):
        return True
    return datetime.now(timezone.utc) - at > timedelta(hours=20)



# M6-21 (h2h run 6, an honest gap): "Which industries are most cyclical, and how did their profits behave in the last downturn?" FinLit's nightly
# industry facts (learn/nightfacts.py, table doc_facts) hold five quarters of each industry's combined profit, from its largest companies'
# results; not a full cycle, and nothing from the last downturn. The card says exactly that: the industries whose combined profit (continuing
# operations, one-offs out) swung most over the quarters held, each with its low and high quarter, and a plain line that the last downturn is
# not held. Never called "the most cyclical": five quarters cannot show a cycle.
_CYCLICAL = re.compile(r"\bcyclical(?:s|ity)?\b|\b(?:last|previous|recent|past)\s+downturns?\b|\bbusiness cycles?\b|\bboom and bust\b", re.I)
_CYC_GROUP = re.compile(r"\b(?:industr(?:y|ies)|sectors?)\b", re.I)
CYC_MIN_CR = 500.0          # an industry's combined profit must average this much a quarter (Rs Cr): smaller sums swing on one company
CYC_TOP = 5


def cyclical_ask(question: str) -> bool:
    """A question about which industries or sectors are cyclical, or how they fared in a downturn. Pure: tested."""
    q = " ".join((question or "").split())
    return bool(q) and len(q) <= 200 and bool(_CYCLICAL.search(q)) and bool(_CYC_GROUP.search(q))


def _swing(row: Dict[str, Any]) -> Optional[Tuple[float, int, int]]:
    """(swing as a share of the average, index of the low quarter, index of the high quarter) of one industry's combined profit, or None."""
    qs = row.get("quarter_sums") or {}
    p = qs.get("net_profit_continuing") or qs.get("net_profit")
    quarters = qs.get("quarters") or []
    if not isinstance(p, list) or len(p) < 4 or len(p) != len(quarters) or any(not isinstance(x, (int, float)) for x in p):
        return None
    avg = sum(p) / len(p)
    if avg < CYC_MIN_CR:
        return None
    lo, hi = min(range(len(p)), key=lambda i: p[i]), max(range(len(p)), key=lambda i: p[i])
    return (p[hi] - p[lo]) / avg, lo, hi


def _cr(v: float) -> str:
    from ..learn.figures import inr
    return ("−" if v < 0 else "") + f"₹{inr(v)} Cr"


def cyclical_lines(rows: Sequence[Dict[str, Any]], top: int = CYC_TOP) -> Optional[List[str]]:
    """The card's lines from the industries' nightly facts ([{name, as_of, quarter_sums}]), or None when fewer than three can be read. Pure: tested."""
    from ..learn.figures import inr
    got = []
    for r in rows:
        s = _swing(r)
        if s is not None:
            got.append((s, r))
    if len(got) < 3:
        return None
    got.sort(key=lambda x: (-x[0][0], str(x[1].get("name") or "")))
    quarters = (got[0][1]["quarter_sums"]).get("quarters") or []
    span = f"{quarters[0]} to {quarters[-1]}" if quarters else "the quarters held"
    as_of = max(str(r.get("as_of") or "") for _, r in got)
    out = [f"FinLit's industry figures hold {len(quarters)} quarters of each industry's combined profit ({span}), not a full business cycle, so "
           f"they cannot say which industries are cyclical. Among the {len(got)} industries whose largest companies earned ₹{inr(CYC_MIN_CR)} Cr "
           f"or more a quarter, these had the widest swing in combined net profit (continuing operations) over those quarters:"]
    for (sw, lo, hi), r in got[:top]:
        qs = r["quarter_sums"]
        p = qs.get("net_profit_continuing") or qs.get("net_profit")
        q = qs.get("quarters")
        src = f"FinLit Learn: {r.get('name')}, nightly industry figures" + (f", {day_text(date.fromisoformat(str(r['as_of'])))}" if r.get("as_of") else "")
        out.append(f"- {r.get('name')}: from {_cr(p[lo])} in {q[lo]} to {_cr(p[hi])} in {q[hi]}, a swing of {sw * 100:.0f}% of its "
                   f"quarterly average ({qs.get('companies')} largest companies) [{src}]")
    out.append("FinLit does not hold industry profits through the last downturn (2020–21), so how these industries' profits behaved then is not "
               "answered here." + (f" Figures as of {day_text(date.fromisoformat(as_of))}." if as_of else ""))
    return out


async def cyclical_card(conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """M6-21's card from the industries' nightly facts (doc_facts, industry level), or None."""
    if not cyclical_ask(question):
        return None
    rows = await conn.fetch(
        "SELECT f.as_of, f.facts -> 'quarter_sums' AS qs, d.name, d.slug FROM doc_facts f JOIN doc d ON d.doc_id = f.doc_id "
        "WHERE f.level = 'industry' AND d.status = 'live'")
    data = [{"name": r["name"], "slug": r["slug"], "as_of": r["as_of"].isoformat() if r["as_of"] else None,
             "quarter_sums": (json.loads(r["qs"]) if isinstance(r["qs"], str) else r["qs"]) or {}} for r in rows]
    lines = cyclical_lines(data)
    if not lines:
        return None
    return {"kind": "cyclical", "text": "\n".join(lines), "pages": [{"to": "/learn/sectors", "label": "Learn: industries"}],
            "sources": ["read_finlit_page"], "shared": True, "subject": {"kind": "market", "id": "industry-profit-swings"}}
