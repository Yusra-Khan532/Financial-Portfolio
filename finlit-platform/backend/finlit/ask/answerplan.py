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
    "overview": ("points", "keyfigures", "table", "chart", "twosides", "watch"),
    "change": ("table", "chart", "points", "twosides"),
    "comparison": ("table", "chart", "points", "quote", "howtoread", "watch"),
    "valuation": ("table", "chart", "points", "howtoread"),
    "sector": ("definition", "table", "points", "twosides", "watch"),
    "concept": ("definition", "table", "quote", "howtoread"),
    "move": ("keyfigures", "chart", "timeline", "points", "nothold"),
    "lately": ("timeline", "table", "twosides", "watch"),
    "ranking": ("table", "points"),
    "measure": ("table", "chart", "quote", "points"),
    "management": ("quote", "table", "points"),
    "fund": ("keyfigures", "table", "points"),               # one mutual fund, two compared, or who holds a share: its own builder makes it
    "advice": ("twosides", "table", "points", "watch"),
    "howto": ("points",),
    "report": ("points", "watch"),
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


# a wrong kind of answer is worse than a plain one: each kind is given only to a question that asks for it
_EARNS = re.compile(r"\bhow (?:do|does) (?:an? )?[\w &-]{2,40}\b(?:company|companies|banks?|insurers?|business(?:es)?|makers?) (?:make|earn) money\b", re.I)
_SEGMENT = re.compile(r"\b(?:business|segment|division|arm|unit)\b", re.I)          # "Sun Pharma's US business": one part of a company
_CONCEPT = re.compile(r"\bdifference between\b|\bwhat (?:is|are|does|do) (?:an? |the meaning of )|\bmeaning of\b|\bwhat do(?:es)? .{1,80}\b(?:mean|tell|say about|signal)\b|"
                      r"\bhow (?:is|are) .{1,60}\b(?:calculated|worked out)\b", re.I)
_DEFINE = re.compile(r"^(?:what(?:'s| is| are)|explain|define) (?!happening|the )(?!.*\brisks?\b)[\w/&' -]{2,60}\??$", re.I)
_SECTOR = re.compile(r"\b(?:explain|tell me about|overview of|describe|understand|what drives|how is)\b.{0,80}\b(?:sector|industry)\b", re.I)
_GROUP_MOVED = re.compile(r"\bwhy (?:have|has|did|are|is) .{1,80}\bmov(?:ed|ing|e)\b", re.I)
_WHICH = re.compile(r"\bwhich (?:[\w-]+ ){0,3}(?:companies|stocks|banks|funds|firms)\b.*\b(?:most|least|highest|lowest|largest|biggest|fastest|best|worst)\b", re.I)
_NO_MEASURE = re.compile(r"\b(?:exposed|affected|benefit\w*|hit)\b", re.I)
_ABOUT = re.compile(r"\b(?:tell me (?:more )?about|overview|what does .{1,60} do\b|how (?:is|are) .{1,60}\b(?:doing|performing|placed)|analy[sz]e|analysis|explain|describe|introduce|"
                    r"good company|fundamentals?|review|who (?:is|are)|ke baare)\b", re.I)
_LINE_ASKED = re.compile(r"\b(?:asset quality|order ?book|(?:profit|operating|net|gross) margins?|debt|roe|roce|gross npa|net npa|nim|casa|market share)\b", re.I)
_THAT = re.compile(r"\b(?:explain|simplify|say|tell me) (?:that|this|it)\b(?! company| stock| share| business)", re.I)      # about the last answer, not a kind of its own
_I_HOLD = re.compile(r"\bi (?:hold|own)\b|\bam i missing\b|\bmore diversified\b", re.I)


REPORTED = re.compile(r"\border ?(?:book|backlog|inflow|intake)s?\b|\b(?:US|USA|America\w*|United States|exports?|overseas|abroad|capacity|expansion|market share|guidance|outlook|asset quality|bad loans?|npas?|credit costs?)\b", re.I)


def earns(question: str) -> bool:
    """A question about how a kind of company earns its money."""
    return bool(_EARNS.search(question or ""))


_MARGIN = re.compile(r"\bmargins?\b|\bprofitability\b", re.I)
_NET = re.compile(r"\bnet (?:profit )?margins?\b", re.I)
_DEBT = re.compile(r"\b(?:debt|borrowings?|leverage|indebted)\b", re.I)
_MORE = re.compile(r"\b(?:growth|grow\w*|valu\w+|p/?e|price|results?|strengths?|risks?|dividends?|sales|revenue|returns?|roe|roce|cash|interest margin|nim|business(?:es)?|segments?|"
                   r"well|guid\w+|manage\w*|quarter|q[1-4]|and (?:debt|profit)|should i|worth|sector|industry|gross margins?|ebitda|free)\b", re.I)
_ASIDE = re.compile(r"\s*\(about [^)]*\)\s*$")


def measure_asked(question: str) -> Optional[str]:
    """"margin", "net margin" or "debt" when the question is about that one measure and nothing else, or None."""
    q = _ASIDE.sub("", " ".join((question or "").split()))
    margin, debt = bool(_MARGIN.search(q)), bool(_DEBT.search(q))
    if margin == debt or _MORE.search(q) or re.search(r"\bwhy did\b.*\b(?:fall|fell|drop\w*|rise|rose|improve\w*|shrink|slip\w*|jump\w*)\b", q, re.I):        # one quarter's move is about its results
        return None
    return "debt" if debt else "net margin" if _NET.search(q) else "margin"


# what analysts expect (FinLit holds none of it) and option prices (held in the option chain, which no document reads): a results document beside
# such a question answers another one
_NOT_HELD = re.compile(r"\b(?:implied volatility|put-?call|open interest|options? (?:chain|pric\w+|market|premiums?)|consensus|(?:beat|miss(?:ed)?|met) (?:or (?:beat|miss) )?(?:the )?(?:estimates?|expectations?|street)|"
                       r"earnings (?:surprises?|estimates?)|(?:eps|analysts?'?|earnings|revenue) estimates?|estimate revisions?|target prices?|price targets?|analysts?)\b", re.I)


# what a lender's margin is made of, and what cement or steel makers earn and spend on a tonne: no document sets these out, and a page of other figures is no answer
_MADE_OF = re.compile(r"\b(?:margins?|nim) bridge\b|\bbridge\b.{0,30}\bmargins?\b|\byields? on (?:advances|loans|assets)\b|\bcost of (?:funds|deposits)\b", re.I)
_A_TONNE = re.compile(r"\b(?:per|a) (?:metric )?ton(?:ne)?s?\b|\breali[sz]ations?\b", re.I)


def not_held(question: str, named: int = 1) -> bool:
    """A question on what FinLit does not hold about a company: it keeps its plain answer, which says so."""
    if _MADE_OF.search(question or "") or (named > 1 and _A_TONNE.search(question or "")):
        return True
    return bool(_NOT_HELD.search(question or "")) and not advice_intent(question or "")


def elsewhere(question: str) -> bool:
    """The member's own holdings, or something said earlier in the chat: no company's document answers it."""
    q = " ".join((question or "").split())
    return bool(_I_HOLD.search(q) or _THAT.search(q) or blueprints.kind_of(q, ["company"], False) in ("greeting", "mine"))


# what a market does, with a company's or an exchange's name in the sentence: that company's own margin would answer another question
_MARKET = re.compile(r"\b(?:futures|options?|contracts?)\b.{0,20}\bon (?:the )?(?:MCX|NSE|BSE|NCDEX)\b|\b(?:feed|feeds|flow|flows|pass|passes) (?:through|on) to\b", re.I)


def plan(question: str, kinds: Sequence[str] = (), bank: bool = False, named: int = 0) -> Optional[Dict[str, Any]]:
    """{type, blocks, sides} for a question, or None when no kind fits it: it then keeps its plain answer. `kinds` holds "company" when one is
    named or is the page's; `named` is how many the question names. A one-figure question keeps its one line."""
    q = " ".join((question or "").split())
    if _MARKET.search(q):
        return None
    kind = blueprints.kind_of(q, kinds, bank)
    if kind == "move" and _LINE.search(q) and not re.search(r"\b(?:share|stock) ?price\b|\bshares?\b|\bstocks?\b", q, re.I):
        kind = "results"
    if not q or kind in ("greeting", "mine"):
        return None
    company = bool({"company", "financials"} & set(kinds))
    typ: Optional[str] = None
    if advice_intent(q):
        typ = "advice"
    elif _I_HOLD.search(q) or _THAT.search(q):
        return None
    elif (_EARNS.search(q) and not named) or (_CONCEPT.search(q) and named < 2) or (not company and _DEFINE.search(q) and not _SECTOR.search(q)):
        typ = "concept"
    elif _SAID.search(q):
        typ = "management"
    elif _SECTOR.search(q):
        typ = "sector"
    elif kind == "lookup" or (kind == "howto" and not company):
        typ = OF_KIND[kind]
    elif kind == "move" or _GROUP_MOVED.search(q):
        typ = "move"
    elif kind == "compare_concept":
        typ = "comparison" if named else "concept"
    elif kind in ("compare", "valuation"):
        typ = OF_KIND[kind]
    elif _RANK.search(q) or _WHICH.search(q):
        typ = None if _NO_MEASURE.search(q) else "ranking"
    elif not company:
        typ = None
    elif _LATELY.search(q):
        typ = "lately"
    elif re.search(r"\bmarket share\b", q, re.I) and named < 2:
        typ = "report"                                     # "what is its market share, and how has it changed": the share, not five years of accounts
    elif _CHANGED.search(q):
        typ = "change"
    elif kind in ("results", "bank_results"):
        typ = "results"
    elif _MEASURE.search(q) or _LINE_ASKED.search(q):
        typ = "measure"
    elif re.search(r"\bhow (?:did|does|is|has) .{2,40}(?:'s|s') .{2,30}", q, re.I) and _SEGMENT.search(q):
        typ = "measure"
    elif _RISKS.search(q) or _ABOUT.search(q) or len(q.split()) <= 3:
        typ = "overview"
    # a question on one measure of the companies named ("why is its margin so low", "Dixon against Amber on margin") gets that measure's answer
    if company and typ in (None, "results", "comparison", "change", "measure") and measure_asked(q):
        typ = "measure"
    # one part of a company that FinLit's own reports speak of: its order book, its US business, its market share
    if company and typ in (None, "measure") and not measure_asked(q) and REPORTED.search(q):
        typ = "report"
    if typ is None:
        return None
    blocks = ("verdict", "sources") if typ == "figure" else ("verdict", "scope", *BLOCKS[typ], *_CLOSE)
    return {"type": typ, "blocks": blocks, "sides": headings(q, typ)}
