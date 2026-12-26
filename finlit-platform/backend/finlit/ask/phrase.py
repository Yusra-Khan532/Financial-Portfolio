"""The whole-phrase reader shared by FinLit AI's cards (B3, 26 Dec 2026; the coordinator's rule after the near-miss probe of the train-36 cards:
read the WHOLE subject, never one word in it). One small pure module that every card calls, so they decline the same near misses the same way:

  mine(q)            the member's own holdings or money ("my", "I hold", "did I get"): a card about a company's or a group's record declines
  abroad(q)          another country's market or companies (US, UK, China, S&P 500, Nasdaq ...)
  fund(q)            a mutual fund, an ETF or a scheme rather than a company
  subject_phrases    the words before each stocks / shares / companies, back to a stop word or a mark, filler left out
  measures(q)        the measures a question names (profit, revenue, debt, net debt, dividend, margin ...), so a card answers only its own and
                     never drops another one silently
  other_measures     the measures named beyond those a card holds
  reversed_rank(q)   a reversed ranking ("cut debt the least", "smallest", "barely"): a card that ranks the most declines, never answers it with
                     the opposite list
  how_calculated(q)  "how is it calculated / worked out", "the formula for": the Glossary's or the ratio answer's, never a card's figures

This file is copied unchanged into each card's branch (identical files merge without conflict). Pure: tested in tests/test_phrase.py.
"""
from __future__ import annotations

import re
from typing import Iterable, List, Set

MINE = re.compile(r"\b(?:my|mine|i hold|i own|i have|i bought|i sold|did i (?:get|receive|earn|make)|will i (?:get|receive)|have i (?:got|received)|"
                  r"me paid|our portfolio)\b", re.I)
ABROAD = re.compile(r"\b(?:us|u\.s\.|usa|american|america|uk|british|britain|china|chinese|japan(?:ese)?|europe(?:an)?|german(?:y)?|global|world|"
                    r"wall street|s&p(?: ?500)?|nasdaq|dow(?: jones)?|ftse|nikkei|hang seng)\b", re.I)
FUND = re.compile(r"\b(?:mutual funds?|funds?|etfs?|schemes?|index funds?|sips?|nfos?)\b", re.I)
FILLER = {"why", "how", "have", "has", "had", "did", "do", "does", "which", "what", "the", "all", "listed", "indian", "india's", "indias", "nse",
          "of", "in", "were", "are", "is", "about", "top", "best", "worst", "much", "many", "so", "far", "among", "from", "for", "our", "these",
          "those", "most", "main", "major", "big", "largest", "leading", "key", "india", "done", "doing", "performed", "moved"}
STOP = {"with", "than", "versus", "vs", "compared", "against", "or"}
NOUN = re.compile(r"\b(?:stocks|shares|companies|names|scrips|counters)\b", re.I)
# Reversed rankings and calculation asks (the coordinator's probe, 26 Dec 2026): read as plain words, no pattern over the question.
# "sabse kam" is "the least" except before a verb ("debt sabse kam kiya" is "reduced debt the most"), so the next word decides.
REVERSED = {"least", "smallest", "slowest", "lowest", "fewest", "minimum", "minimal", "weakest", "barely", "hardly", "scarcely", "bottom"}
KAM_VERBS = {"kiya", "kiye", "kiyi", "ki", "kar", "kara", "karna", "karne", "karke", "kari", "hua", "hue", "hui", "ho", "hota", "hote", "hoti"}
CALC = {"calculate", "calculated", "calculates", "calculating", "calculation", "calculations", "compute", "computed", "computes", "computing",
        "formula", "formulas", "formulae", "derive", "derived", "nikalte", "nikala", "nikale", "nikalta", "nikalein"}
CALC_PAIRS = {("worked", "out"), ("work", "out"), ("works", "out"), ("arrived", "at"), ("arrive", "at")}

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
    """Another country's market or companies. Capital "US" (or "U.S.", "USA") is the country; lower-case "us" is only ever the pronoun ("tell
    us", "show us"), the coordinator's ruling of 26 Dec 2026. Pure: tested."""
    q = question or ""
    for m in ABROAD.finditer(q):
        if m.group(0).lower() == "us" and m.group(0) != "US":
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


def _plain_words(question: str) -> List[str]:
    return re.findall(r"[a-z0-9']+", (question or "")[:400].lower())


def reversed_rank(question: str) -> bool:
    """A reversed ranking: the least, smallest, slowest, lowest, fewest, barely, "sabse kam" before a noun. Pure: tested."""
    w = _plain_words(question)
    if any(x in REVERSED for x in w):
        return True
    return any(w[i] == "sabse" and w[i + 1] == "kam" and (i + 2 >= len(w) or w[i + 2] not in KAM_VERBS) for i in range(len(w) - 1))


def how_calculated(question: str) -> bool:
    """How a figure is calculated, computed, worked out or arrived at, or its formula. Pure: tested."""
    w = _plain_words(question)
    return any(x in CALC for x in w) or any(p in CALC_PAIRS for p in zip(w, w[1:]))
