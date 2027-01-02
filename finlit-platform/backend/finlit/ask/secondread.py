"""Task #961, fix 2: FinLit AI must not deny a figure that is printed.

What happened (reproduced on the filings FinLit keeps): HDFC Bank's "investor presentation" of 17 October 2026 is a one-page letter that points to
the bank's own site. The KPI registry looks for a net interest margin in the presentation only, found none in the letter, and the answer said "Not
printed in the investor presentation". The margin was on page 19 of the results filing of the same day, which the registry does not read for it:
"Net interest margin was at 3.16% on total assets, and 3.32% based on interest earning assets."

So, before an answer says a figure is missing, the kept documents of that quarter are searched a second time, every page, by every name the
documents use for the measure (`names`), in running text and in tables. There are two endings only:

  found      the figure, its unit, period, basis, the document, its date and a link that opens the page;
  not found  `NOT_FOUND`, then the documents that were read, each with its link.

"Not printed", "not disclosed", "not mentioned" and "the company does not report" are claims about a document FinLit may simply have misread, so no
answer makes them (`settle` takes them out of a written answer). Two documents that print different figures for one quarter are both shown, with
their dates. Everything here but `documents` is pure: no model, no network (tests/test_secondread_961.py, on 30 questions checked by hand).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Mapping, Optional, Pattern, Sequence, Tuple


def no_ltd(name: str) -> str:
    """A company's name without Ltd or Limited at its end. By words, not by a pattern: a pattern ending in "$" runs slow on a name of many blanks."""
    w = name.split()
    return " ".join(w[:-1] if len(w) > 1 and w[-1].lower().rstrip(".") in ("ltd", "limited") else w)


NOT_FOUND = "I could not find this in the documents I read."
KINDS = ("Results filing", "Investor presentation", "Investor day", "Call transcript")
RANK = {k: i for i, k in enumerate(KINDS)}
SEASON_DAYS = 100            # a quarter's documents are filed within this many days of the newest one
MAX_DOCS = 6
QUOTE = 300
MOST_NUMBERS = 14            # more figures than this in one "sentence" is a table's text run together


@dataclass(frozen=True)
class Measure:
    id: str
    name: str                # as the answer says it
    unit: str                # "%", "money", "x", "count"
    names: str               # every name a document (or a member) uses for it
    skip: str = ""           # words right before the name that make it another measure


# The registry's KPIs keep their own words (ask/kpicards.WORDS); these are the further names documents print them under.
MORE_NAMES: Dict[str, str] = {
    "nim": r"core nims?|core net interest margins?|(?:net interest )?margins? on (?:average )?(?:total|interest[- ]earning) assets",
    "casa": r"casa deposits? compris\w+|share of casa(?: deposits)?",
    "gnpa": r"gross non[- ]performing assets?|gross npa ratio|gnpas",
    "nnpa": r"net non[- ]performing assets?|net npa ratio|nnpas",
    "pcr": r"provision coverage ratio|coverage ratio",
    "credit_cost": r"(?:total )?credit cost ratio",
    "car": r"(?:total )?capital adequacy ratio|total car|crar",
}
BANK_NAMES = {"casa": "CASA ratio", "nim": "Net interest margin", "gnpa": "Gross NPA", "nnpa": "Net NPA", "pcr": "Provision coverage ratio",
              "credit_cost": "Credit cost", "car": "Capital adequacy ratio", "cet1": "CET1 ratio", "roa": "Return on assets", "roe": "Return on equity"}
OTHERS: Tuple[Measure, ...] = (
    Measure("cost_income", "Cost-to-income ratio", "%", r"cost[- ]to[- ]income(?: ratio)?|cost[- ]income ratio"),
    Measure("ebitda_margin", "EBITDA margin", "%", r"ebitda margins?|ebidta margins?|operating ebitda margins?"),
    Measure("ebit_margin", "Operating (EBIT) margin", "%", r"ebit margins?|operating margins?"),
    Measure("gross_margin", "Gross margin", "%", r"gross margins?"),
    Measure("net_margin", "Net margin", "%", r"net (?:profit )?margins?|pat margins?"),
    Measure("order_book", "Order book", "money", r"order[- ]?books?|unexecuted orders?|order backlog"),
    Measure("order_inflow", "Order inflow", "money", r"order inflows?|orders? received|new orders?"),
    Measure("capex", "Capital expenditure", "money", r"capex|capital expenditure"),
    Measure("net_debt", "Net debt", "money", r"net debt"),
    Measure("free_cash", "Free cash flow", "money", r"free cash flows?|fcf"),
    Measure("attrition", "Attrition", "%", r"(?:voluntary )?attrition(?: rate)?"),
    Measure("utilisation", "Utilisation", "%", r"utili[sz]ation(?: rate)?"),
    Measure("deal_wins", "Large deal wins", "money", r"large deal (?:wins?|tcv|bookings?)|deal wins?|tcv of (?:large )?deal wins|total contract value|tcv"),
    Measure("rnd", "R&D spending", "money", r"r ?& ?d (?:investments?|spends?|expenses?|expenditure)|research (?:and|&) development (?:investments?|expenses?)"),
    Measure("volume_growth", "Volume growth", "%", r"(?:underlying )?volume growth"),
    Measure("aum", "Assets under management", "money", r"assets under management|aum"),
    Measure("tax_rate", "Effective tax rate", "%", r"effective tax rate|etr"),
    Measure("headcount", "Employees", "count", r"(?:total )?(?:headcount|employees|workforce)(?: strength)?"),
)

_AHEAD = re.compile(r"\b(?:guidance|guid(?:ed|ing)|outlook|target\w*|expect\w*|aspir\w*|aim\w*|going forward|medium[- ]term|by fy|would|could|should)\b", re.I)
_CHANGE = re.compile(r"\b(?:addition\w*|grew|grow\w*|growth|up by|down by|increas\w* (?:by|of)|decreas\w* (?:by|of)|declin\w* (?:by|of)|improv\w* by|expan\w* (?:by|of)|"
                     r"contract\w* (?:by|of)|fell by|rose by|higher by|lower by|impact\w*|change)\b", re.I)
_BEFORE = re.compile(r"\b(?:domestic|retail|industry|peer|average|avg|incremental|overseas|international|segment|corporate|agri\w*|msme|subsidiary|"
                     r"excluding|ex|adjusted|tier\W*(?:1|i))\W*$", re.I)
_WENT_TO = re.compile(r"\s*(?:\([^()]{0,40}\)\s*)?(?:has\s+|have\s+)?(?:grew|rose|increased|improved|expanded|declined|fell|decreased|reduced|moderated|dropped|was up|was down|up|down)"
                      r"(?:\s+(?:by|yoy|qoq|y-o-y|sequentially|further))*\s+(?:₹\s?)?[\d.,]+\s?(?:%|bps|basis points|crores?|cr)?(?:\s+(?:yoy|qoq|y-o-y|year[- ]on[- ]year))?\s+(?:to|at)\s+", re.I)
# another reading of the same measure, or another company's, said before the name: "Excluding the benefit of interest on tax refund, the net interest margin was"
_OTHER_WAY = re.compile(r"\b(?:exclud\w+|adjust\w+|normali[sz]ed|like[- ]for[- ]like|impact|stage 3 loans?)\b", re.I)
# a subsidiary's paragraph: its stake or the word itself a little before the figure, with no "the Bank" in the figure's own sentence
_SUB_NEAR = re.compile(r"\b[A-Z]\w+ (?:finance|securities|capital|amc|life|mutual fund) (?:remains?|reported|has|had|delivered)\b|\bstake in\b|%\s*(?:stake|shareholding|holding)\b|\b(?:its|a|our|wholly[- ]owned|listed) subsidiary\b|\bsubsidiary of\b", re.I)
SUB_BEFORE = 700
_HALF_HEAD = re.compile(r"\b(?:h[12]|[12]h|9m|first half|half[- ]year|six months|nine months)(?=\b|fy)", re.I)
_QUARTER_HEAD = re.compile(r"\b(?:q[1-4]|[1-4]q|quarter)(?=\b|fy)", re.I)
_ON_A_DAY = re.compile(r"\bas (?:of|at|on)\b|\b(?:at|on) (?:[a-z]+ \d{1,2}|\d{1,2}(?:st|nd|rd|th)? [a-z]+),? 20\d\d", re.I)
_BOTH_HEAD = re.compile(r"\b(?:q[1-4]|quarter)\s*(?:and|&|/)\s*(?:h[12]|half[- ]year|nine months|year)\b", re.I)
# a sentence about a part of the company, or a running total: never the company's figure for the quarter ("The segment recorded an EBITDA margin of ...")
_PART_OF = re.compile(r"\b(?:segments?|verticals?|divisions?|sub-?segments?|business(?:es)? (?:unit|line)s?|subsidiar\w+|joint ventures?|this business|"
                      r"till date|to date|cumulative\w*|since inception|committed|earmarked|phase)\b|\bcables?\b.{0,20}\bwires?\b", re.I)
_PERIOD_WORDS = re.compile(
    r"(?:for|during|in|as (?:of|at|on)|at the end of)?\s*(?:the\s+)?(?:first|second|third|fourth|current|same)?\s*(?:quarter|half[- ]year|year|period)?\s*(?:ended|ending)?\s*"
    r"(?:\d{1,2}(?:st|nd|rd|th)?\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|"
    r"sept?|oct|nov|dec)[a-z]*\.?[\s'’-]*(?:\d{1,2}(?:st|nd|rd|th)?\s*[;,]?\s*)?(?:20\d\d|\d\d)?\b|\b[1-4]?q[1-4]?\s*[-'’]?\s*(?:fy)?\s*[-'’]?\s*\d{2,4}\b|\bfy\s*'?\d{2,4}\b|\bq[1-4]\b", re.I)
_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_ENDED = re.compile(r"(quarter|half[- ]year|nine months|year)\s+ended\s+(?:(\d{1,2})(?:st|nd|rd|th)?\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*"
                    r"(?:\d{1,2}(?:st|nd|rd|th)?\s*[;,]?\s*)?(20\d\d)", re.I)
_LONGER = re.compile(r"\b(?:h[12]|half[- ]year|9m|nine months|full year|year ended)\b|\bfor (?:the )?(?:financial )?year\b|\bfy ?'?\d{2}\b(?<!q1 fy)", re.I)
_NUMBER = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_PCT = re.compile(rf"(?<![\w.,])(-?(?:{_NUMBER}))\s?(%|per\s?cent\b|percent\b|bps\b|basis points\b)", re.I)
_MONEY = re.compile(rf"(?<![\w.])((?:₹|rs\.?|inr|us\$|usd|\$)\s?(?:{_NUMBER})\s?(?:lakh crores?|lakh cr|crores?|cr|billion|bn|million|mn|lakhs?|trillion|tn)?|"
                    rf"(?:{_NUMBER})\s?(?:lakh crores?|lakh cr|crores?|cr|billion|bn|million|mn|trillion|tn))(?![a-z])", re.I)
_COUNT = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{2,3})+|\d{4,7})(?![\w%])")
_X = re.compile(rf"(?<![\w.])((?:{_NUMBER}))\s?(?:x|times)\b", re.I)
FIGURE: Dict[str, Pattern[str]] = {"%": _PCT, "money": _MONEY, "count": _COUNT, "x": _X}
_BASE = re.compile(r"^\s*,?\s*((?:based\s+on|on|of|over)\s+(?:the\s+)?(?:average\s+)?(?:total|interest[- ]earning|earning|gross|net|risk[- ]weighted)\s+"
                   r"(?:assets|advances|deposits))\b", re.I)
_STOP = re.compile(r"(?<!\brs)(?<!\bno)(?<!\bvs)\.(?=\s+[\"“(]?[A-Z₹•])|[•▪►❖➢✓]|\s{3,}|;\s(?=[A-Z])", re.I)


# how the name leads to its figure: a verb or "at", "of", ":" right before it, or nothing but the name's own bracket between them
_JOIN = re.compile(r"(?:\b(?:was|is|were|are|at|of|to|compris\w+|being|reached|touched|stands?|stood|remained|delivered|recorded|reported|ratio|rate)|[:=–—-])\s*(?:a\s+)?"
                   r"(?:only|around|about|approximately|~|healthy|stable|low)?\s*[(>]?\s*$|^\s*(?:[sS])?\s*%?\s*(?:\([^()]{0,50}\))?\s*%?\s*\*?\s*$", re.I)


def _rx(words: str) -> Pattern[str]:
    return re.compile(rf"(?<![a-z0-9])(?:{words})(?![a-z0-9])", re.I)


def measure_of_kpi(kpi: str, label: str, unit: str) -> Optional[Measure]:
    """A registry KPI as a measure to look for, or None when its words alone would not say which figure it is (a market, a vehicle class)."""
    from .kpicards import NEEDS_REVENUE, WORDS
    if kpi not in WORDS or kpi in NEEDS_REVENUE or unit not in ("%", "x", "times"):
        return None
    words = (MORE_NAMES[kpi] + "|" if kpi in MORE_NAMES else "") + WORDS[kpi]
    return Measure(kpi, label, "%" if unit == "%" else "x", words)


# what a question may say that a filing's row does not start with ("How much did it spend on R&D?")
ASKED_AS = {"rnd": r"r ?& ?d|research (?:and|&) development", "headcount": r"how many (?:people|employees|staff)", "capex": r"spend on (?:plant|capacity)"}


def measures_asked(question: str) -> List[Measure]:
    """The measures a question names, in the order it names them, at most two; the longest name first ("net interest margin" is no "net
    margin"). Pure: tested."""
    q = " ".join((question or "").split())
    found: List[Tuple[int, Measure]] = []
    for m in [x for x in (measure_of_kpi(k, n, "%") for k, n in BANK_NAMES.items()) if x] + list(OTHERS):
        hit = _rx(m.names).search(q) or (_rx(ASKED_AS[m.id]).search(q) if m.id in ASKED_AS else None)
        if hit:
            found.append((hit.start(), m))
            q = q[:hit.start()] + " " * (hit.end() - hit.start()) + q[hit.end():]
    return [m for _, m in sorted(found, key=lambda t: t[0])][:2]


@dataclass
class Figure:
    text: str                                 # as printed: "3.16%", "₹ 346.2 billion"
    base: str = ""                            # "on total assets"


@dataclass
class Hit:
    figures: List[Figure]
    page: int
    quote: str
    period: str                               # "Q2 FY27", "half year to 30 Sep 2026"
    basis: str                                # "standalone", "consolidated", "" when the document does not say near it
    doc: Dict[str, Any] = field(default_factory=dict)
    move: str = ""                            # the change the document prints beside it ("51 bps lower than a year before"), tiles only


def flow(page: str) -> str:
    """A page as running text: the file breaks a sentence over lines ("cost-\\nto-income", "3.32% \\nbased on ..."). Pure."""
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in (page or "").splitlines()]
    out = ""
    for ln in lines:
        if ln:
            out += (ln if out.endswith("-") and out[-2:-1].isalpha() else " " + ln) if out else ln
    return re.sub(r"(?<=\d) \.(?=\d)", ".", out)


_BASIS_HEAD = re.compile(r"\b(standalone|consolidated)\b[^.]{0,40}\b(?:results?|statements?|performance|figures?|basis|profit|financials?)\b", re.I)


_RELEASE = re.compile(r"\b(?:news|press)\s+release\b", re.I)


# "Net Interest Margin – Whole Bank (%)": the bank's own row, beside its domestic one
_WHOLE = re.compile(r"(?i)(margins?|nims?|casa|ratio|pcr|npas?)\s*[-–—]?\s*\(?\b(?:whole\s+bank|bank\s+as\s+a\s+whole|overall|global)\b\)?")
_WRITTEN_OFF = re.compile(r"\b(?:with|incl\w*\.?)\W*(?:auca|two|technical\w*\s+writ\w*[- ]offs?|technical\w*\s+written\s+off|prudential\w*\s+writ\w*[- ]offs?)\b", re.I)


def _headings(page: str) -> List[Tuple[int, str]]:
    """The headings of a page that name the basis ("STANDALONE FINANCIAL RESULTS:"), each with where it sits in the running text. Pure."""
    out: List[Tuple[int, str]] = []
    for ln in (re.sub(r"[ \t]+", " ", x).strip() for x in (page or "").splitlines()):
        m = _BASIS_HEAD.search(ln)
        if m and len(ln.split()) <= 9 and len({x.lower() for x in re.findall(r"(?i)standalone|consolidated", ln)}) == 1 and ln[:1].isupper():
            at = flow(page).find(ln)
            if at >= 0:
                out.append((at, m.group(1).lower()))
    return out


def _basis_at(pages: Sequence[str], n: int, at: int, sentence: str = "") -> str:
    """Standalone or consolidated, only where the document makes it plain: the sentence says it, or the nearest heading above names it (this page
    up to the figure, then up to two pages before). Otherwise not known, and the answer says so. Pure: tested."""
    said = {x.lower() for x in re.findall(r"(?i)\b(?:standalone|consolidated)\b", sentence)}
    if said:
        return said.pop() if len(said) == 1 else ""
    for i in range(n - 1, max(-1, n - 4), -1):
        if i < n - 1 and _RELEASE.search(str(pages[i + 1] or "")[:600]) and not _RELEASE.search(str(pages[i] or "")[:600]):
            return ""                                            # the press release starts here: the pages before are another document
        heads = [kind for pos, kind in _headings(str(pages[i] or "")) if i < n - 1 or pos < at]
        if heads:
            return heads[-1]
    return ""


def _period_of(sentence: str, filed: Optional[date]) -> Tuple[str, bool]:
    """(the period a sentence gives, whether it is a quarter): the quarter the document reports on when it gives none. Pure."""
    from .kpis import period_of
    from ..kpireg.bank_results import _label_of
    from ..kpireg.deck_results import _end_of, reports_on
    m = _ENDED.search(sentence)
    if m:
        end = _end_of(_MON[m.group(3).lower()], int(m.group(4)))
        if m.group(1).lower() == "quarter":
            return _label_of(end), True
        return f"{m.group(1).lower()} to {end.day} {end:%b %Y}", False
    said = period_of(sentence)
    if said:
        return said[0], bool(re.match(r"Q[1-4] FY\d{2}$", said[0]))
    if _LONGER.search(sentence):
        return "", False
    return (_label_of(reports_on(filed)), True) if filed else ("", False)


def _sentence(text: str, start: int, end: int) -> Tuple[str, int]:
    """The sentence of `text` around [start, end), and where the name sits in it. Pure."""
    left = 0
    for m in _STOP.finditer(text, max(0, start - 400), start):
        left = m.end()
    left = max(left, start - 400) if left == 0 and start > 400 else left
    right = _STOP.search(text, end, min(len(text), end + 400))
    stop = right.start() + 1 if right else min(len(text), end + 300)
    s = text[left:stop]
    return s.strip(), start - left - (len(s) - len(s.lstrip()))


def _quote(s: str, at: int) -> str:
    """The sentence, cut to QUOTE characters around the measure's name when it is longer. Pure."""
    if len(s) <= QUOTE:
        return s
    a = max(0, min(at - 60, len(s) - QUOTE))
    return ("…" if a else "") + s[a:a + QUOTE].strip() + ("…" if a + QUOTE < len(s) else "")


def _under_half(before: str) -> bool:
    """The last period named before a sentence is a half year or longer ("H1 FY27 Consolidated Financials"). Pure: tested."""
    t = _BOTH_HEAD.sub("quarter", before)
    last = lambda rx: max((x.start() for x in rx.finditer(t)), default=-1)           # noqa: E731
    return last(_HALF_HEAD) > last(_QUARTER_HEAD)


# "Executive summary - BHFL", "Financial summary - Bajaj Housing Finance": the slides of another company of the group, or of one line of business
_NAMED_PART = re.compile(r"\b(?:summary|performance|highlights?|snapshot|overview|financials?|statement)\s*[-–—]\s*(?P<who>[A-Z][A-Za-z&.']*(?:[ ][A-Z(][A-Za-z&.')]*){0,5})")
_OWN_PART = re.compile(r"^(?:consolidated|standalone|group|company|bank|overall|total|q[1-4]|h[12]|fy|key|quarter|half|year|profit|balance|financial|part|i{1,3}v?)\b", re.I)


def part_pages(pages: Sequence[str], name: str = "") -> List[str]:
    """The pages with those headed for another company of the group or one line of business emptied, and the pages that go on with its numbered
    list ("10. ...") after it. `name`: the company asked. Pure: tested."""
    core = re.sub(r"[^a-z ]", "", no_ltd(name).lower()).split()
    initials = "".join(w[0] for w in core)
    out: List[str] = []
    inside, upto = False, 0
    for p in pages:
        t = flow(p)
        m = _NAMED_PART.search(t[:260])
        who = m.group("who") if m else ""
        words = re.sub(r"[^a-z ]", "", no_ltd(who).lower()).split()
        mine = not who or _OWN_PART.match(who) or words[:len(core) or 1] == core or words[:1] in ([initials], [initials + "l"])
        nums = [int(x) for x in re.findall(r"(?:^|\s)(\d{1,2})\.\s+(?=[A-Z])", t)]
        goes_on = inside and not who and bool(nums) and (nums[0] in (upto, upto + 1) if upto else nums[0] == 1)
        inside = not mine or goes_on
        upto = max(nums) if inside and nums else 0
        out.append("" if inside else p)
    return out


_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_A_PERIOD = (rf"(?:q[1-4][\s'’-]*(?:fy)?[\s'’-]*(?:20)?\d{{2}}|{_MONTHS}\.?\s*(?:\d{{1,2}}(?:st|nd|rd|th)?\s*,?\s*20\d\d|['’]?\s*(?:20)?\d{{2}})|"
             rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTHS}\.?,?\s*20\d\d|\d{{1,2}}\.\d{{1,2}}\.20\d\d)")
_AT = r"(?:\s*(?:at|in|as\s+(?:on|at|of)|for|during)\s+(?:the\s+)?(?:quarter\s+ended\s+)?)"
# "4.18% in Q2-2027 compared to 4.36% in Q1-2027 and 4.30% in Q2-2026": what leads to the next figure of the same measure
_COMPARED = re.compile(rf"\s*(?:{_AT}{_A_PERIOD}(?:\s+quarter)?)?\s*[,;]?\s*[(]?\s*(?:(?:as\s+)?(?:compared\s+(?:to|with)|against)|versus|vs\.?|and|from)?\s*", re.I)
_OF_PERIOD = re.compile(rf"\s*[)]?\s*(?:{_AT}?({_A_PERIOD})|(qoq|yoy|q-o-q|y-o-y)\b)", re.I)
_BRACKET_OF = re.compile(rf"[\d*#^]?\s*\((?:as\s+(?:on|at|of)\s+|at\s+)?({_A_PERIOD})\s*:\s*", re.I)


def _label(text: str, latest: str) -> str:
    """"Q1 FY27" of a period written in a comparison ("Q1-2027", "June 30, 2026", "QoQ" before `latest`), or "". Pure: tested."""
    t = text.lower()
    if re.fullmatch(r"[qy]-?o-?[qy]", t):
        return back(latest, 1 if t[0] == "q" else 4)
    m = re.match(r"q([1-4])[\s'’-]*(?:fy)?[\s'’-]*(?:20)?(\d{2})$", t)
    if m:
        return f"Q{m.group(1)} FY{m.group(2)}"
    got, quarter = _period_of(text, None)
    return got if quarter else ""


def back(period: str, quarters: int) -> str:
    """The quarter that many before one: back("Q2 FY27", 4) is "Q2 FY26". Pure: tested."""
    m = re.match(r"Q([1-4]) FY(\d{2})$", period or "")
    if not m:
        return ""
    n = int(m.group(2)) * 4 + int(m.group(1)) - 1 - quarters
    return f"Q{n % 4 + 1} FY{n // 4:02d}"


def _comparisons(rest: str, latest: str, fig: Pattern[str]) -> List[Tuple[str, str]]:
    """[(period, figure)] of the earlier figures a sentence gives beside the measure's own. Only figures that follow one another with nothing but
    words of comparison and periods between them, each with its own period, so a figure of another measure is never taken. Pure: tested."""
    out: List[Tuple[str, str]] = []
    at = 0
    for _ in range(3):
        b = _BRACKET_OF.match(rest, at)
        if b:
            f = fig.match(rest, b.end())
            when, end = (_label(b.group(1), latest), f.end()) if f else ("", 0)
        else:
            lead = _COMPARED.match(rest, at)
            f = fig.match(rest, lead.end()) if lead else None
            p = _OF_PERIOD.match(rest, f.end()) if f else None
            when, end = (_label(p.group(1) or p.group(2), latest), p.end()) if p else ("", 0)
        if not f or not when or when == latest:
            break
        out.append((when, " ".join(f.group(0).split())))
        at = end
    return out


def in_sentences(pages: Sequence[str], measure: Measure, filed: Optional[date]) -> List[Hit]:
    """The measure's figure where a sentence gives it: the name, then the figure, with no other figure, change, guidance or second measure
    between them. A second figure on another base ("3.16% on total assets, and 3.32% based on interest earning assets") comes with the first.
    Pure: tested."""
    rx, fig = _rx(measure.names), FIGURE[measure.unit]
    out: List[Hit] = []
    for n, page in enumerate(pages, 1):
        text = flow(str(page or ""))
        for m in rx.finditer(text):
            if _BEFORE.search(text[max(0, m.start() - 24):m.start()]):
                continue
            s, at = _sentence(text, m.start(), m.end())
            if len(re.findall(_NUMBER, s)) > MOST_NUMBERS or (measure.id == "casa" and re.search(r"\baverage\b", s[:at], re.I)):
                continue                                         # a table's text run together (in_tables reads those); an average CASA ratio
            if re.search(r"(?:&|\band\b|/)\s*$", s[:at]) and re.search(r"[%\d]\s*(?:and|&)\s", s[at:at + 120]):
                continue                                         # "GNPA & NNPA stood at 0.29% and 0.12%": which is whose is not read from here
            before = text[max(0, m.start() - SUB_BEFORE):m.start()]
            if _OTHER_WAY.search(s[max(0, at - 120):at]) or (_SUB_NEAR.search(before + s[:at]) and not re.search(r"\bthe bank\b", s, re.I)):
                continue
            if measure.id not in BANK_NAMES and _PART_OF.search(s[max(0, at - 160):at + 220]):
                continue
            after = s[at + (m.end() - m.start()):]
            f = fig.search(after)
            went = _WENT_TO.match(after)                          # "AUM grew by 26% to ₹ 584,624 crore": the figure it went to
            if went and re.search(r"\d", went.group(0)):
                g = fig.match(after, went.end())
                f = g if g and not (measure.unit == "%" and g.group(2).lower() in ("bps", "basis points")) else f
                if f is g and not _AHEAD.search(s):
                    after = " at " + after[went.end():]
                    f = fig.match(after, 4)
            if f is None or re.search(r"\brespectively\b", after, re.I):      # "CAR and CET1 stood at 16.27% and 14.61% respectively"
                continue
            gap = after[:f.start()]
            bare = _PERIOD_WORDS.sub(" ", gap)
            if re.search(r"\bfrom\s*$", gap, re.I):              # "improved from 3.1% to 3.3%": the figure it reached
                to = re.match(r"[^.;]{0,40}?\bto\s+", after[f.end():], re.I)
                g = fig.match(after, f.end() + to.end()) if to else None
                if g is None:
                    continue
                f = g
            elif len(bare) > 70 or re.search(r"\d", bare) or _CHANGE.search(bare) or re.search(r"\band\b|\bvs\b|\bagainst\b|\bcompared\b", bare, re.I):
                continue
            elif not _JOIN.search(bare) or re.match(r"\s*(?:%|per cent)?\s*(?:[-–—|]|to)\s*\d", after[f.end():], re.I):
                continue                                         # slide text run together ("ROA% BOOK VALUE PER SHARE 1.05%"), a range, two bases
            if _AHEAD.search(s[max(0, at - 60):]) or (measure.unit == "%" and measure.id != "credit_cost" and f.group(2).lower() in ("bps", "basis points")):
                continue
            if measure.unit == "%" and re.match(r"\s*(?:growth|yoy|y-o-y|higher|lower|increase|decrease|of (?:the )?(?:total )?(?:revenue|growth))", after[f.end():], re.I):
                continue
            figs = [Figure(" ".join(f.group(0).split()))]
            rest = after[f.end():]
            b = _BASE.match(rest)
            off = _WRITTEN_OFF.search(gap) if measure.id == "pcr" else None
            if off:
                figs[0].base = "including written-off loans"
            elif b:
                figs[0].base = " ".join(b.group(1).lower().split())
                more = re.match(r"\s*,?\s*(?:and|&)\s+", rest[b.end():], re.I)
                g = fig.match(rest, b.end() + more.end()) if more else None
                b2 = _BASE.match(rest[g.end():]) if g else None
                if g and b2:
                    figs.append(Figure(" ".join(g.group(0).split()), " ".join(b2.group(1).lower().split())))
            period, quarter = _period_of(re.sub(rf"\([^()]*{_A_PERIOD}[^()]*\)", lambda x: " " if fig.search(x.group(0)) else x.group(0), s, flags=re.I), filed)
            if quarter and not _QUARTER_HEAD.search(s[:at + 70]) and not _ENDED.search(s) and not _ON_A_DAY.search(s) and _under_half(text[max(0, m.start() - 1500):m.start()]):
                continue                                         # a release's half-year part, its sentences with no period of their own
            if not period:
                continue
            out.append(Hit(figs, n, _quote(s, at), period, _basis_at(pages, n, m.start(), s)))
            if not quarter:
                out[-1].doc["longer"] = True
            elif not figs[0].base:
                out += [Hit([Figure(t)], n, _quote(s, at), when, out[-1].basis) for when, t in _comparisons(rest, period, fig)]
    return out


_MOVED = re.compile(r"\s*(\(?\s*[-+]?\d[\d,.]*\s*\)?)\s*(bps|%)\s*(yoy|qoq|y-o-y|q-o-q)\b", re.I)
_NEXT_TO = re.compile(r"(yoy|qoq|y-o-y|q-o-q)\s+(\(?\s*[-+]?\d[\d,.]*\s*\)?)\s*(bps)", re.I)


def moved(text: str) -> str:
    """The change printed under a figure in words: "(51)bps YoY (56)bps QoQ" is "51 bps lower than a year before and 56 bps lower than the
    quarter before". "" when a sign is not printed ("y-o-y 99 bps" does not say which way). Pure: tested."""
    out = []
    for num, unit, over in _MOVED.findall(text):
        down = "(" in num or "-" in num
        out.append(f"{re.sub(r'[^0-9.]', '', num)} {unit} {'lower' if down else 'higher'} than {'a year' if over.lower()[0] == 'y' else 'the quarter'} before"
                   .replace(" %", "%"))
    return " and ".join(out)


def in_tiles(pages: Sequence[str], measure: Measure, filed: Optional[date]) -> List[Hit]:
    """The measure's figure on a slide of tiles: a line that is the name, a line that is one figure, then the change on the year or the quarter
    ("CRAR", "16.59%", "(51)bps YoY (56)bps QoQ"). All three are needed, so a chart's loose numbers are never read. Pure: tested."""
    from ..kpireg.bank_results import _label_of
    from ..kpireg.deck_results import reports_on
    if filed is None:
        return []
    name, fig = _rx(measure.names), FIGURE[measure.unit]
    out: List[Hit] = []
    for n, page in enumerate(pages, 1):
        lines = [" ".join(x.split()) for x in str(page or "").splitlines() if x.strip()]
        for ln in lines:                                                         # one line: "GNPAs: 2.73% vs 3.25% QoQ", with nothing else on it
            m = name.match(ln)
            f = fig.match(ln, re.compile(r"\s*:?\s*").match(ln, m.end()).end()) if m else None          # type: ignore[union-attr]
            latest = _label_of(reports_on(filed))
            were = _comparisons(ln[f.end():], latest, fig) if f else []
            if f and were and len(re.findall(_NUMBER, re.sub(_A_PERIOD, " ", ln, flags=re.I))) == 1 + len(were):
                basis = _basis_at(pages, n, 10 ** 9)
                out += [Hit([Figure(t)], n, ln[:QUOTE], when, basis) for when, t in [(latest, " ".join(f.group(0).split()))] + were]
        for i in range(len(lines) - 2):
            m = name.fullmatch(_WHOLE.sub(r"\1", lines[i]).strip(" *:"))
            if not m or not fig.fullmatch(lines[i + 1]):
                continue
            under = " ".join(lines[i + 2:i + 4])
            if not (_MOVED.match(under) or _NEXT_TO.match(under)):
                continue
            said = _period_of(lines[0] + " " + lines[1], filed)
            if said[1]:
                out.append(Hit([Figure(lines[i + 1])], n, " ".join(lines[i:i + 3]), said[0] or _label_of(reports_on(filed)), _basis_at(pages, n, 10 ** 9),
                               move=moved(under)))
    return out


AT_A_DAY = ("gnpa", "nnpa", "car", "cet1")       # ratios of the quarter's last day: the half year's column repeats the quarter's


def in_statement(pages: Sequence[str], measure: Measure, filed: Optional[date]) -> List[Hit]:
    """The ratio in SEBI's results statement when the column heads are a scan FinLit cannot read: the format fixes the columns' order (the quarter,
    the one before, the same one a year ago, then the longer periods), and a ratio of the quarter's last day proves it, because the longer periods
    repeat it ("1.11% 1.17% 1.24% 1.11% 1.24%"). No repeat, no figure. Pure: tested."""
    from ..kpireg.bank_results import LABELS, _label_of
    from ..kpireg.deck_results import reports_on
    got = next((x for x in LABELS if x[0] == measure.id), None) if measure.id in AT_A_DAY else None
    if got is None or filed is None:
        return []
    _, label, lo, hi = got
    latest = _label_of(reports_on(filed))
    same_as = ((1, 3),) if latest[1] == "1" else ((0, 3), (2, 4))             # the first quarter's only longer column is the last full year
    out: List[Hit] = []
    for n, page in enumerate(pages, 1):
        text = flow(str(page or ""))
        for m in label.finditer(text):
            run = re.match(r"\s*(?:[-–(]?\s*basel[\s-]*[il1!|]{1,3}\)?)?\s*(?:\(%\)|%)?((?:\s*\d{1,2}[.,]\d{1,2}\s?%?(?![\d.]))+)", text[m.end():], re.I)
            vals = re.findall(r"\d+\.\d+", run.group(1).replace(",", ".")) if run else []
            if len(vals) <= same_as[-1][1] or any(not lo <= float(v) <= hi for v in vals) or any(vals[a] != vals[b] for a, b in same_as):
                continue
            if len({v for v in vals[:3]}) == 1:                                # all alike proves nothing
                continue
            for k, period in enumerate((latest, back(latest, 1), back(latest, 4))):
                out.append(Hit([Figure(f"{vals[k]}%")], n, text[m.start():m.end() + run.end()].strip()[:QUOTE], period, _basis_at(pages, n, m.start())))
    return out


_HALF_OR_YEAR = re.compile(r"\b(?:h[12]|9m|12m|fy)\s*[-'’]?\s*(?:fy)?\s*[-'’]?\d{2}|half[- ]year|nine months|\byear\b", re.I)
_BPS_TOKEN = re.compile(r"[-+(]?\d[\d,.]*\)?\s*(?:bps?|basis points)\b", re.I)
_QUARTERS_OUT = re.compile(r"(?:[1-4]\s*q|q\s*[1-4])\s*[-'’]?\s*(?:fy)?\s*[-'’]?\d{2,4}", re.I)
HEAD_ABOVE = 30              # lines above a row searched for its head of periods


def in_tables(pages: Sequence[str], measure: Measure, filed: Optional[date]) -> List[Hit]:
    """The measure's figure where a table gives it: a row that is the name and figures only, under a head of periods. It is read only when the
    columns are certain: one figure per column, or one per quarter when every other column is a change ("YoY", "-2 bps") the row leaves out or
    gives in basis points. A row with fewer figures than its half-year columns need is left alone (SBI's "ROE 17.87 20.21 18.68" under five
    heads). Pure: tested."""
    from ..kpireg.bank_deck import LEAD, SPECS
    from ..kpireg.bank_results import _label_of, tokens_pct
    from ..kpireg.deck_results import Spec, _factor, _lines, _unit_candidates, head_columns
    if measure.unit not in ("%", "money"):
        return []
    spec = next((s for s in SPECS if s.kpi == measure.id), None) or Spec(
        measure.id, _rx(measure.names), "%" if measure.unit == "%" else "cr", -100.0 if measure.unit == "%" else 0.0,
        1000.0 if measure.unit == "%" else 1e8, skip=re.compile(r"growth|guidance|target|outlook|expect", re.I))
    out: List[Hit] = []
    for n, page in enumerate(pages, 1):
        lines = _lines(str(page or ""))
        top = _unit_candidates(str(page or "")[:400])
        for i, printed in enumerate(lines):
            ln = _WHOLE.sub(r"\1", printed)
            m = spec.label.search(ln) if len(ln) <= 400 else None
            if m is None or (spec.skip and spec.skip.search(ln)) or not LEAD.fullmatch(ln[:m.start()]):
                continue
            after = ln[m.end():]
            off = _WRITTEN_OFF.search(printed) if measure.id == "pcr" else None
            after = re.sub(r"^\s*\([^()\d]{0,40}\)", " ", after)
            levels = _BPS_TOKEN.sub(" ", after)
            if re.search(r"[a-z]{3,}", levels, re.I):
                continue
            vals = tokens_pct(levels)
            j = next((j for j in range(i - 1, max(-1, i - 1 - HEAD_ABOVE), -1) if head_columns(lines[j])), None)
            if j is None or not vals:
                continue
            head = head_columns(lines[j]) or []
            quarters = [d for d in head if d is not None]
            if len(vals) == len(head):
                pairs = list(zip(head, vals))
            elif len(vals) == len(quarters) and not _HALF_OR_YEAR.search(_QUARTERS_OUT.sub(" ", lines[j])):
                pairs = list(zip(quarters, vals))
            else:
                continue
            units, above = _unit_candidates(ln), _unit_candidates(" ".join(lines[max(0, j - 3):i])) + top
            for end, (v, pct) in pairs:
                if end is None or v is None or (filed and end > filed):
                    continue
                if spec.unit == "%":
                    f: Optional[float] = 1.0 if pct or "%" in ln or any("%" in u for u in above) else None
                else:
                    f, _ = _factor(spec, units, above, pct)
                if f is None or not spec.lo <= v * f <= spec.hi:
                    continue
                num = f"{v * f:.4f}".rstrip("0").rstrip(".")
                text = f"{num}%" if spec.unit == "%" else f"₹{v * f:,.0f} crore"
                out.append(Hit([Figure(text, "including written-off loans" if off else "")], n, printed[:QUOTE], _label_of(end), _basis_at(pages, n, 10 ** 9)))
    return out


# ---------------------------------------------------------------------------------------------------- how fast deposits grow
@dataclass
class Growth:
    percent: str                              # as printed: "18.8%"
    up: bool
    what: str                                 # "total deposits at the quarter's end", "average deposits in the quarter"
    over: str                                 # "a year before", "the quarter before"
    page: int
    quote: str
    doc: Dict[str, Any] = field(default_factory=dict)


_DEPOSITS = re.compile(r"(?<![a-z])(?:(?:total|aggregate|global|period[- ]end|eop)\s+)+(?:(?:total|period[- ]end|eop)\s+)*deposits\b|(?<![a-z])average\s+(?:total\s+)?deposits\b|"
                       r"(?<![a-z])avg\.?\s+total\s+deposits\b", re.I)
_GREW = re.compile(r"\b(?:(?P<up>grew|increased|rose|up|growth|increase|rise)|(?P<down>declined|decreased|fell|down|decline|decrease))\b(?:\s+(?:of|by))?\s*(\d+(?:\.\d+)?\s?%)", re.I)
_YEAR_ON = re.compile(r"\b(?:year[- ]on[- ]year|y-o-y|yoy|over the (?:corresponding|same) (?:quarter|period) of the previous year)\b", re.I)
_QUARTER_ON = re.compile(r"\b(?:quarter[- ]on[- ]quarter|q-o-q|qoq|sequential(?:ly)?)\b", re.I)


def deposit_growth(pages: Sequence[str], filed: Optional[date], name: str = "") -> List[Growth]:
    """How fast a bank's total deposits grew, as its document prints it: in a sentence, in a row whose growth agrees with its own two amounts, or
    on a tile. Never worked out by FinLit, and never a part of them (CASA, retail, term, domestic, or "excluding FCNR (B) deposits"). The growth on
    the year first. Pure: tested."""
    from ..kpireg.bank_deck import own_pages
    from ..kpireg.bank_results import _label_of
    from ..kpireg.deck_results import reports_on
    if filed is None:
        return []
    latest = _label_of(reports_on(filed))
    out: List[Growth] = []
    for n, page in enumerate(part_pages(own_pages(pages), name), 1):
        page = str(page or "")
        if "eposit" not in page and "EPOSIT" not in page:
            continue
        text = flow(page)
        for m in _DEPOSITS.finditer(text):
            s, at = _sentence(text, m.start(), m.end())
            if len(re.findall(_NUMBER, s)) > MOST_NUMBERS or _AHEAD.search(s) or _OTHER_WAY.search(s[:at]) or re.search(r"\b(?:subsidiary|% of|share of|domestic|retail)\W*$", s[:at], re.I):
                continue
            after = s[at + m.end() - m.start():]
            g = _GREW.search(after)
            if not g or re.search(r"\b(?:casa|advances|loans?|savings|current account|time deposits|term deposits|borrowings?)\b", after[:g.start()], re.I):
                continue
            tail = after[g.end():g.end() + 90]
            over = re.match(rf"\s*over\s+(?:₹\s?[\d,.]+\s*(?:billion|crores?|bn)?\s*(?:for|as of|at)?\s*(?:the\s+)?)?({_A_PERIOD})", tail, re.I)
            was = _label(over.group(1), latest) if over else ""
            year, quarter = _YEAR_ON.search(tail) or was == back(latest, 4), _QUARTER_ON.search(tail) or was == back(latest, 1)
            if not year and not quarter:
                continue
            if year and quarter and not over:                                # "by 27.1% year-on-year and 11.8% sequentially": the nearer word is this figure's
                year = _YEAR_ON.search(tail).start() < _QUARTER_ON.search(tail).start()          # type: ignore[union-attr]
            out.append(Growth("".join(g.group(3).split()), bool(g.group("up")),
                              "average deposits in the quarter" if re.match(r"av", m.group(0), re.I) else "total deposits at the end of the quarter",
                              "a year before" if year else "the quarter before", n, _quote(s, at)))
        lines = [" ".join(x.split()) for x in page.splitlines() if x.strip()]
        for i, ln in enumerate(lines):
            m = re.match(r"(?:total|global|aggregate)\s+deposits\s+([\d,]{5,}(?:\.\d+)?)\s+([\d,]{5,}(?:\.\d+)?)\s+(-?\d{1,3}\.\d{1,2})\s?%?$", ln, re.I)
            if m and re.search(r"\b(?:yoy|y-o-y)\b", " ".join(lines[max(0, i - HEAD_ABOVE):i]), re.I):
                a, b, g_ = (float(x.replace(",", "")) for x in m.groups())
                if any(x and abs((y / x - 1) * 100 - g_) < 0.06 for x, y in ((a, b), (b, a))):
                    out.append(Growth(f"{m.group(3).lstrip('-')}%", g_ >= 0, "total deposits at the end of the quarter", "a year before", n, ln))
            if re.fullmatch(r"(?:(?:total|global|aggregate)\s+)?deposits", ln, re.I) and i + 2 < len(lines):
                t = _MOVED.match(lines[i + 2]) if re.fullmatch(r"(?:₹|rs\.?)?\s*[\d,.]{4,}\s*(?:crs?|crores?|bn|billion)?\.?", lines[i + 1], re.I) else None                      # "Deposits", "₹ 4,28,832crs", "10% YoY 3% QoQ"
                if t and t.group(2) == "%" and t.group(3).lower()[0] == "y":
                    out.append(Growth(re.sub(r"[^\d.]", "", t.group(1)) + "%", not re.search(r"[(-]", t.group(1)), "total deposits at the end of the quarter", "a year before", n,
                                      " ".join(lines[i:i + 3])))
                elif re.fullmatch(r"\d{1,3}(?:\.\d+)?%", lines[i + 1]) and re.fullmatch(r"yoy|y-o-y", lines[i + 2], re.I):                # "Global Deposits", "13.13%", "y-o-y"
                    out.append(Growth(lines[i + 1], True, "total deposits at the end of the quarter", "a year before", n, " ".join(lines[i:i + 4])))
    end = [g for g in out if g.what.startswith("total")]
    return sorted(end or out, key=lambda g: g.over != "a year before")


def best(pages: Sequence[str], measure: Measure, filed: Optional[date], period: str = "", name: str = "") -> Optional[Hit]:
    """The one figure of a document for the measure: for `period` when the question names one, else for the quarter the document reports on,
    else the longer period a sentence gives. Pure: tested."""
    from ..kpireg.bank_results import _label_of
    from ..kpireg.deck_results import reports_on
    from ..kpireg.bank_deck import own_pages
    pages = part_pages(own_pages(pages), name)
    hits = in_sentences(pages, measure, filed) + in_tables(pages, measure, filed) + in_tiles(pages, measure, filed)
    want = period or (_label_of(reports_on(filed)) if filed else "")
    if not any(h.period == want for h in hits):
        hits += in_statement(pages, measure, filed)
    own = [h for h in hits if h.period == want]
    off = [h for h in own if h.figures[0].base.startswith("including written")]           # a coverage ratio with written-off loans is another ratio:
    own = [h for h in own if h not in off] or off                                        # the plain one is given when both are printed
    if own:                       # printed on several pages: the figure most of them give, the first of them; when as many give another one, none
        top = max(own, key=lambda h: (sum(same(h, o) for o in own), -own.index(h)))
        votes = {id(h): (len({o.page for o in own if same(h, o)}), len({o.quote for o in own if same(h, o)})) for h in own}     # pages, then sentences
        rival = max((votes[id(h)] for h in own if not same(h, top)), default=(0, 0))
        return top if votes[id(top)] > rival else None
    return None if period else next((h for h in hits if h.doc.get("longer")), None)


def _num(fig: Figure) -> Tuple[float, int, str]:
    """(value, decimals, unit) as printed; basis points as a percentage ("44 basis points" is 0.44%). Pure."""
    m = re.search(_NUMBER, fig.text)
    s = m.group(0).replace(",", "") if m else "0"
    unit = re.sub(r"[\d.,\s-]", "", fig.text).lower()
    if unit in ("bps", "basispoints"):
        return float(s) / 100, 2, "%"
    return float(s), len(s.partition(".")[2]), "%" if unit in ("percent", "percent") else unit


_CRORE = {"lakhcrore": 1e5, "lakhcr": 1e5, "crore": 1.0, "crores": 1.0, "cr": 1.0, "billion": 100.0, "bn": 100.0, "million": 0.1, "mn": 0.1, "lakh": 0.01,
          "lakhs": 0.01, "trillion": 1e5, "tn": 1e5}


def _rupees(fig: Figure) -> Optional[Tuple[float, float]]:
    """(crore, half of the last place printed) of a rupee figure, so "₹ 8535 bn" and "₹ 853,514 crore" can be compared. None: not rupees. Pure."""
    v, d, unit = _num(fig)
    m = re.match(r"(?:₹|rs|inr)([a-z]*)$", unit)
    k = _CRORE.get(m.group(1)) if m else None
    return (v * k, 0.51 * 10 ** -d * k) if k else None


def same(a: Hit, b: Hit) -> bool:
    """Two documents agree when one's figure is the other's rounded, in the same unit or in another rupee scale (or another base's figure of the
    other's). Pure: tested."""
    for x in a.figures:
        for y in b.figures:
            (vx, dx, ux), (vy, dy, uy) = _num(x), _num(y)
            rx, ry = _rupees(x), _rupees(y)
            if rx and ry and abs(rx[0] - ry[0]) <= max(rx[1], ry[1]):
                return True
            d = min(dx, dy)
            if ux == uy and abs(round(vx, d) - round(vy, d)) < 10 ** -d * 0.51:
                return True
    return False


def search(docs: Sequence[Mapping[str, Any]], measure: Measure, period: str = "", name: str = "") -> List[Hit]:
    """The measure in a quarter's documents: the first document's figure (a results filing before a presentation before a call), then every
    other document's that differs for the same period. Each document: {link, kind, title, filed, pages: [text]}. Pure: tested."""
    out: List[Hit] = []
    for d in sorted(docs, key=lambda x: (RANK.get(str(x.get("kind")), 9), -(x["filed"].toordinal() if x.get("filed") else 0))):
        h = best([str(p or "") for p in d.get("pages") or []], measure, d.get("filed"), period, name or str(d.get("company") or ""))
        if h is None:
            continue
        h.doc = {k: d.get(k) for k in ("link", "kind", "title", "filed")}
        if not out or (h.period == out[0].period and not any(same(h, o) for o in out)):
            out.append(h)
    return out


# ---------------------------------------------------------------------------------------------------- what the member reads
def _day(d: Any) -> str:
    from ..report_format import day_text
    return day_text(d) if isinstance(d, date) else ""


def doc_name(d: Mapping[str, Any]) -> str:
    return ", ".join(x for x in (str(d.get("kind") or "Company filing"), f"filed {_day(d.get('filed'))}" if d.get("filed") else "") if x)


def page_link(d: Mapping[str, Any], page: int = 1, figure: str = "") -> str:
    """FinLit's page of the filing, the figure marked (task #840); the exchange's own file is one click from it."""
    from urllib.parse import quote
    from .figcheck import filing_id
    num = re.search(_NUMBER, figure)
    return f"/filing/{filing_id(str(d.get('link') or ''))}/{int(page)}" + (f"?f={quote(num.group(0), safe='')}" if num else "")


def found_line(name: str, h: Hit) -> str:
    figs = " and ".join(f"{f.text}{' ' + f.base if f.base else ''}" for f in h.figures)
    basis = h.basis or "the page does not say standalone or consolidated"
    quote = h.quote.replace('"', "'")
    return f"- {name}, {h.period}: {figs} ({basis}) [{doc_name(h.doc)}, p.{h.page}: \"{quote}\"]"


def hit_links(hits: Sequence[Hit]) -> List[Dict[str, str]]:
    return [{"to": page_link(h.doc, h.page, h.figures[0].text), "label": f"{h.doc.get('kind') or 'Filing'} p.{h.page} ({h.period})"[:80]} for h in hits]


def read_list(docs: Sequence[Mapping[str, Any]], measures: Sequence[Measure] = ()) -> Tuple[List[str], List[Dict[str, str]]]:
    """The documents read, as lines and as links, newest first. A covering letter is named as one: the document itself was not in it. A page that
    names a measure whose figure could not be read with certainty (a chart, a table with two figures per quarter) is named, and the link opens
    it, so the reader can look. Pure: tested."""
    from .pages import is_cover_letter
    lines, links = [], []
    for d in sorted(docs, key=lambda x: (-(x["filed"].toordinal() if x.get("filed") else 0), RANK.get(str(x.get("kind")), 9))):
        pages = [str(p or "") for p in d.get("pages") or []]
        n = len(pages)
        note = f"{n} page{'s' if n != 1 else ''}"
        if pages and is_cover_letter(pages):
            note += ": a covering letter only, the document itself is on the company's own site"
        elif pages and not any(p.strip() for p in pages):
            note += ": a scan with no text FinLit can read"
        named = [i for i, p in enumerate(pages, 1) if any(_rx(m.names).search(flow(p)) for m in measures)]
        if named:
            note += f"; the name is on page{'s' if len(named) > 1 else ''} {', '.join(map(str, named[:5]))}"
        lines.append(f"- {doc_name(d)} ({note})")
        links.append({"to": page_link(d, named[0] if named else 1), "label": (doc_name(d) + (f", p.{named[0]}" if named else ""))[:80]})
    return lines, links


def not_found(docs: Sequence[Mapping[str, Any]], measures: Sequence[Measure] = ()) -> Tuple[str, List[Dict[str, str]]]:
    """The only other ending: the exact line, then the documents read with their links. Pure: tested."""
    lines, links = read_list(docs, measures)
    return NOT_FOUND + (("\nDocuments read:\n" + "\n".join(lines)) if lines else ""), links


def both_line(hits: Sequence[Hit]) -> str:
    return ("- The documents differ for this quarter; each figure is shown with its own date." if len({h.figures[0].base for h in hits}) < len(hits) else "")


async def documents(conn: Any, symbol: str, quarter_end: Optional[date] = None, kinds: Sequence[str] = KINDS) -> List[Dict[str, Any]]:
    """The kept documents of one quarter, with their pages: those filed in the SEASON_DAYS after `quarter_end`, else the newest season's."""
    import json
    from datetime import timedelta
    if quarter_end is None:
        newest = await conn.fetchval("SELECT max(filed) FROM document_pages WHERE symbol = $1 AND kind = ANY($2::text[])", symbol, list(KINDS[:2]))
        if newest is None:
            return []
        from ..kpireg.deck_results import reports_on
        quarter_end = reports_on(newest)
    rows = await conn.fetch("SELECT link, kind, title, filed, pages FROM document_pages WHERE symbol = $1 AND kind = ANY($2::text[]) AND filed > $3 "
                            "AND filed <= $4 ORDER BY filed DESC, link LIMIT $5", symbol, list(kinds), quarter_end,
                            quarter_end + timedelta(days=SEASON_DAYS), MAX_DOCS)
    name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", symbol) if rows else ""
    return [{**dict(r), "company": name or "", "pages": json.loads(r["pages"]) if isinstance(r["pages"], str) else r["pages"] or []} for r in rows]


# ---------------------------------------------------------------------------------------------------- a written answer never denies a document
_VERB = r"(?:print|disclose|mention|report|give|provide|state|publish|break\s+(?:out|down)|contain|include|show)"
_PART = r"(?:printed|disclosed|mentioned|reported|given|provided|stated|published|broken\s+(?:out|down)|available|found)"
_WHO = (r"(?:the\s+|its\s+|their\s+|this\s+|that\s+|these\s+|those\s+)?(?:[a-z0-9&.'’-]+\s+){0,5}?(?:compan(?:y|ies)|bank|insurer|lender|filings?|presentations?|"
        r"decks?|transcripts?|documents?|reports?|press\s+release|results?|notes?|management|it|they)")
DENIES = re.compile(
    rf"\b(?:is|are|was|were|has|have)(?:\s+not|n['’]t)\s+(?:been\s+)?(?:separately\s+|explicitly\s+)?{_PART}\b"
    rf"|\bnot\s+(?:separately\s+|explicitly\s+)?(?:printed|disclosed|mentioned|broken\s+(?:out|down))\b"
    rf"|\b(?:undisclosed|no\s+(?:separate\s+|such\s+)?(?:figure|disclosure|breakdown|mention)\s+(?:is|was|of|for|in)\b)"
    rf"|\b{_WHO}\s+(?:do|does|did)(?:\s+not|n['’]t)\s+(?:separately\s+|explicitly\s+)?{_VERB}\b", re.I)
_OURS = re.compile(r"\bfinlit\b|\badvice\b|\bdate not given\b|\bglossary\b|\byour (?:plan|watchlist|portfolio|holdings?)\b", re.I)
_ABOUT_DOC = re.compile(r"\b(?:filings?|presentation|deck|transcript|documents?|results?|annual report|press release|compan(?:y|ies)|bank|insurer|lender|"
                        r"management|disclos\w*|print\w*|mention\w*|report\w*)\b", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹*\"“(])")


def denies(text: str) -> bool:
    """A claim that a document or a company does not give a figure (never FinLit's own "FinLit does not give advice"). Pure: tested."""
    return any(_denial(s) for ln in (text or "").split("\n") for s in _SENT.split(ln))


def _denial(sentence: str) -> bool:
    return bool(DENIES.search(sentence)) and not _OURS.search(sentence) and bool(_ABOUT_DOC.search(sentence))


_NEG = r"(?:\s+not|n['’]t)\s+(?:been\s+)?(?:separately\s+|explicitly\s+)?"
_OF_ACTIVE = re.compile(rf"\b(?:do|does|did){_NEG}{_VERB}\s+(?:any\s+|a\s+|an\s+|its\s+|the\s+|separate\s+)*(?P<o>(?:[^.;:()]|\.(?=\d)){{3,120}})", re.I)
_OF_PASSIVE = re.compile(rf"(?P<o>[^,.;:()]{{3,90}}?)\s+(?:is|are|was|were|has|have){_NEG}{_PART}\b", re.I)
_NO_TOPIC = re.compile(r"^(?:it|this|that|these|those|they|which|such)\b(?:\s+(?:figures?|data|numbers?|details?))?$|^(?:the\s+)?(?:figures?|data|numbers?|details?|compan(?:y|ies)|bank|insurer|lender|filings?|documents?|management)$", re.I)


def _topic(sentence: str) -> str:
    """What the denied figure is, in the sentence's own words ("the coverage ratio"), or "" when it only says "it". Pure."""
    m = _OF_ACTIVE.search(sentence) or _OF_PASSIVE.search(re.sub(r"^\s*(?:[-*]|\d{1,2}\.)\s+", "", sentence))
    if not m:
        return ""
    o = re.sub(r"^(?:but|and|while|though|although|however|so)\s+", "", m.group("o").strip(" *_"), flags=re.I)
    o = re.split(r"\s+(?:in|for|on|because|as)\s+(?:the|its|this|that|q\d|fy)\b", o, maxsplit=1, flags=re.I)[0].strip()
    return "" if _NO_TOPIC.match(o) or len(o) < 3 or DENIES.search(o) else o[:1].upper() + o[1:]


def settle(text: str, docs: Sequence[Mapping[str, Any]]) -> Tuple[str, int]:
    """A written answer with every claim that a document lacks a figure taken out: a sentence that only says so becomes the exact line, once; a
    sentence that also gives a figure keeps the figure and loses the claim; what was looked for is named where the sentence names it. The documents read are listed under it with their links. Returns
    (text, claims taken out). A table's cell says "not found". Pure: tested."""
    n = 0
    said: set = set()
    out: List[str] = []
    for ln in (text or "").split("\n"):
        if ln.lstrip().startswith("|"):
            cells = ln.split("|")
            for i, c in enumerate(cells):
                if DENIES.search(c) and not _OURS.search(c):
                    cells[i] = " not found " if not re.search(r"\d", c) else re.sub(DENIES, "not found", c)
                    n += 1
            out.append("|".join(cells))
            continue
        kept: List[str] = []
        for s in _SENT.split(ln):
            if not _denial(s):
                kept.append(s)
                continue
            n += 1
            mark = re.match(r"^\s*(?:[-*]|\d{1,2}\.)\s+", s)
            lead = mark.group(0) if mark and not kept else ""
            parts = [p for p in re.split(r";\s+|,\s+(?:but|while|and|though|although|so)\s+|\s+but\s+", s) if not DENIES.search(p) and re.search(r"\d", p)]
            if parts:
                body = re.sub(r"^\s*(?:[-*]|\d{1,2}\.)\s+", "", "; ".join(p.strip() for p in parts).rstrip(".;, "))
                kept.append(lead + body[:1].upper() + body[1:] + ".")
                lead = ""
            what = _topic(s)
            if what.lower() in said or (not what and said):
                continue
            said.add(what.lower())
            kept.append(lead + (f"{what}: " if what else "") + NOT_FOUND)
        if kept or not ln.strip():
            out.append(" ".join(kept))
    if not n:
        return text, 0
    body = "\n".join(out).rstrip()
    if said and docs:
        body += "\n\nDocuments read:\n" + "\n".join(f"- [{doc_name(d)}]({page_link(d)})" if d.get("link") else f"- {doc_name(d)}" for d in docs)
    return body, n


DOCUMENT_WORD = re.compile(r"\b(?:presentation|deck|ppt|results? filing|results? release|press release|filings?|transcript|con ?call|earnings call|documents?)\b", re.I)


def names_document(question: str) -> bool:
    """The question asks for a figure inside a document ("in its investor presentation"). Pure: tested."""
    return bool(DOCUMENT_WORD.search(question or ""))


async def look(conn: Any, symbol: str, question: str, kinds: Sequence[str] = KINDS) -> Tuple[List[Tuple[Measure, List[Hit]]], List[Dict[str, Any]]]:
    """([(measure, hits)], documents read): the measures a question names, searched in the company's documents of the quarter it names, else of
    the newest one. The search runs off the event loop."""
    import asyncio
    from ..kpireg import service as KS
    from .kpicards import period_asked
    asked = measures_asked(question)
    period = period_asked(question)
    end = None
    if period:
        from ..kpireg.deck_results import _qend
        end = _qend(int(period[1]), 2000 + int(period[-2:]))
    docs = await documents(conn, symbol, end, kinds)
    out: List[Tuple[Measure, List[Hit]]] = []
    for m in asked:
        hits = await asyncio.to_thread(search, docs, m, period)
        out.append((m, [h for h in hits if not any(KS._figure_withdrawn({"symbol": symbol, "kpi": m.id, "period_end": _end(h.period), "value": _num(f)[0]})
                                                   for f in h.figures)]))
    return out, docs


def _end(period: str) -> Optional[date]:
    from ..kpireg.deck_results import _qend
    m = re.match(r"Q([1-4]) FY(\d{2})$", period)
    return _qend(int(m.group(1)), 2000 + int(m.group(2))) if m else None


async def document_card(conn: Any, question: str, names: Any, symbols: set) -> Optional[Dict[str, Any]]:
    """A figure asked of one company's document ("What net interest margin does HDFC Bank's presentation give?"): one of the two endings, with no
    model. None when the question names no document, no measure this module knows, or not one company, or asks more than the figure."""
    from . import companies as C
    from .kpicards import OTHER, norm
    if not names_document(question) or not measures_asked(question) or OTHER.search(norm(question)):
        return None
    found = C.find(question, names, symbols, limit=2)
    if len(found) != 1:
        return None
    sym = found[0]
    got, docs = await look(conn, sym, question)
    if not docs:
        return None
    name = next((n for n in [await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", sym)] if n), sym)
    lines = [f"{no_ltd(str(name))} ({sym}): what its filings give for what was asked:"]
    links: List[Dict[str, str]] = []
    missing: List[Measure] = []
    for m, hits in got:
        if hits:
            lines += [found_line(m.name, h) for h in hits] + [x for x in (both_line(hits),) if x]
            links += hit_links(hits)
        else:
            missing.append(m)
            lines.append(f"- {m.name}: {NOT_FOUND}")
    if missing:
        read, more = read_list(docs, missing)
        lines += ["Documents read:"] + read
        links += more
    return {"kind": "kpi", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}] + links,
            "sources": ["search_documents"], "shared": False, "subject": {"kind": "company", "id": sym}}


def docs_of(reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> List[Dict[str, Any]]:
    """The documents an answer itself read with read_company_document, for the list under "I could not find this", when the kept pages give none.
    Pure: tested."""
    import json
    from .disclosed import KIND_NAME
    out: Dict[str, Dict[str, Any]] = {}
    for n, a, text in reads:
        if n != "read_company_document":
            continue
        try:
            d = (json.loads(text if isinstance(text, str) else "") or {}).get("data") or {}
            filed = date.fromisoformat(str(d.get("filed"))[:10]) if d.get("filed") else None
        except (TypeError, ValueError, AttributeError):
            continue
        if isinstance(d, dict) and d.get("link"):
            kind = KIND_NAME.get(str(d.get("document") or a.get("document") or ""), str(d.get("document") or "filing"))
            out.setdefault(str(d["link"]), {"link": d["link"], "kind": kind[:1].upper() + kind[1:], "title": d.get("title"), "filed": filed,
                                            "pages": [""] * int(d.get("pages") or 1)})
    return list(out.values())


async def checked(pool: Any, question: str, text: str, symbols: Sequence[str], read: Sequence[Mapping[str, Any]] = ()) -> Tuple[str, List[Dict[str, str]]]:
    """A written answer before it is shown: when it says a company's document does not give a figure, the documents are searched once more. Found:
    the claim goes and the figure is given with its page. Not found: the exact line and the documents read. Any other answer comes back as it
    is, with nothing read. Returns (text, page links to add)."""
    if not symbols or not denies(text):
        return text, []
    async with pool.acquire() as conn:
        got, docs = await look(conn, symbols[0], question)
    docs = docs or list(read)
    lines = [x for m, hits in got for x in [found_line(m.name, h) for h in hits] + ([both_line(hits)] if len(hits) > 1 else [])]
    hits = [h for _, hs in got for h in hs]
    if got and all(hs for _, hs in got):                   # every figure asked is printed after all
        body, _ = settle(text, [])
        body = "\n".join(x for x in (re.sub(rf"(?:(?<=[.!?]\s)|(?<=[-*]\s)|^)[^.!?\n]*?{re.escape(NOT_FOUND)}", "", ln).rstrip() for ln in body.split("\n"))
                         if x not in ("-", "*")).strip()
        return "\n".join(lines) + ("\n\n" + body if body else ""), hit_links(hits)
    body, _ = settle(text, docs)
    return ("\n".join(lines) + "\n\n" + body if lines else body), hit_links(hits) + read_list(docs, [m for m, hs in got if not hs])[1]
