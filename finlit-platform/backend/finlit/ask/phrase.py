"""The whole-phrase reader shared by FinLit AI's cards (B3, 26 Dec 2026; the coordinator's rule after the near-miss probe of the train-36 cards:
read the WHOLE subject, never one word in it). One small pure module that every card calls, so they decline the same near misses the same way:

  mine(q)            the member's own holdings or money ("my", "I hold", "did I get"): a card about a company's or a group's record declines
  abroad(q)          another country's market or companies (US, UK, China, S&P 500, Nasdaq ...)
  fund(q)            a mutual fund, an ETF or a scheme rather than a company
  subject_phrases    the words before each stocks / shares / companies, back to a stop word or a mark, filler left out
  measures(q)        the measures a question names (profit, revenue, debt, net debt, dividend, margin ...), so a card answers only its own and
                     never drops another one silently
  other_measures     the measures named beyond those a card holds

This file is copied unchanged into each card's branch (identical files merge without conflict). Pure: tested in tests/test_phrase.py.
"""
from __future__ import annotations

import re
from typing import Iterable, List, Set

MINE = re.compile(r"\b(?:my|mine|i hold|i own|i have|i bought|i sold|did i (?:get|receive|earn|make)|will i (?:get|receive)|have i (?:got|received)|"
                  r"me paid|our portfolio)\b", re.I)
ABROAD = re.compile(r"\b(?:us|u\.s\.|usa|american|america|uk|british|britain|china|chinese|japan(?:ese)?|europe(?:an)?|german(?:y)?|global|world|"
                    r"wall street|s&p(?: ?500)?|nasdaq|dow(?: jones)?|ftse|nikkei|hang seng)\b", re.I)
# "US" in capitals or "the US"/"in the US": "us" the pronoun ("tell us") is not a country
_US_PRONOUN = re.compile(r"\b(?:tell|show|give|help|let|for|to|with)\s+us\b", re.I)
FUND = re.compile(r"\b(?:mutual funds?|funds?|etfs?|schemes?|index funds?|sips?|nfos?)\b", re.I)
FILLER = {"why", "how", "have", "has", "had", "did", "do", "does", "which", "what", "the", "all", "listed", "indian", "india's", "indias", "nse",
          "of", "in", "were", "are", "is", "about", "top", "best", "worst", "much", "many", "so", "far", "among", "from", "for", "our", "these",
          "those", "most", "main", "major", "big", "largest", "leading", "key", "india", "done", "doing", "performed", "moved"}
STOP = {"with", "than", "versus", "vs", "compared", "against", "or"}
NOUN = re.compile(r"\b(?:stocks|shares|companies|names|scrips|counters)\b", re.I)

# The measures, longer names first; each a family and a kind (a plain name stands for any kind of its family)
MEASURES = (
    ("net debt", r"net debt|net borrowings"),
    ("debt to equity", r"debt[- ]to[- ]equity|debt/equity|gearing|leverage ratio"),
    ("working capital", r"working capital(?: debt| loans?)?"),
    ("debt", r"debt|borrowings?|loans?"),
    ("dividend", r"dividends?|dividend yield|payouts?|payout ratio"),
    ("buyback", r"buybacks?|buy-backs?"),
    ("EPS", r"eps|earnings per share"),
    ("margin", r"(?:gross |operating |ebitda |net )?margins?"),
    ("EBITDA", r"ebitda|operating profit"),
    ("profit", r"net profit|profits?|pat|earnings|bottom line"),
    ("revenue", r"revenues?|sales|top line|turnover"),
    ("cash flow", r"cash flows?|free cash flow|fcf"),
    ("assets", r"total assets|assets|net worth|book value"),
    ("costs", r"costs?|expenses?"),
    ("credit rating", r"credit ratings?|ratings?"),
    ("price", r"share price|stock price|price|returns?"),
    ("valuation", r"p/?e|price[- ]to[- ]earnings|p/?b|price[- ]to[- ]book|ev/ebitda|valuations?|multiples?"),
)
_MEASURE_RX = [(name, re.compile(r"\b(?:" + rx + r")\b", re.I)) for name, rx in MEASURES]


def mine(question: str) -> bool:
    """The member's own holdings or money. Pure: tested."""
    return bool(MINE.search(question or ""))


def abroad(question: str) -> bool:
    """Another country's market or companies; "us" the pronoun is not the US. Pure: tested."""
    q = question or ""
    for m in ABROAD.finditer(q):
        word = m.group(0)
        if word.lower() == "us" and (word != "US" and not re.search(r"\b(?:the|in|of)\s+us\b", q[max(0, m.start() - 4):m.end()], re.I)
                                     or _US_PRONOUN.search(q[max(0, m.start() - 6):m.end()])):
            continue
        return True
    return False


def fund(question: str) -> bool:
    """A mutual fund, an ETF or a scheme. Pure: tested."""
    return bool(FUND.search(question or ""))


def subject_phrases(question: str) -> List[str]:
    """The words before each stocks / shares / companies, back to a stop word or a mark, filler left out, lower case. Pure: tested."""
    q = " ".join((question or "").split())
    out = []
    for m in NOUN.finditer(q):
        before = re.split(r"[,:;?!.()]", q[:m.start()])[-1]
        words = re.findall(r"[A-Za-z0-9&'-]+", before)
        keep: List[str] = []
        for w in reversed(words[-7:]):
            lw = w.lower().strip("'")
            if lw in STOP:
                break
            keep.insert(0, lw)
        while keep and keep[0] in FILLER:
            keep.pop(0)
        out.append(" ".join(w for w in keep if w != "the"))
    return out


def measures(question: str) -> List[str]:
    """The measures a question names, in order, each once; a longer name wins over the shorter inside it ("net debt", not also "debt").
    Pure: tested."""
    q = question or ""
    spans: List[tuple] = []
    for name, rx in _MEASURE_RX:
        for m in rx.finditer(q):
            if not any(a <= m.start() < b or a < m.end() <= b for a, b, _ in spans):
                spans.append((m.start(), m.end(), name))
    return list(dict.fromkeys(n for _a, _b, n in sorted(spans)))


def other_measures(question: str, own: Iterable[str]) -> List[str]:
    """The measures the question names beyond the card's own. Pure: tested."""
    keep: Set[str] = set(own)
    return [m for m in measures(question) if m not in keep]
