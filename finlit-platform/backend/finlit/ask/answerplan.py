"""Which answer document a question gets (ANSWER-PRESENTATION.md, section 4 and 5.2): its type and its blocks in order, decided before
anything is written, from ask/blueprints.kind_of and the question's own parts. Pure: tested (tests/test_answer_fill.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional, Sequence, Tuple

from . import blueprints
from .advice import advice_intent

_CLOSE = ("nothold", "sources", "followups")
BLOCKS: Dict[str, Tuple[str, ...]] = {
    "results": ("keyfigures", "table", "bridge", "twosides", "quote", "chart", "howtoread", "watch"),
    "overview": ("points", "keyfigures", "table", "twosides", "watch"),
    "change": ("table", "chart", "points", "twosides"),
    "comparison": ("table", "chart", "points", "howtoread", "watch"),
    "valuation": ("table", "chart", "points", "howtoread"),
    "sector": ("definition", "table", "points", "twosides", "watch"),
    "concept": ("definition", "table", "howtoread"),
    "move": ("keyfigures", "chart", "timeline", "points", "nothold"),
    "lately": ("timeline", "table", "watch"),
    "ranking": ("table", "points"),
    "measure": ("table", "chart", "points"),
    "management": ("quote", "table", "points"),
    "advice": ("table", "twosides", "watch"),
    "howto": ("points",),
    "figure": (),
}
OF_KIND = {"results": "results", "bank_results": "results", "company": "overview", "bank": "overview", "risks": "overview", "bank_risk": "overview",
           "compare": "comparison", "compare_concept": "comparison", "valuation": "valuation", "sector": "sector", "concept": "concept",
           "move": "move", "news": "lately", "howto": "howto", "lookup": "figure"}
_LATELY = re.compile(r"\b(?:what(?:'s| is| has| have)? (?:new|happen\w*)|latest (?:news|updates?)|recent (?:news|updates?|developments?)|lately)\b", re.I)
_SAID = re.compile(r"\b(?:management|ceo|cfo|con-?call|earnings call)\b.*\b(?:say|said|saying|guid\w*|comment\w*|talk\w*|told)\b|"
                   r"\bwhat did .{1,60} say\b", re.I)
_RANK = re.compile(r"\b(?:top|highest|lowest|biggest|largest|smallest|most|least) (?:\d+ )?[a-z -]{0,40}\b(?:companies|stocks|banks|funds|shares|firms)\b|"
                   r"\bwhich (?:companies|stocks|banks|funds|firms)\b|\blist of\b", re.I)
_MEASURE = re.compile(r"\b(?:dividends?|shareholding|promoter holding|ownership|who owns|history of)\b", re.I)
_CHANGED = re.compile(r"\bhow (?:has|have|did) .{1,60}\b(?:chang\w*|evolv\w*|grow\w*|progress\w*|develop\w*)\b|\bover the (?:last|past) (?:\w+ )?(?:years|decade)\b", re.I)
_WELL = re.compile(r"\b(?:went|go(?:ing|es)?|doing) (?:well|right|good)\b.*\b(?:not|didn'?t|wrong|bad(?:ly)?|poorly)\b", re.I)
_RISKS = re.compile(r"\bstrengths?\b.*\b(?:risks?|weak\w*)\b|\b(?:risks?|weak\w*)\b.*\bstrengths?\b", re.I)
_LINE = re.compile(r"\b(?:margins?|profits?|sales|revenue|income|earnings|costs?|loss(?:es)?|npas?|bad loans)\b", re.I)      # "why did its margin fall" is about results
_FOR = re.compile(r"\b(?:for and against|pros and cons|bull and bear)\b", re.I)


def headings(question: str, kind: str) -> Tuple[str, str]:
    """The two side-by-side headings: the question's own parts when it names them."""
    if _FOR.search(question):
        return "For", "Against"
    if _RISKS.search(question) or (kind != "results" and not _WELL.search(question)):
        return "Strengths", "Risks"
    return "What went well", "What did not"


def plan(question: str, kinds: Sequence[str] = (), bank: bool = False) -> Optional[Dict[str, Any]]:
    """{type, blocks, sides} for a question, or None when it needs no document of its own (a greeting, the member's own holdings, outside
    markets). A one-figure question keeps its one line."""
    q = " ".join((question or "").split())
    kind = blueprints.kind_of(q, kinds, bank)
    if kind == "move" and _LINE.search(q) and not re.search(r"\b(?:share|stock) ?price\b|\bshares?\b|\bstocks?\b", q, re.I):
        kind = "results"
    if not q or kind in ("greeting", "mine"):
        return None
    company = bool({"company", "financials"} & set(kinds))
    if advice_intent(q):
        typ = "advice"
    elif kind == "lookup" or (kind == "howto" and not company):
        typ = OF_KIND[kind]
    elif _SAID.search(q):
        typ = "management"
    elif kind in ("move", "compare", "compare_concept", "valuation"):
        typ = OF_KIND[kind]
    elif _RANK.search(q):
        typ = "ranking"
    elif company and _LATELY.search(q):
        typ = "lately"
    elif company and _CHANGED.search(q):
        typ = "change"
    elif company and _MEASURE.search(q):
        typ = "measure"
    elif kind in OF_KIND:
        typ = OF_KIND[kind]
    else:
        return None
    blocks = ("verdict", "sources") if typ == "figure" else ("verdict", "scope", *BLOCKS[typ], *_CLOSE)
    return {"type": typ, "blocks": blocks, "sides": headings(q, typ)}
