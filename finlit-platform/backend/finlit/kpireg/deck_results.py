"""Task #887 (UPGRADE-PLAN.md L1a, IT, Pharma and Cement; A14): the operating KPIs a company prints in its investor presentation, results
press release or call transcript, read by rules (no model; docs/finlit-ai/NO-API.md).

These industries print their KPIs outside SEBI's results table, each on its own layout: an IT company's attrition, utilisation, headcount,
deal wins and revenue by geography; a drug maker's US and India revenue, R&D spend and ANDA counts; a cement maker's volume, capacity, EBITDA
and realisation per tonne. So the reader looks for two shapes only, and keeps a value only when the shape is unambiguous:

- a **row** under a head of periods: the nearest line above the label that holds period heads only ("Q2 FY26  Q1 FY27  Q2 FY27  YoY",
  "Sep-25  Jun-26  Sep-26"); the row must hold exactly one figure per head; the quarter heads give the periods, the others (YoY, QoQ, H1, 9M,
  FY) are columns read past;
- a **single figure**: a line (or one sentence of it) holding the label and exactly one figure, for the quarter the document reports on
  (`reports_on(filed)`, or the quarter the sentence names; a half year, nine months or year is not a quarter and is dropped). A KPI marked
  `rows_only` (revenue by market or region, where a lone word like "India" says nothing) is taken as a single figure only from a row (the label
  and figures only), never from a sentence.

Every value is converted to the registry's unit explicitly, from the unit printed on its line, its head or the top of its page ("₹ crore",
"US$ bn", "million tonnes", "Rs/t", "%"), with ask/kpis.unit_factor (the model reader's tested table); a value whose unit is not clear is
dropped. It must fall in the KPI's plausible range. A consolidated figure is preferred to a standalone one; two different figures for the same
quarter on the same basis drop both. Each value keeps its page, the line it was copied from (with its label), its period and its basis.
Everything dropped is counted. Lines longer than MAX_LINE are not read, and every pattern here is linear (no nested repeats; a head is checked
piece by piece after splitting on whitespace). Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

from ..ask.kpis import period_of, unit_factor
from .bank_results import _label_of, tokens_pct
from .periods import label_of, other_period

MAX_LINE = 1500                 # characters; a longer "line" is a page the PDF did not break, never a KPI line
HEAD_WORDS = 6                  # words without figures a head of periods may hold besides its periods ("Revenue by market (₹ crore)")
HEAD_LOOKBACK = 30              # lines above a label searched for its head of periods


@dataclass(frozen=True)
class Spec:
    kpi: str
    label: Pattern[str]
    unit: str                               # the registry's unit (ask/kpis.UNITS key)
    lo: float
    hi: float
    skip: Optional[Pattern[str]] = None     # a line the label matches that holds another figure
    context: Optional[Pattern[str]] = None  # words the page must hold (a geography or market split)
    rows_only: bool = False                 # never from a sentence
    implied: str = ""                       # the unit the label itself says ("EBITDA/t" is per tonne), used when nothing else is printed
    cumulative: bool = False                # the measure is a running total ("ANDAs filed" to date): "cumulative" is its own word, not a doubt
    mid_row: bool = False                   # task #938: a table row may put the label in the middle (the quarters' columns before it, the half
    #                                         year's after) or fill only the head's first columns; matched to the head's first columns exactly
    label_basis: bool = False               # task #938: the label's own words ("US generics", "North America") go into the basis
    as_given: bool = False                  # task #938: a count at a point in time; with no period printed on its line it is never a quarter's,
    #                                         but "as given in the document of <its date>" (the coordinator, 27 Dec 2026)
    lead: Optional[Pattern[str]] = None     # when set, the only words allowed before the label (a bullet, a number, "Bank", "Total"): any other
    #                                         word ("Retail GNPA", "Domestic NIM", "AMC subsidiary RoA") is another measure, dropped and counted


MAX_LEAD = 60                               # characters before a label checked against Spec.lead; a longer lead is never the measure itself
# a change column after the figures ("-17 bps", "+25 bps"): a difference, never a level; taken out before the figures are matched to the head
_BPS = re.compile(r"[(+\-–−]?\s?\d[\d,]*(?:\.\d+)?\)?\s*(?:bps|basis\s+points)\b", re.I)


_ENUM = re.compile(r"^\s*\(?(?:\d{1,2}|[a-h]|[ivx]{1,4})[.):]\s+", re.I)   # "1. ", "(a) ", "iii) " opening a line: a list number, not a figure


# a sentence whose figure is not the quarter's own exact level (the live audit of 26 Dec 2026): cumulative or to date, an average or a monthly
# figure, a bound ("over", "above", "more than", "nearly", "approximately"), a multiple ("3.5x"), guidance, or an analyst's question
_CUMULATIVE = re.compile(r"\bcumulative|\bto\s+date\b|\bsince\s+inception\b", re.I)
# a row with no head of periods that is not the quarter's own (the first eye check, 27 Dec 2026, task #938): "YTD Order Intake of ~Rs. 1,200 Cr"
_ROW_DOUBT = re.compile(r"\bytd\b|year[-\s]to[-\s]date|\bto\s+date\b|~|\bover\s+(?:rs|₹|inr|\d)|\babove\b|\bmore\s+than\b|\bnearly\b|\bapprox|"
                        r"\babout\s+(?:rs|₹|\d)|\baround\s+(?:rs|₹|\d)|\bup\s+to\b", re.I)
_VAGUE = re.compile(r"\baverage\b|\bavg\b|\bmonthly\b|\bper\s+month\b|\bover\s+\d|\babove\b|\bmore\s+than\b|"
                    r"\bnearly\b|\bapprox|\babout\s+\d|\baround\s+\d|\bup\s+to\b|~|[<>≥≤]\s*\d|\bcrossed\b|\d\s*x\b|\d\+|\bguid|\banalyst\b|\?|\bcagr\b", re.I)


# a sentence read (the results-filing audit, 27 Dec 2026): a list or note number opening the line ("3. The Production ...", "47 Pearl Cargo
# ...", "2) The market values ...") is never the figure; a duration ("within 9 months") is never the figure; a company's name ("123 Stores,
# Inc.", "... Private Limited") is never a count; a date that is not the quarter's end ("as on March" in a September quarter's filing) is
# another period
_BOUND = re.compile(r"[<>≥≤]\s*\d|\d\s*\+(?![\d(])|\d\s*k\b", re.I)      # ">100k", "1,800+": a bound, never the figure
_LIST_NO = re.compile(r"^\s*\(?\d{1,3}\s*[.)]\s+(?=[A-Z(])")             # "3. The ...", "2) The ...": always a list number
_BARE_NO = re.compile(r"^\s*\d{1,3}\s+(?=[A-Z])")                          # "47 Pearl Cargo ...": one unless the label follows it
_DURATION = re.compile(r"\b\d{1,3}\s+(?:months?|years?|weeks?|days?|hours?)\b", re.I)
_COMPANY = re.compile(r"\b(?:inc|llc|ltd|limited|pvt|private|plc|gmbh|corp)\b\.?", re.I)
_AS_ON = re.compile(r"\bas\s+(?:on|at|of)\s+(?:\d{1,2}(?:st|nd|rd|th)?\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.I)
_MONTH_NO = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def _only_bracketed(text: str, spec: "Spec") -> bool:
    """Whether every figure of a sentence sits inside brackets with words ("Mode wise OFFTAKE (546 Mill Te)"): a note, a total or a change,
    not the quarter's own figure (the results-filing audit, 27 Dec 2026). Pure."""
    plain = _PERIODS.sub(" ", spec.label.sub(" ", text))
    outside = re.sub(r"\([^()]*\)", " ", plain)
    return bool(re.search(r"\(\s*[^()]*\d[^()]*\)", plain)) and not re.search(r"\d", outside)


def _list_number(text: str, spec: "Spec") -> Optional["re.Match[str]"]:
    """A list or note number opening a line ("3. The ...", "47 Pearl Cargo ..."), or None; a bare number the label follows at once is the
    measure's own count ("120 ANDAs ... pending"), not a list number. Pure."""
    m = _LIST_NO.match(text)
    if m:
        return m
    m = _BARE_NO.match(text)
    if m:
        k = spec.label.search(text)
        return None if k and k.start() == m.end() else m
    return None


def _sentence_doubt(text: str, own_q: Optional[date]) -> str:
    """Why a sentence's figure is not the quarter's own (a company's name; another period's date), or "". Pure."""
    if _COMPANY.search(text):
        return "a company's name"
    m = _AS_ON.search(text)
    if m and own_q is not None and _MONTH_NO[m.group(1).lower()[:3]] != own_q.month:
        return "another date"
    return ""


def lead_ok(spec: "Spec", before: str) -> bool:
    """Whether the words before a label leave it the measure itself (Spec.lead); True when the spec sets none. Pure."""
    if spec.lead is None:
        return True
    return len(before) <= MAX_LEAD and spec.lead.fullmatch(before.strip()) is not None


def _p(rx: str) -> Pattern[str]:
    return re.compile(rx, re.I)


# ---------------------------------------------------------------------------------------------------- the three industries' labels
_VERTICAL = _p(r"vertical|industr(?:y|ies)|segment|revenue\s+(?:by|mix|split|share)|% of revenue")
_GEO = _p(r"geograph|region|revenue\s+(?:by|mix|split|share)|by\s+market|% of revenue|revenue\s+%|market\s+mix")
IT_SPECS: Tuple[Spec, ...] = (
    Spec("cc_growth", _p(r"constant\s+currency|\bcc\s+(?:terms|basis|growth|revenue)|\bin\s+cc\b"), "%", -30.0, 40.0,
         skip=_p(r"guidance|outlook|expect|target")),
    Spec("deal_wins", _p(r"total\s+contract\s+value|\btcv\b|deal\s+wins?|order\s+book|bookings"), "usd_mn", 1.0, 60000.0,
         skip=_p(r"guidance|pipeline|outlook|number\s+of|\bcount\b")),
    Spec("headcount", _p(r"total\s+(?:employees|headcount|head\s*count|workforce)|\bheadcount\b|\bhead\s*count\b|employee\s+(?:strength|count|base)"
                         r"|number\s+of\s+employees"), "count", 20.0, 1_500_000.0,
         skip=_p(r"net\s+add|addition|reduction|hired|hiring|fresher|women|female|trainee|attrition|utili[sz]ation")),
    Spec("attrition", _p(r"attrition"), "%", 2.0, 45.0, skip=_p(r"guidance|outlook|target")),
    Spec("utilisation", _p(r"utili[sz]ation"), "%", 50.0, 98.0, skip=_p(r"including\s+trainees|incl\.?\s+trainees|capacity\s+utili")),
    Spec("geo_north_america", _p(r"north\s+america|\bamericas?\b|\bu\.?s\.?a\.?\b|united\s+states"), "%", 0.5, 100.0, context=_GEO, rows_only=True,
         skip=_p(r"latin|south\s+america")),
    Spec("geo_europe", _p(r"\beurope\b|continental\s+europe|\bemea\b"), "%", 0.5, 100.0, context=_GEO, rows_only=True),
    Spec("geo_india", _p(r"\bindia\b"), "%", 0.2, 100.0, context=_GEO, rows_only=True, skip=_p(r"rest\s+of|ex[-\s]india|outside")),
    # A13's ask (23 Dec 2026, M6-11): the BFSI share from the presentation's revenue-by-vertical block, for the companies whose results
    # segments are not verticals (TCS and Infosys: the segment table); never a "Financial Services Software" product line
    Spec("vertical_bfsi", _p(r"\bbfsi\b|banking,?\s+financial\s+services(?:,?\s+(?:and|&amp;|&)\s+insurance)?|financial\s+services(?:\s+(?:and|&amp;|&)\s+insurance)?"),
         "%", 2.0, 80.0, context=_VERTICAL, rows_only=True, skip=_p(r"software|products?|platforms?")),
)

_MARKET = _p(r"revenue|sales|formulations|business|market")
PHARMA_SPECS: Tuple[Spec, ...] = (
    # the US alone (the coordinator, 27 Dec 2026, task #938): a line that also names Canada or North America is neither; North America is na_revenue
    Spec("us_revenue", _p(r"\b(?:us(?!\s*\$)|usa|u\.s\.?|united\s+states)\b(?:\s+(?:formulations?|generics?|business|sales|revenue|market))?"),
         "cr", 1.0, 200_000.0, context=_MARKET, rows_only=True, label_basis=True,
         skip=_p(r"\bfda\b|\bdollar|exchange|growth|grew|\banda|approval|inspection|canada|north\s+america|americas")),
    Spec("na_revenue", _p(r"\bnorth\s+america\b(?:\s+(?:formulations?|generics?|business|sales|revenue|market))?"),
         "cr", 1.0, 200_000.0, context=_MARKET, rows_only=True, label_basis=True,
         skip=_p(r"\bfda\b|\bdollar|exchange|growth|grew|\banda|approval|inspection|excluding|excl\.?\b|latin|south\s+america")),
    Spec("india_revenue", _p(r"\bindia\b(?:\s+(?:formulations?|branded|business|sales|revenue|market))?|domestic\s+(?:formulations?|business|sales)"),
         "cr", 1.0, 200_000.0, context=_MARKET, rows_only=True, skip=_p(r"growth|grew|\bipm\b|rank|market\s+share|rest\s+of|ex[-\s]india")),
    Spec("rnd_pct", _p(r"(?:r\s*&\s*d|research\s+and\s+development|research\s+&\s+development)\s*(?:expenses?|spend|investment|cost)?\s*"
                       r"(?:as\s+(?:a\s+)?)?(?:%|percentage|per\s*cent)\s+(?:of|to)\s+(?:sales|revenue|turnover|income)"), "%", 0.2, 40.0),
    Spec("rnd_spend", _p(r"(?:r\s*&\s*d|research\s+and\s+development|research\s+&\s+development)\s*(?:expenses?|expenditure|spend|investment|cost)"),
         "cr", 0.5, 50_000.0, skip=_p(r"%\s+(?:of|to)|as\s+a\s+%|percentage|capitali[sz]")),
    Spec("anda_pending", _p(r"\bandas?\b[^.\n%]{0,40}?pending|pending\s+(?:us\s*fda\s+|usfda\s+|fda\s+)?approvals?"), "count", 0.0, 3000.0,
         skip=_p(r"approved|received|tentative|nda\b(?!s)"), as_given=True),
    Spec("anda_filed", _p(r"\bandas?\s+(?:filed|filings)|cumulative\s+(?:anda|filings)|anda\s+filings?|total\s+andas?"), "count", 1.0, 3000.0,
         skip=_p(r"pending|approved|approval|during\s+the|this\s+quarter|in\s+the\s+quarter"), cumulative=True, as_given=True),
)

CEMENT_SPECS: Tuple[Spec, ...] = (
    Spec("volume", _p(r"(?:cement\s+)?sales\s+volumes?|(?:total\s+)?volumes?\s+(?:sold|\(\s*m)|despatch(?:es)?|dispatch(?:es)?"), "mt", 0.05, 45.0,
         skip=_p(r"growth|grew|capacity|utili[sz]ation|clinker\s+only")),
    Spec("capacity", _p(r"(?:installed|grinding|cement)\s+capacity"), "mtpa", 0.5, 400.0, skip=_p(r"utili[sz]ation|addition|expansion|under\s+construction"
                                                                                                 r"|planned|upcoming|commissioned\s+during")),
    Spec("ebitda_per_tonne", _p(r"ebitda\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b"), "rs_t", -3000.0, 6000.0, implied="rs/t"),
    # A13's ask (23 Dec 2026, M6-04): the printed total cost per tonne (service.derive_cost works it out only when it is not printed); a
    # component's cost per tonne (power and fuel, freight, raw material, employees, other) is never the total
    Spec("cost_per_tonne", _p(r"(?:total\s+)?(?:operating\s+)?cost\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b"), "rs_t", 2000.0, 9000.0, implied="rs/t",
         skip=_p(r"power|fuel|freight|logistics|raw\s+material|employee|other")),
    Spec("realisation", _p(r"(?:net\s+)?(?:sales\s+)?reali[sz]ations?\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b|\bnsr\b|net\s+sales\s+reali[sz]ation"),
         "rs_t", 1500.0, 15000.0, skip=_p(r"growth|grew"), implied="rs/t"),
)

# ---------------------------------------------------------------------------------------------------- heads of periods
# a range of months ("July-Sept, 26", "Oct-Dec'25", "Apr-Jun 2026"): three months are that quarter; a longer range (a half year, nine months) is a
# column read past (the first live run, 23 Dec 2026: JK Lakshmi's results release)
_RANGE_HEAD = re.compile(r"(jan|apr|jul|oct)[a-z]*\.?\s*[-–]\s*(mar|jun|sept|sep|dec)[a-z]*\.?\s*,?\s*['’]?\s*(20\d{2}|\d{2})(?!\d)", re.I)
_START = {"jan": 1, "apr": 4, "jul": 7, "oct": 10}
_Q_HEAD = re.compile(r"(?:q([1-4])|([1-4])q)\s*['’-]?\s*fy\s*['’-]?\s*(\d{2}(?:\d{2})?)", re.I)
_MY_HEAD = re.compile(r"(mar|jun|sept|sep|dec)[a-z]*\.?\s*['’-]?\s*(20\d{2}|\d{2})(?!\d)", re.I)
_OTHER_HEAD = re.compile(r"(?:h[12]|9m)\s*['’-]?\s*fy\s*['’-]?\s*\d{2}(?:\d{2})?|fy\s*['’-]?\s*\d{2}(?:\d{2})?|"
                         r"(?:y\s*-?\s*o\s*-?\s*y|q\s*-?\s*o\s*-?\s*q|growth|change|chg|var(?:iance)?)(?:\s*\(\s*%\s*\)|\s*%)?|(?<!\S)(?:\(%\)|%)(?!\S)", re.I)
# a bracket or sign only when it is whole: "(%)" or "%", never the "(%" that opens a qualifier ("CASA ratio (% of total deposits)": A13, 23 Dec)
_UNIT_ONLY = re.compile(r"^\(?\s*%\s*\)?$")
_MONTHS = {"mar": 3, "jun": 6, "sep": 9, "sept": 9, "dec": 12}
_FILLER = re.compile(r"[a-z₹$().,/&'’:-]+", re.I)


def _end_of(month: int, year: int) -> date:
    return date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)


def _qend(q: int, fy: int) -> date:
    month, year = {1: (6, fy - 1), 2: (9, fy - 1), 3: (12, fy - 1), 4: (3, fy)}[q]
    return _end_of(month, year)


def reports_on(filed: date) -> date:
    """The quarter a document of that day reports on: the last quarter ended before it (as kpireg/service.reports_on). Pure."""
    d = filed - timedelta(days=1)
    for m, day in ((12, 31), (9, 30), (6, 30), (3, 31)):
        if date(d.year, m, day) <= d:
            return date(d.year, m, day)
    return date(d.year - 1, 12, 31)


def _blank(text: str, m: "re.Match[str]") -> str:
    return text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]


def head_columns(line: str) -> Optional[List[Optional[date]]]:
    """A head of periods: the line's columns, in order, each a quarter end (a quarter head: "Q2 FY27", "2QFY27", "Q2'FY27", "Sep-26",
    "Sept'26", "Sep 2026") or None (a head read past: "YoY", "QoQ %", "H1 FY27", "9M FY27", "FY26", "Growth", "%"). None when the line is not
    a head: it must hold at least one quarter head and nothing else but at most four words without digits ("Particulars", "(₹ crore)").
    Checked piece by piece after splitting on whitespace, so the time is linear in the line's length. Pure: tested."""
    if not line or len(line) > MAX_LINE:
        return None
    cols: List[Tuple[int, Optional[date]]] = []
    rest = line
    for m in list(_RANGE_HEAD.finditer(rest)):
        start, end = _START[m.group(1).lower()], _MONTHS[m.group(2).lower()]
        y = int(m.group(3)) if len(m.group(3)) == 4 else 2000 + int(m.group(3))
        cols.append((m.start(), _end_of(end, y) if (end - start) % 12 == 2 else None))
        rest = _blank(rest, m)
    for m in list(_Q_HEAD.finditer(rest)):
        cols.append((m.start(), _qend(int(m.group(1) or m.group(2)), int(m.group(3)[-2:]) + 2000)))
        rest = _blank(rest, m)
    for m in list(_MY_HEAD.finditer(rest)):
        y = int(m.group(2)) if len(m.group(2)) == 4 else 2000 + int(m.group(2))
        cols.append((m.start(), _end_of(_MONTHS[m.group(1).lower()], y)))
        rest = _blank(rest, m)
    if not any(d is not None for _, d in cols):
        return None
    first = min(p for p, _ in cols)
    for m in list(_OTHER_HEAD.finditer(rest)):
        if m.start() < first and _UNIT_ONLY.match(m.group(0)):
            rest = _blank(rest, m)      # a unit before the periods ("Particulars (%) Q2FY26 ..."): not a column (A13, 23 Dec)
            continue
        cols.append((m.start(), None))
        rest = _blank(rest, m)
    words = 0
    for piece in rest.split():
        if re.search(r"\d", piece):
            return None                      # a figure: a row, not a head
        words += 1
    if words > HEAD_WORDS:
        return None
    return [d for _, d in sorted(cols, key=lambda t: t[0])]


# ---------------------------------------------------------------------------------------------------- units
_UNIT_WORDS = re.compile(
    r"\b(?:mw|gw|mu|bu|msf|mt|kt)\b|million\s+units|lakh\s+units|'?000\s+units|(?:mn|million|lakh)\s+sq\.?\s*ft|\bsq\.?\s*ft\b|\bunits\b|"
    r"\bnos\b\.?|\btimes\b|(?<=\()x(?=\))|"   # A13 (Autos and the ten industries): power, metals, realty, autos, capital goods
    r"\bmmt\b|\blmt\b|\bbcm\b|\bmmscmd\b|\bmmscm(?:/d(?:ay)?)?\b|(?:us\$|usd|\$)\s*(?:/|per)\s*(?:bbl|barrels?|bl)\b|"   # A13: oil, gas, ports
    r"(?:₹|rs\.?|inr|us\$|usd|\$)?\s*(?:lakh\s+crore|lakh\s+cr|crores?|cr\b|lakhs?|lacs?\b|mn\b|million|bn\b|billion)(?:\s+tonnes?|\s+tons?|\s+t\b)?"
    r"(?:\s+per\s+annum)?|mtpa|mnt\b|mn\s*t\b|lakh\s+tonnes?|'?000\s+tonnes|thousand\s+tonnes|(?:rs\.?|inr|₹)\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b|"
    r"per\s+tonne|bps|basis\s+points|%|per\s*cent|(?:₹|\brs\b\.?|\binr\b)", re.I)   # a lone rupee sign last: "Rs crore" stays one unit


_LAC = re.compile(r"\blacs?\b(?=\s+(?:tonnes?|tons?|t)\b)", re.I)     # "Lac Tonnes": lakh tonnes


def _unit_candidates(text: str) -> List[str]:
    """The unit phrases written in a piece of text, figures taken out first ("US$ 8.6 bn" -> "us$ bn"). Pure."""
    plain = re.sub(r"\(?-?\d[\d,]*(?:\.\d+)?\)?", " ", _LAC.sub("lakh", text or ""))
    plain = re.sub(r"\s+", " ", plain)
    return [m.group(0).strip() for m in _UNIT_WORDS.finditer(plain) if m.group(0).strip()]


def _factor(spec: Spec, line_units: Sequence[str], head_units: Sequence[str], pct: bool) -> Tuple[Optional[float], str]:
    """The factor from the unit printed to the KPI's unit, or (None, why). The line's own unit first, then the head's or the page top's; a
    figure printed with "%" is a %. Pure."""
    if spec.unit == "%":
        if pct or any(u in ("%", "per cent", "percent") or "%" in u for u in list(line_units) + list(head_units)):
            return 1.0, ""
        if any(unit_factor("%", u) is not None for u in line_units):
            return unit_factor("%", next(u for u in line_units if unit_factor("%", u) is not None)), ""
        return None, "unit not clear"
    if pct:
        return None, "unit not clear"                  # a share or a growth figure where an amount is wanted
    for group in ((line_units,) if spec.unit == "count" else (line_units, head_units)):   # a count takes no unit from the page
        hits = [f for f in (unit_factor(spec.unit, u) for u in group if "%" not in u) if f is not None]
        if hits:
            return (hits[0], "") if len(set(hits)) == 1 else (None, "unit not clear")
        if [u for u in group if "%" not in u]:
            return None, "unit not clear"             # a unit is printed and it is not one this KPI takes (US$ for a ₹ amount)
    if spec.implied:
        return float(unit_factor(spec.unit, spec.implied) or 1.0), ""
    if spec.unit == "count":
        return 1.0, ""
    return None, "unit not clear"


# ---------------------------------------------------------------------------------------------------- the reader
def _basis(page: str) -> str:
    top = (page or "")[:800].lower()
    if "consolidated" in top:
        return "consolidated"
    if "standalone" in top:
        return "standalone"
    return ""


_BASIS_WORDS = re.compile(r"voluntary|last\s+twelve\s+months|\bltm\b|annuali[sz]ed|quarterly|excluding\s+trainees|excl\.?\s+trainees|"
                          r"q\s*-?\s*o\s*-?\s*q|sequential|y\s*-?\s*o\s*-?\s*y|year[-\s]on[-\s]year|cumulative|including\s+clinker", re.I)


_TABLE_GROSS = re.compile(r"\bgross\s+(?:sales|revenues?|turnover)\b", re.I)
_TABLE_NET = re.compile(r"\bnet\s+(?:sales|revenues?|turnover)\b", re.I)
TABLE_LOOKAHEAD = 15


def _table_basis(lines: Sequence[str], i: int, head_line: str) -> str:
    """Task #938 (the coordinator): an amount row's table says gross or net in its head or its total line ("Gross Sales 1,61,000 ..."), read
    from the table itself, never by company: the lines after the row up to the next head of periods. "" when it says neither. Pure."""
    block = [head_line]
    for ln in lines[i + 1:i + 1 + TABLE_LOOKAHEAD]:
        if head_columns(ln):
            break
        block.append(ln)
    text = " ".join(block)
    gross, net = bool(_TABLE_GROSS.search(text)), bool(_TABLE_NET.search(text))
    return "gross sales" if gross and not net else "net sales" if net and not gross else ""


def _basis_words(line: str) -> str:
    seen: List[str] = []
    for m in _BASIS_WORDS.finditer(line):
        w = re.sub(r"\s+", " ", m.group(0).lower())
        w = {"ltm": "last twelve months", "sequential": "qoq", "year-on-year": "yoy", "year on year": "yoy"}.get(w, w)
        w = re.sub(r"[\s-]", "", w) if w.replace(" ", "").replace("-", "") in ("qoq", "yoy") else w
        if w not in seen:
            seen.append(w)
    return ", ".join(seen)


_PERIODS = re.compile(_RANGE_HEAD.pattern + "|" + _Q_HEAD.pattern + "|" + _OTHER_HEAD.pattern + r"|" + _MY_HEAD.pattern + r"|\b20\d{2}\b|\b\d{1,2}(?:st|nd|rd|th)?\s+"
                      r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", re.I)


_QUALIFIER = re.compile(r"\([^()\d]{0,60}\)")      # "(LTM)", "(excluding trainees)", "(₹ crore)": words in brackets without a figure


_THOUSAND = re.compile(r"(?<![\w,.])['’]?000(?=\s+(?:tonnes?|tons?|t|units?|nos)\b)", re.I)   # "('000 tonnes)": a unit, never a figure


_SPLIT_DECIMAL = re.compile(r"(?<=\d) \.(?=\d)")    # "61 .69": a decimal the PDF's text split (the first live run, 23 Dec 2026)


def _lines(page: str) -> List[str]:
    return [ln for ln in (_SPLIT_DECIMAL.sub(".", _THOUSAND.sub("thousand", re.sub(r"[ \t]+", " ", x))).strip() for x in (page or "").splitlines())
            if ln]


def _sentences(line: str) -> List[str]:
    return [s for s in re.split(r"(?<=[a-z%)])\.\s+|;\s+", line) if s.strip()]


def read_deck(pages: Sequence[Any], filed: Optional[date], specs: Sequence[Spec]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The KPIs of one presentation, press release or call transcript: (values, checks). Each value: kpi, period, period_end, value, unit,
    basis, page, quote. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    own_q = reports_on(filed) if filed else None
    got: Dict[Tuple[str, date], Dict[str, Any]] = {}
    clash: set = set()

    def keep(spec: Spec, end: date, value: float, n: int, line: str, basis: str, period: Optional[str] = None) -> None:
        if filed and end > filed:
            drop(f"{spec.kpi}: a period after the document")
            return
        if not (spec.lo <= value <= spec.hi):
            drop(f"{spec.kpi}: outside the plausible range")
            return
        words = _basis_words(line)
        full = "; ".join(x for x in (basis, words) if x)
        row = {"kpi": spec.kpi, "period": period or _label_of(end), "period_end": end, "value": round(value, 4), "unit": spec.unit, "page": n,
               "quote": line[:300], "basis": full}
        cur = got.get((spec.kpi, end))
        if cur is None:
            got[(spec.kpi, end)] = row
        elif cur["basis"].startswith("consolidated") == basis.startswith("consolidated"):
            if abs(cur["value"] - row["value"]) > 1e-9:
                clash.add((spec.kpi, end))
        elif basis.startswith("consolidated"):
            got[(spec.kpi, end)] = row

    for n, page in enumerate((str(p or "") for p in pages), 1):
        lines = _lines(page)
        if not lines:
            continue
        basis = _basis(page)
        top_units = _unit_candidates(page[:400])
        for i, ln in enumerate(lines):
            if len(ln) > MAX_LINE:
                drop("line too long")
                continue
            for spec in specs:
                m = spec.label.search(ln)
                if not m or (spec.skip and spec.skip.search(ln)):
                    continue
                lab = re.sub(r"\s+", " ", m.group(0).strip().lower()) if spec.label_basis else ""
                bas = "; ".join(x for x in (basis, lab) if x)
                if spec.context and not spec.context.search(page):
                    drop(f"{spec.kpi}: no {('market' if spec.unit == 'cr' else 'geography')} heading on the page")
                    break
                head, head_line, head_at = None, "", i
                for j in range(i - 1, max(-1, i - 1 - HEAD_LOOKBACK), -1):
                    head = head_columns(lines[j])
                    if head:
                        head_line, head_at = lines[j], j
                        break
                # another period named in the figure's label, its head (its columns taken out: they are read past) or the table's title
                titled = " ".join([label_of(ln), _PERIODS.sub(" ", head_line)] + (lines[max(0, head_at - 2):head_at] if head_line else []))
                if (why := other_period(titled, spec.kpi)):
                    drop(f"{spec.kpi}: another period ({why})")
                    continue
                bas_t = "; ".join(x for x in (basis, _table_basis(lines, i, head_line) if (head and spec.unit == "cr") else "", lab) if x)
                if not lead_ok(spec, ln[:m.start()]) and not any(lead_ok(spec, x[:k.start()]) for x in _sentences(ln)
                                                                    for k in [spec.label.search(x)] if k):
                    drop(f"{spec.kpi}: other words before the label")
                    continue
                bps = bool(_BPS.search(ln[m.end():]))
                after = _BPS.sub(" ", ln[m.end():])
                row_vals = tokens_pct(_PERIODS.sub(" ", after))
                # a row: no figure before its label, and after it figures only (with units, and qualifiers in brackets such as "(LTM)")
                row_form = (bool(row_vals) and not re.search(r"\d", _ENUM.sub("", ln[:m.start()], count=1))
                            and not re.search(r"[a-z]{3,}", _UNIT_WORDS.sub(" ", _QUALIFIER.sub(" ", _PERIODS.sub(" ", after))), re.I))
                line_units = _unit_candidates(ln[:m.start()] + " " + after)
                head_units = _unit_candidates(head_line) + top_units
                doubt_txt = spec.label.sub(" ", ln)
                if spec.cumulative:
                    doubt_txt = _CUMULATIVE.sub(" ", doubt_txt)
                if row_form and _ROW_DOUBT.search(doubt_txt):
                    drop(f"{spec.kpi}: not the quarter's own figure")
                    break
                if row_form and _BOUND.search(after):
                    drop(f"{spec.kpi}: a bound, not a figure")
                    break
                if spec.mid_row and head:
                    before_txt = _ENUM.sub("", ln[:m.start()], count=1)
                    pre_vals = tokens_pct(_PERIODS.sub(" ", before_txt))
                    mid = bool(pre_vals) and not re.search(r"[a-z]{3,}", _UNIT_WORDS.sub(" ", before_txt), re.I)
                    short = row_form and len(row_vals) < len(head)
                    if mid or short:
                        vals_ = pre_vals if mid else row_vals
                        cols = head[:len(vals_)]
                        # exactly lined up: an amount on a quarter's column, a "%" (the change) on an empty one, and at least one quarter
                        if len(cols) != len(vals_) or not any(d is not None for d in cols) or any(
                                (d is None) != bool(pct) for d, (_v, pct) in zip(cols, vals_)):
                            drop(f"{spec.kpi}: the row does not line up with its head")
                            break
                        for end, (v, pct) in zip(cols, vals_):
                            if end is None or v is None:
                                continue
                            f, why = _factor(spec, line_units, head_units, pct)
                            if f is None:
                                drop(f"{spec.kpi}: {why}")
                                continue
                            keep(spec, end, v * f, n, ln, bas_t)
                        break
                if head and row_form:
                    quarters = [d for d in head if d is not None]
                    if len(row_vals) == len(quarters) != len(head) and all(d is None for d in head[len(quarters):]):
                        head = quarters             # the heads read past (YoY, QoQ) all after the quarters and left empty on this row
                    if len(row_vals) != len(head):
                        drop(f"{spec.kpi}: {len(row_vals)} figures for {len(head)} columns")
                        break
                    for end, (v, pct) in zip(head, row_vals):
                        if end is None or v is None:
                            continue
                        f, why = _factor(spec, line_units, head_units, pct)
                        if f is None:
                            drop(f"{spec.kpi}: {why}")
                            continue
                        keep(spec, end, v * f, n, ln, bas_t)
                    break
                # no head of periods: one figure, for the quarter the line names or the document reports on
                if spec.rows_only and not row_form:
                    drop(f"{spec.kpi}: not a row")
                    break
                text = ln if row_form else next((s for s in _sentences(ln) if (k := spec.label.search(s)) and lead_ok(spec, s[:k.start()])), ln)
                rest = spec.label.sub(" ", text)          # the label's own words ("Average ticket price", "Cumulative ANDAs") are the measure
                whole = spec.label.sub(" ", ln)          # the whole line: a sentence split on ";" must not hide its "CAGR" or "average"
                if not row_form and (_VAGUE.search(rest) or _VAGUE.search(whole) or (not spec.cumulative and _CUMULATIVE.search(rest))):
                    drop(f"{spec.kpi}: not the quarter's own figure")
                    break
                if bps and not row_form:
                    drop(f"{spec.kpi}: a change in bps, not a level")
                    break
                if not row_form and (doubt := _sentence_doubt(text, own_q)):
                    drop(f"{spec.kpi}: {doubt}")
                    break
                lead = _list_number(text, spec)
                body = text[lead.end():] if lead else text
                vals = row_vals if row_form else tokens_pct(_PERIODS.sub(" ", _DURATION.sub(" ", spec.label.sub(" ", body))))
                vals = [x for x in vals if x[0] is not None]
                if not row_form and vals and _only_bracketed(text, spec):
                    drop(f"{spec.kpi}: a figure in brackets")
                    break
                if len(vals) != 1:
                    drop(f"{spec.kpi}: {len(vals)} figures in the line")
                    break
                said = period_of(text)
                if said and not re.match(r"Q[1-4] FY\d{2}$", said[0]):
                    drop(f"{spec.kpi}: not a quarter")
                    break
                as_of = None
                if spec.as_given and not said:          # a count at a point in time with no date of its own: the document's date, never a quarter
                    if not filed:
                        drop(f"{spec.kpi}: no date")
                        break
                    end, as_of = filed, f"as given in the document of {filed.day} {filed.strftime('%b')} {filed.year}"
                else:
                    end = said[1] if said else own_q
                if end is None:
                    drop(f"{spec.kpi}: no period")
                    break
                v, pct = vals[0]
                f, why = _factor(spec, _unit_candidates(text), head_units, pct)
                if f is None:
                    drop(f"{spec.kpi}: {why}")
                    break
                keep(spec, end, v * f, n, ln, bas, as_of)
                break
    for k in clash:
        got.pop(k, None)
        drop(f"{k[0]}: two different figures for one quarter")
    return sorted(got.values(), key=lambda r: (r["kpi"], r["period_end"])), checks


def labels(specs: Sequence[Spec]) -> Tuple[Tuple[str, Pattern[str], float, float], ...]:
    """The specs in the rule readers' label shape (kpi, pattern, low, high), for /api/kpi-registry/readers/sample."""
    return tuple((s.kpi, s.label, s.lo, s.hi) for s in specs)


IT_READER, PHARMA_READER, CEMENT_READER = "it-deck-3", "pharma-deck-4", "cement-deck-2"   # 4 (27 Dec, #938): us_revenue the US alone, na_revenue apart, the label's words in the basis; 3 (26 Dec): a vague sentence or a bps change never kept (their v2 held withdrawn figures)
#   # v2 (23 Dec): vertical_bfsi, cost_per_tonne; a unit before the periods is not a column
IT_LABELS, PHARMA_LABELS, CEMENT_LABELS = labels(IT_SPECS), labels(PHARMA_SPECS), labels(CEMENT_SPECS)


def read_it(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    return read_deck(pages, filed, IT_SPECS)


def read_pharma(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    return read_deck(pages, filed, PHARMA_SPECS)


def read_cement(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    return read_deck(pages, filed, CEMENT_SPECS)
