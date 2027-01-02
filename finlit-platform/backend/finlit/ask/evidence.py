"""What the outside writer is given before it starts (WRITER PR 1, the coordinator, 26 Dec 2026), beside the company block (ask/companyblock.py):

- answers(card, question): with the writer on, an answer card stands in for the written answer only when it answers the question: never a
  bare price, never a "FinLit does not hold" or "not shown" opening (the written answer says what is held and where the rest is);
- theme_search(...): a theme question with no Learn doc (no company named) reads the search's best document pages before the writer starts;
- doc_plan(...): the 2nd and 3rd named companies get their best documents too, inside the same total size as one company's.

Pure: tested (tests/test_writer_company_block.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

QUOTE_SOURCES = {"get_stock_quote", "get_batch_quotes"}
# a price question: "price" but never "price to earnings / book / sales" (a ratio); "kitna" (how much) only when no other measure is named
PRICE_ASK = re.compile(r"\b(?:share price|stock price|price(?![- ]to\b)|trading at|quote|market cap(?:itali[sz]ation)?|bhav|52[- ]week)\b", re.I)
KITNA = re.compile(r"\b(?:kitna|kitni|kitne)\b", re.I)
OTHER_MEASURE = re.compile(r"\b(?:profit|profits|revenue|sales|income|margin|margins|ebitda|eps|roe|roce|debt|dividend|dividends|npa|nim|casa|"
                           r"loan|loans|deposits?|growth|cash|assets?|equity|ratio|p/?e|p/?b|book value|order book|capex|tax|turnover|munafa|"
                           r"kamai|karz|udhaar)\b", re.I)


def price_ask(question: str) -> bool:
    """Whether the question asks for the share price itself. Pure: tested."""
    q = question or ""
    return bool(PRICE_ASK.search(q)) or (bool(KITNA.search(q)) and not OTHER_MEASURE.search(q))
EMPTY_OPEN = re.compile(r"^\W*(?:finlit (?:does not|doesn't|did not|didn't) (?:hold|find|have)|not shown|not read|no figure|no data|"
                        r"(?:we|i) (?:could not|couldn't|did not|didn't) find|nothing (?:held|found)|.{0,80}\bhas no figure\b)", re.I)
THEME_KINDS = {"sectors", "financials", "news", "risk", "economy", "regulation"}
THEME_MIN_WORDS = 6
THEME_PAGES = 4


def _first_line(text: str) -> str:
    return next((ln.strip() for ln in (text or "").splitlines() if ln.strip()), "")


def answers(card: Optional[Dict[str, Any]], question: str) -> bool:
    """Whether a card may stand in for the written answer when the writer is on. False for no text, a card that opens with what FinLit does
    not hold, and a card read from the price alone when the question asks something other than the price. Pure: tested."""
    if not card or not str(card.get("text") or "").strip():
        return False
    if EMPTY_OPEN.search(_first_line(str(card["text"]))):
        return False
    sources = set(card.get("sources") or [])
    if sources and sources <= QUOTE_SOURCES and not price_ask(question):
        return False
    parts = card.get("parts")
    if card.get("kind") == "company" and isinstance(parts, dict) and not (parts.get("meaning") or parts.get("context")):
        return False                    # an explainer with nothing but its missing list is no answer
    return True


def theme_search(question: str, kinds: Sequence[str], named: Sequence[str], own: bool, page: Optional[str] = None,
                 followup: bool = False) -> Optional[Tuple[str, Dict[str, Any]]]:
    """(tool, args) of the document search read before the writer for a theme question (a first question, no company named, no company page,
    no Learn doc read, a sector, results, news, risk, economy or rules question of at least six words); None otherwise. A follow-up ("why has
    its margin been so low?") is about the chat's subject, which its carried figures name, never a theme. Pure: tested."""
    q = " ".join((question or "").split())
    if own or followup or named or page or len(q.split()) < THEME_MIN_WORDS or not (set(kinds) & THEME_KINDS):
        return None
    return "search_documents", {"query": q[:300], "limit": THEME_PAGES}


def doc_plan(syms: Sequence[str], kinds: Sequence[str], shares: Sequence[int]) -> List[Tuple[str, str, int]]:
    """(symbol, document, max characters) for each named company (at most 3) and each document kind; the first company's shares stand, and with
    more companies every share is divided among them, at least 1,500 characters each, so the total does not grow. Pure: tested."""
    syms = [s for s in syms if s][:3]
    if not syms:
        return []
    n = len(syms)
    return [(s, k, max(1500, c // n) if n > 1 else c) for s in syms for k, c in zip(kinds, shares)]
