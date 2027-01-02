"""Page-company cards (B3, 22 Dec 2026; OWN-AI's handover from B3's launch run on the question bank): a question that names no company, asked on
a company's page (card_for's page_symbol, the same body.symbol the data answer uses), about figures FinLit holds only for a company:

  - dividends (COM-38 "What is the dividend yield and payout history?"): the yield, the payout now and by year, the dividend per share by year;
  - the 52-week range (COM-43 "How volatile is the stock (beta, 52-week range) compared with the market?"): the range and the price, and plainly
    that FinLit does not hold the stock's beta or its moves against the market;
  - insider trades (COM-32 "Have insiders bought or sold shares recently?"): the latest trades as filed (SEBI Form C and takeover-code filings);
  - institutions (COM-31 "Have FIIs or mutual funds been buying or selling this stock?"): what foreign and domestic institutions hold, with the
    change over the quarter and the year, and that mutual funds are part of the domestic institutions in the pattern FinLit holds;
  - the dates (COM-37 "When are the next results, and what is the record date for the dividend?"; B3, 22 Dec 2026, the coordinator's (a)): the
    next board meeting for results from FinLit's results calendar (the provider's calendar of exchange announcements, as the Results calendar and
    the company report's next-results line read it), and the record date from the company's own exchange filings (the words the Week ahead reads,
    myinvest/week.record_event). What is not announced is said plainly; a date is never guessed.

These data exist only for a company, so the page's company is meant even where routing.off_company reads the question as a field question; a
question that names an index, a fund or the market as its subject, or asks more than the figures (why, should, will ...), gets no card. Which
funds hold the most (a fund-level list) and the promoter pledge (the holding card, task #868) are not these cards: None, and the ladder goes on. Every line with its source and date; describes, never advises. Pure helpers tested in tests/test_page_cards.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text, fmt_unit, time_ist
from . import companies as C

# What management said on its last earnings call (COM-29 "What did management say about demand on the last earnings call?"): the call is the
# company's, so the question need not point at the stock; the topic picks the section of FinLit's checked article of the call.
CALL = re.compile(r"\b(?:earnings|conference|analysts?'?|investors?'?|results?|quarterly|last|latest|recent|the|its) calls?\b|\bcon-?calls?\b")
SAID = re.compile(r"\b(?:say|said|says|saying|comment\w*|tell|told|talk\w*|speak\w*|spoke|mention\w*|discuss\w*|highlight\w*|views? on|commentary)\b")
TOPICS = (("demand", re.compile(r"\bdemand\b|\bofftake\b|\bconsumption\b|\bpricing\b|\bprices?\b|\bvolumes?\b|\border (?:inflows?|book)\b")),
          ("guidance", re.compile(r"\bguidance\b|\boutlook\b|\bgrowth target\w*\b")),
          ("margins", re.compile(r"\bmargins?\b|\bcosts?\b")),
          ("capex", re.compile(r"\bcapex\b|\bcapacity\b|\bnew products?\b|\bexpansion\b")),
          ("risks", re.compile(r"\brisks?\b|\bchallenges?\b|\bheadwinds?\b")))
TOPIC_WORDS = {"demand": "demand", "guidance": "guidance and the outlook", "margins": "margins and costs", "capex": "capex and capacity",
               "risks": "risks and challenges"}
# A guidance point that speaks of demand (the promise tracker's own section) is part of what management said about demand.
DEMAND_WORDS = re.compile(r"\bdemand\b|\bofftake\b|\bconsumption\b|\bvolumes?\b|\border (?:inflows?|book)\b", re.I)


NOT_CALL = re.compile(r"\bwhy\b|\bshould\b|\bgood\b|\bbad\b|\bworth\b|\bsafe\b|\bbuy\b|\bsell\b|\bbelieve\b|\btrust\w*\b|\bcredib\w*\b|"
                      r"\btrue\b|\bright\b|\bwrong\b|\bmislead\w*\b|\bbetter\b|\bworse\b")


# Many companies' calls (M6-24 "the top three FMCG companies ... in their latest earnings calls"): not the page's company.
MANY_CALLS = re.compile(r"\bcompanies\b|\bcalls\b|\bcon-?calls\b|\btop (?:two|three|four|five|ten|\d+)\b|\bpeers?\b|\bsectors?\b|\bindustry\b|"
                        r"\bindustries\b|\bwhich\b")


# What management gives in its calls, asked without the word "call" (B3, item 2 of B3's no-card list: EST-16 "What guidance did management give
# for revenue and margins?", COM-17 "What is the company's capex plan for the next three years, and how will it be funded?", COM-41 "What are
# the main risks to this company's business?"): the same checked call article.
MGMT_ASK = re.compile(r"\bwhat guidance\b|\bguidance (?:did|has|does) (?:the )?(?:management|company|it) (?:give|given|gave|have)\b|"
                      r"\bmanagement'?s? guidance\b|\b(?:capex|capital expenditure|expansion) plans?\b|"
                      r"\b(?:main |key |biggest )?risks to (?:this|the|its) (?:company'?s? )?business\b|\brisks (?:management|the company) (?:sees?|named|flagged)\b")
FUNDING = re.compile(r"\bfund(?:ed|ing|s)?\b|\bdebt\b|\bborrow\w*\b|\baccruals?\b|\bequity\b|\bcash\b|\brais\w*\b|\bqip\b|\brights issue\b", re.I)


# Not the page company's management: a regulator, the government or a central bank (B3's check layer, 22 Dec 2026: "What guidance did the RBI
# give on rates?" took the call card).
NOT_MGMT = re.compile(r"\brbi\b|\bsebi\b|\birdai\b|\bpfrda\b|\bgovernment'?s?\b|\bregulators?'?s?\b|\bgovernor\b|\bfinance minist\w*\b|"
                      r"\bministry\b|\bminister\b|\bfed\b|\bfederal reserve\b|\bcentral bank\b|\becb\b|\bimf\b|\bworld bank\b")


# The subject and the period (B3's sector probe, 22 Dec 2026, across banks, NBFCs, IT, pharma, cement, autos, insurance, FMCG and metals): a card
# that shows the latest figures never answers a question about a past period; no card answers for the member's own money, a regulator or the
# government, or a related company (a parent, a subsidiary). History cards (a ratio's trend, P/E against its own past) take a past span.
PAST_PERIOD = re.compile(r"\b(?:19|20)\d{2}\b|\bfy ?'?\d{2}\b|\bq[1-4] ?fy ?'?\d{2}\b|\b(?:last|previous|past) (?:year|quarter|fiscal|financial year)\b|"
                         r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2}) (?:years?|quarters?) ago\b|\byears? ago\b")
MEMBER = re.compile(r"\bmy\b|\bmine\b|\b(?:do|did|have|had|am|can|should|could) i\b|\bi (?:have|hold|own|bought|sold|am|did|owe|need)\b")
RELATED = re.compile(r"\bparent\b|\bsubsidiar\w*\b|\bholding company\b|\bgroup compan\w*\b|\bsister compan\w*\b|\bjoint venture\b|\bassociates?\b")


def wrong_subject(question: str, history: bool = False) -> bool:
    """True when a card must not answer: the member's own money, a regulator or the government, a related company, or (for a card that shows the
    latest figures, history False) a past period. Pure: tested."""
    q = norm(question)
    return bool(MEMBER.search(q) or NOT_MGMT.search(q) or RELATED.search(q) or (not history and PAST_PERIOD.search(q)))


def call_topics(question: str) -> List[str]:
    """The sections (at most two, in TOPICS order) a question about what management said in its last call asks for: 'demand', 'guidance',
    'margins', 'capex', 'risks'; [] when it is not such a question. Pure: tested."""
    q = norm(question)
    if re.search(r"\bcall options?\b|\bcall writ\w*\b|\bput\b", q) or NOT_MGMT.search(q):
        return []
    if not (CALL.search(q) and SAID.search(q)) and not MGMT_ASK.search(q):
        return []
    return [topic for topic, rx in TOPICS if rx.search(q)][:2]


def call_topic(question: str) -> Optional[str]:
    """The first section asked (call_topics), or None. Pure: tested."""
    t = call_topics(question)
    return t[0] if t else None


KINDS = (
    ("insiders", re.compile(r"\binsiders?\b|\binsider (?:trades?|trading|buying|selling)\b|\b(?:promoters?|directors?|management) (?:have )?(?:bought|sold|"
                            r"buying|selling)\b")),
    ("holders", re.compile(r"\b(?:fiis?|fpis?|foreign (?:institutions?|investors?|portfolio investors?)|diis?|domestic institutions?|mutual funds?|"
                           r"institutions?|institutional investors?)\b.*\b(?:buy\w*|sell\w*|bought|sold|stake|holding|holds?|added|cut|increas\w*|"
                           r"decreas\w*|own|owns|owned)\b")),
    ("range52", re.compile(r"\b52[- ]?(?:week|wk)s?\b|\bvolatil\w*\b|\bbeta\b|\b(?:1|one)[- ]year (?:high|low|range)\b")),
    ("dividends", re.compile(r"\bdividends?\b|\bpayout(?: ratio| history)?\b")),
)
# Not these cards: a fund-level list, the promoter's pledge (the holding card), or asks beyond the figures.
NOT = re.compile(r"\bwhich (?:mutual )?funds?\b|\bpledg\w*\b|\bpromoter holding\b|"
                 r"\bwhy\b|\bshould\b|\bwill\b|\bwould\b|\bforecast\w*\b|\bexpect\w*\b|\btarget\b|\bgood\b|\bbad\b|\bworth\b|\bsafe\b|\brisk\w*\b")
# The dates (COM-37 "When are the next results, and what is the record date for the dividend?"): the next board meeting for results, and a
# record date. "When will ..." asks for a date, so `will` does not stop these as it stops the figures above; a view of the results does.
DATES = re.compile(r"\bnext (?:quarterly |q[1-4] )?results?\b|\bresults? date\b|\bwhen\b.*\bresults? day\b|\bwhen (?:are|is|will|do|does)\b.*\bresults?\b|"
                   r"\bboard meeting\b.*\bresults?\b|\brecord dates?\b|\bbook closure\b")
ASKS_RECORD = re.compile(r"\brecord dates?\b|\bbook closure\b")
NOT_DATES = re.compile(r"\bwhy\b|\bshould\b|\bgood\b|\bbad\b|\bworth\b|\bsafe\b|\brisk\w*\b|\btarget\b|\bforecast\w*\b|\bestimat\w*\b|\bbeat\b|"
                       r"\bmiss\b|\bconsensus\b|\boptions?\b|\bimpl\w*\b|\bmoves?\b|\bguidance\b|\bexpect\w*\b|\bwhat (?:will|would)\b|\bhow (?:will|would)\b|\bwill (?:the |its )?results? be\b")
# Dates of many companies or of the market (the results calendar's own page), or what a record date is (the Glossary).
DATES_ELSEWHERE = re.compile(r"\bcompanies\b|\bwhich (?:stocks|companies)\b|\bthis week\b|\bnext week\b|\btoday\b|\btomorrow\b|\bseason\b|"
                             r"\bnifty\b|\bsensex\b|\bindex\b|\betfs?\b|\bmutual funds?\b|\btax\w*\b|\bwhat is an?\b|\bmeans?\b|\bmeaning\b|\bdefin\w*\b")
# A subject other than the page's company: an index, a fund, the market as such, many stocks, tax or rules.
ELSEWHERE = re.compile(r"\b(?:nifty|sensex|bank nifty|index|indices|etfs?|the market's|market's|which stocks|stocks hit|this month|last month|"
                       r"taxed|tax|taxes|taxation|tds|reits?|invits?|rules?|regulations?|law|what is an?|how is it different)\b")
# The question points at one stock: the page's (holders and the 52-week range need it; dividends and insider trades are a company's anyway).
POINTS = re.compile(r"\b(?:this|the) (?:stock|share|company|business)\b|\bits\b|\bit\b")


# A name FinLit's index does not resolve on its own ("Adani's", "Tata's", "HDFC's"): a capitalised possessive other than the page's own words
# ("the company's", "the bank's", "its") names another subject, so the page's company never answers it (B3's check layer, 22 Dec 2026).
# "What's", "Who's", "Here's" are not a company's name (B3's launch pass, 23 Dec 2026: "What's its 52-week range?" on a page got no card).
OTHER_NAME = re.compile(r"\b(?!(?:It|Its|The|This|That|Company|Bank|Lender|Business|Stock|Management|Board|Group|What|Who|Where|When|How|Why|"
                        r"Which|There|Here|Let)(?:'|’))[A-Z][A-Za-z&.\-]+(?:'s|’s)(?=\s|$|[?,.!])")


def norm(question: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%&'\- ]+", " ", (question or "").lower().replace("’", "'")).split())


# A ratio's trend over the years (B3, item 4 of B3's no-card list: COM-13 "What is the company's ROCE trend over 10 years?") and whether the
# company turns its profit into cash (item 3: COM-16 "Does the company turn its profit into cash? Compare free cash flow with net profit."),
# from the company report's own yearly figures (the ratios hold the last ten financial years); the years held are always said.
TREND = re.compile(r"\btrend\w*\b|\bover (?:the )?(?:last |past )?(?:\d{1,2}|two|three|five|seven|ten|fifteen) years\b|\bby year\b|\beach year\b|"
                   r"\byear by year\b|\byear on year history\b|\bhistory\b|\bhistorical\w*\b|\bover the years\b")
CASH = re.compile(r"\bturns? (?:its |their )?(?:net )?profits? into cash\b|\bprofits? (?:into|to) cash\b|\bcash conversion\b|\bcfo (?:to|/|vs) pat\b|"
                  r"\bfree cash flow (?:with|to|vs|versus|against|compared with) (?:its )?(?:net )?profit\b|\bcash flow (?:with|to|vs|versus|against) (?:net )?profit\b")
NUMBERS = {"two": 2, "three": 3, "five": 5, "seven": 7, "ten": 10, "fifteen": 15}
CASH_KEYS = ("cfo_to_pat", "fcf_to_pat")
CASH_LABELS = {"cfo_to_pat": "Cash from operations as a share of net profit (CFO / PAT)", "fcf_to_pat": "Free cash flow as a share of net profit (FCF / PAT)"}
LENDER_CASH_WHY = ("not shown for a bank or finance company: its operating cash flow moves with its deposits and loans, so FinLit's company report "
                   "leaves cash conversion out")


def trend_metric(question: str) -> Optional[str]:
    """The one ratio of the company report a trend question asks for (the figures card's words for it), or None. Pure: tested."""
    from . import cards
    q = f" {C.norm(question)} "
    found = []
    for phrase, key in cards._PHRASES:
        if cards.WHERE.get(key) == "ratios" and f" {phrase} " in q:
            found.append(key)
            q = q.replace(f" {phrase} ", " ")
    found = list(dict.fromkeys(found))
    return found[0] if len(found) == 1 else None


def years_asked(question: str) -> Optional[int]:
    m = re.search(r"\bover (?:the )?(?:last |past )?(\d{1,2}|two|three|five|seven|ten|fifteen) years\b", norm(question))
    if not m:
        return None
    return int(m.group(1)) if m.group(1).isdigit() else NUMBERS[m.group(1)]


# What the annual report and the results filing say (B3, item 9 of B3's no-card list): COM-19 "What are the contingent liabilities, and are
# any of them material?", COM-27 "Are there related-party transactions worth knowing about?", COM-28 "Has the auditor resigned or qualified the
# accounts recently?". The checked article's own section, quoted word for word and re-checked on its page, plus the exchange filings of the kind
# (an auditor's change, the half-yearly related-party disclosure). Whether something is "material" or "worth knowing" is never judged.
DOCS = (("contingent", re.compile(r"\bcontingent liabilit\w*\b"), ("Annual report",), "contingent liabilities"),
        ("related_parties", re.compile(r"\brelated[- ]party (?:transactions?|dealings|deals)\b|\brelated parties\b|\brpts?\b"), ("Annual report",),
         "related-party transactions"),
        ("auditor", re.compile(r"\bauditors?\b.*\b(?:resign\w*|qualif\w*|opinion|emphasis|changed?|quit|left|modified|adverse|disclaim\w*)\b|"
                               r"\b(?:resign\w*|qualif\w*|modified|adverse) .*\bauditors?\b|\baudit (?:opinion|qualification|report)\b"),
         ("Results filing", "Annual report"), "the auditor"))
NOT_DOC = re.compile(r"\bwhy\b|\bshould\b|\bbuy\b|\bsell\b|\bsafe\b|\bgood\b|\bbad\b|\bwhat is an?\b|\bwhat are\b(?= related| contingent liabilities mean)|"
                     r"\bmeans?\b|\bmeaning\b|\bdefin\w*\b|\brules?\b|\bregulations?\b|\bsebi\b|\bnifty\b|\bcompanies\b|\bwhich\b")
DOC_LINES = {"auditor": ("Auditor change",), "related_parties": ("Related party",)}


def doc_ask(question: str) -> Optional[Tuple[str, Tuple[str, ...], str]]:
    """(section, document kinds, words) for a question about what the annual report or results filing says on contingent liabilities,
    related-party transactions or the auditor; None otherwise. Pure: tested."""
    q = norm(question)
    if not q or NOT_DOC.search(q) or ELSEWHERE.search(q):
        return None
    for sec, rx, kinds, words in DOCS:
        if rx.search(q):
            return sec, kinds, words
    return None


def asks_holders(question: str) -> bool:
    """Institutions' holding of a company asked (FIIs, DIIs, mutual funds: their stake, buying or selling), whoever the company is: the page's
    ("this stock", page_card) or one named (cards.holders_card, B3 23 Dec 2026). Never a list of funds, a pledge, a market-wide flow, a month's
    trades, a view or the member's own. Pure: tested."""
    q = norm(question)
    if not q or NOT.search(q) or ELSEWHERE.search(q) or wrong_subject(question):
        return False
    return bool(dict(KINDS)["holders"].search(q))


def doc_first(question: str) -> bool:
    """On a company page, the company's own documents before the Glossary: a document question pointing at the company ("What are the
    contingent liabilities?", "its", "their"); a definition ("What are contingent liabilities?") stays the Glossary card (B3's launch pass,
    23 Dec 2026). Pure: tested."""
    return asks_page(question) == "doc" and bool(re.search(r"\b(?:its|their|the|this)\b", norm(question)))


def asks_page(question: str) -> Optional[str]:
    """The page card a question asks for, or None: never for another period (but a trend's span), the member, a regulator or a related company.
    Pure: tested."""
    kind = _asks_page(question)
    return kind if kind and not wrong_subject(question, history=kind == "trend") else None


def _asks_page(question: str) -> Optional[str]:
    """The page card a question asks for: 'dates', 'call', 'dividends', 'range52', 'insiders' or 'holders', or None. Pure: tested."""
    q = norm(question)
    if q and DATES.search(q):
        return "dates" if not NOT_DATES.search(q) and not DATES_ELSEWHERE.search(q) else None
    if q and call_topics(q):       # what was said, forward words and all; a judgement of it is not this card
        return "call" if not NOT_CALL.search(q) and not ELSEWHERE.search(q) and not MANY_CALLS.search(q) else None
    if q and doc_ask(q):           # what the documents say: "worth knowing" or "material" is quoted around, never judged
        return "doc"
    if not q or NOT.search(q) or ELSEWHERE.search(q):
        return None
    # the company's cash, pointed at ("its", "the company"); "my profits" are the member's own (B3's check layer, 22 Dec 2026)
    if CASH.search(q) and re.search(r"\bits\b|\b(?:the|this) (?:company|business|stock|bank|firm)'?s?\b", q) and not re.search(r"\bi\b|\bmy\b|\bme\b", q):
        return "cash"
    for kind, rx in KINDS:
        if rx.search(q):
            if kind in ("holders", "range52") and not POINTS.search(q):
                return None
            if kind == "insiders" and not re.search(r"\bshares?\b|\bstock\b|\bits\b|\bthe company\b", q):
                return None
            return kind
    # the company named by "its", "the company's" or "this stock": a bare "it" may be the ratio ("what is ROCE and how has it trended?")
    if TREND.search(q) and trend_metric(q) and re.search(r"\bits\b|\b(?:the|this) (?:company|bank|stock|business|lender)'?s?\b", q):
        return "trend"
    return None


def _day(iso: Any) -> str:
    from datetime import date
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def _updated(env: Dict[str, Any]) -> str:
    return _day(((env or {}).get("meta") or {}).get("generatedAt"))


def _rs(v: float) -> str:
    return "₹" + fmt_unit(float(v))


def dividends_lines(ratios: Dict[str, Any], events: Dict[str, Any]) -> List[str]:
    """The yield, the payout now and in earlier years, and the dividend per share by financial year. Pure: tested."""
    lines = []
    up_r, up_e = _updated(ratios), _updated(events)
    src_r = "FinLit company report, ratios" + (f" · updated {up_r}" if up_r else "")
    lat = (ratios or {}).get("latest") or {}
    y = lat.get("dividend_yield") or {}
    if isinstance(y.get("value"), (int, float)):
        lines.append(f"- Dividend yield: {y['value']:g}% ({y.get('period') or 'latest'}) [{src_r}]")
    p = lat.get("dividend_payout") or {}
    if isinstance(p.get("value"), (int, float)):
        hist = (ratios or {}).get("history") or {}
        per, vals = hist.get("periods") or [], (hist.get("rows") or {}).get("dividend_payout") or []
        earlier = [f"{a} {b:g}%" for a, b in zip(per, vals) if isinstance(b, (int, float)) and a != p.get("period")]
        lines.append(f"- Dividend payout: {p['value']:g}% ({p.get('period') or 'latest'})" + (f"; earlier years {', '.join(earlier[-6:])}" if earlier else "")
                     + f" [{src_r}]")
    d = (events or {}).get("dividendsByFY") or {}
    per, dps = d.get("periods") or [], d.get("dps") or []
    pairs = [f"{a} ₹{b:g}" for a, b in zip(per, dps) if isinstance(b, (int, float))]
    if pairs:
        basis = str(d.get("basis") or "").strip()
        lines.append(f"- Dividend per share by financial year: {', '.join(pairs[-6:])}" + (f" ({basis[0].lower() + basis[1:]})" if basis else "")
                     + " [FinLit company report, dividends" + (f" · updated {up_e}" if up_e else "") + "]")
    return lines


def range_of(stock: Any) -> Tuple[Optional[float], Optional[float], bool]:
    """(52-week high, low, whether they come from the share's own daily closes). The quote's own two stay first. A share the provider calls by
    another share's code (GATECH, GATECHDVR, JISLDVREQS) has none in its quote on purpose (task #936): then the report's range52, the year of its
    own closes. A quote with only one of the two stays as it is: a high from trades is not set beside a low from closes. Pure: tested."""
    def num(v: Any) -> Optional[float]:
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    s = stock if isinstance(stock, dict) else {}
    q, r = s.get("quote") or {}, s.get("range52") or {}
    hi, lo = num(q.get("high52")), num(q.get("low52"))
    if hi is not None or lo is not None:
        return hi, lo, False
    hi, lo = num(r.get("high")), num(r.get("low"))
    return hi, lo, hi is not None or lo is not None


def range52_lines(stock: Dict[str, Any], question: str) -> List[str]:
    """The 52-week range and the price from the quote; beta and the moves against the market said plainly not held. Pure: tested."""
    from datetime import datetime
    q = (stock or {}).get("quote") or {}
    hi, lo, closes = range_of(stock)
    px = q.get("price")
    if hi is None or lo is None:
        return []
    when = q.get("asOf")
    try:
        t = datetime.fromisoformat(str(when).replace("Z", "+00:00")) if when else None
    except ValueError:
        t = None
    stamp = f"{day_text(t.date())}, {time_ist(t)}" if t and t.tzinfo else _day(when)
    lines = [f"- 52-week range{' (daily closing prices)' if closes else ''}: {_rs(lo)} to {_rs(hi)}" + (f"; price {_rs(px)}" if isinstance(px, (int, float)) else "") + (" [FinLit company report, price history; FinLit quote" if closes else " [FinLit quote")
             + (f" · {stamp}" if stamp else "") + "]"]
    n = norm(question)
    if re.search(r"\bbeta\b|\bvolatil\w*\b|\bmarket\b", n):
        lines.append("- Beta, and the stock's moves against the market: not held by FinLit, so not shown [FinLit company report]")
    return lines


def insider_lines(ins: Dict[str, Any], most: int = 5) -> List[str]:
    """The latest insider and takeover-code trades as filed, newest first. Pure: tested."""
    out = []
    for r in ((ins or {}).get("rows") or [])[:most]:
        verb = {"buy": "bought", "sell": "sold"}.get(str(r.get("direction") or "").lower(), str(r.get("direction") or "traded").lower())
        sh = r.get("shares")
        bits = [f"{_day(r.get('tradeTo') or r.get('filed'))}: {r.get('person') or 'An insider'}" + (f" ({r['category']})" if r.get("category") else "")
                + f" {verb}" + (f" {fmt_unit(float(sh)).removesuffix('.00')} shares" if isinstance(sh, (int, float)) else "")]
        if isinstance(r.get("valueRs"), (int, float)):
            bits.append(fmt_unit(float(r["valueRs"]) / 1e7, "Cr"))
        if r.get("mode"):
            bits.append(str(r["mode"]))
        line = ", ".join(bits)
        if isinstance(r.get("beforePct"), (int, float)) and isinstance(r.get("afterPct"), (int, float)):
            line += f"; holding {r['beforePct']:g}% to {r['afterPct']:g}%"
        out.append(f"- {line} [{r.get('formName') or 'Exchange filing'}, filed {_day(r.get('filed'))}]")
    return out


def holder_lines(own: Dict[str, Any], question: str) -> List[str]:
    """Foreign and domestic institutions' share of the company, with the change over the quarter and the year; mutual funds named as part of
    the domestic institutions. Pure: tested."""
    per = (own or {}).get("periods") or []
    series = (own or {}).get("series") or {}
    latest = {x.get("key"): x for x in (own or {}).get("latest") or [] if isinstance(x, dict)}
    as_of = (own or {}).get("asOf") or (per[-1] if per else "")
    out = []

    def move(d: float) -> str:
        return f"{'up' if d > 0 else 'down'} {abs(d):.2f} points" if abs(d) >= 0.005 else "unchanged"
    for key in ("fii", "dii"):
        x, s = latest.get(key), series.get(key) or []
        if not x or not isinstance(x.get("value"), (int, float)):
            continue
        parts = [f"{x['label']}: {x['value']:g}% of the shares ({as_of})"]
        if len(s) >= 2 and len(per) >= 2 and isinstance(s[-1], (int, float)) and isinstance(s[-2], (int, float)):
            parts.append(f"{move(s[-1] - s[-2])} from {per[-2]}")
        if isinstance(x.get("change1yPts"), (int, float)):
            parts.append(f"{move(float(x['change1yPts']))} in a year")
        out.append("- " + parts[0] + (", " + " and ".join(parts[1:]) if len(parts) > 1 else "") + f" [FinLit shareholding pattern · {as_of} filing]")
    if out and re.search(r"\bmutual funds?\b", norm(question)):
        out.append("- Mutual funds are part of the domestic institutions; the shareholding pattern FinLit holds does not show them on their own "
                   "[FinLit shareholding pattern]")
    return out


# The page company's own KPIs (B3, 22 Dec 2026, item 1 of B3's no-card list: BNK-08 "What is the bank's CASA ratio, and why does it matter?",
# BNK-09 "How much capital does the bank hold above the minimum (CRAR, CET1)?"): the KPI card (ask/kpicards.py) for the page's company. Two
# extra asks are taken out before the KPI card's own check and answered from the registry: how the KPI is read ("why does it matter"), and the
# minimum (quoted from the Glossary where it holds it, with the margin a plain subtraction; else said plainly not held). "How much capital does the bank hold" is not "hold" as in buy, sell or hold.
KPI_WHY = re.compile(r"\b(?:and )?(?:why (?:does|do) (?:it|they|this|that) matter|why (?:is|are) (?:it|they|this|that) important|why it matters|"
                     r"what does (?:it|this|that) tell (?:me|us)|why does it count)\b")
KPI_MIN = re.compile(r"\b(?:above|over|beyond|against|versus|vs|compared with) (?:the )?(?:regulatory |rbi'?s? |rbi |required )?minimum\b")
KPI_HOLD = re.compile(r"\bhow much (?:capital|cushion) (?:does|do) (?:the bank|the company|it|they) (?:hold|have|keep)\b")
CAPITAL = ("car", "cet1")
# The KPI must be the page company's: the question points at it, and asks nothing the figures do not answer (guidance, what the growth comes
# from, a BRSR disclosure) about nothing else (a fund, a country, the economy).
POINTS_KPI = re.compile(r"\b(?:the|this) (?:bank|company|lender|nbfc|business|stock|firm)(?:'s)?\b|\bits\b")
NOT_KPI = re.compile(r"\bguid\w*\b|\bcoming from\b|\bdriven by\b|\bbreakdown\b|\bsplit\b|\bbrsr\b|\bdisclos\w*\b|\bfunds?\b|\bgdp\b|"
                     r"\bindia'?s?\b|\bus\b(?! (?:revenue|sales|business|generics?|market|formulations?))|\bchina'?s?\b|\beurope\b|\bcountry\b|\beconomy\b|\bgovernment\b")


def asks_page_kpi(question: str) -> Optional[Tuple[str, bool, bool]]:
    """(the question without the extra asks, why asked, minimum asked) for a KPI question the KPI card can take for the page's company, or None:
    no KPI word, a ranking or comparison across companies, a view, a definition. Pure: tested."""
    from . import kpicards as KC
    q = norm(question)
    if not q or wrong_subject(q):
        return None
    why = bool(KPI_WHY.search(q))
    rest = KPI_WHY.sub(" ", q)
    minimum = bool(KPI_MIN.search(rest))
    rest = KPI_HOLD.sub(" capital ", KPI_MIN.sub(" ", rest))
    rest = " ".join(rest.replace(",", " ").split())
    if not KC.asks_kpi(rest) or KC.RANK.search(rest) or KC.CROSS.search(rest) or ELSEWHERE.search(rest) or re.search(r"\bwhich\b", rest):
        return None
    if not POINTS_KPI.search(q) or NOT_KPI.search(rest):
        return None
    return rest, why, minimum


async def kpi_page_card(store: Any, sym: str, rest: str, why: bool, minimum: bool) -> Optional[Dict[str, Any]]:
    """The KPI card for the page's company (filed values only; None when any KPI asked has none), with the registry's reading and the plain
    minimum line when asked."""
    from ..kpireg import registry as R
    from ..kpireg import service as KS
    from . import kpicards as KC
    async with store.pool.acquire() as conn:
        c = await conn.fetchrow("SELECT industry, basic_industry FROM company_classification WHERE symbol = $1", sym)
        ind = R.for_classification(c["industry"], c["basic_industry"]) if c else None
        if ind is None:
            return None
        asked = KC.kpis_asked(rest, ind.kpi_ids)
        if not asked or (minimum and not set(asked) & set(CAPITAL)):
            return None
        block = await KS.company_table(conn, sym)
        card = KC.card(block, asked, await KC.second_reads(conn, sym, block, asked, KC.period_asked(rest)))
    if card is None:
        return None
    extra = []
    defs = {k.id: k for k in ind.kpis}
    if why:
        extra += [f"- Why it matters, as FinLit reads it: {defs[k].read} [FinLit KPI registry: {defs[k].name}]" for k in asked if defs[k].read]
    if minimum:
        extra += minimum_lines(asked, (block or {}).get("company") or {}, defs)
    return dict(card, text="\n".join([card["text"]] + extra)) if extra else card


# The coordinator (22 Dec 2026): the regulatory minimum is quoted only where FinLit already holds it with its source, and the margin is a plain
# subtraction; never a number from memory. The Glossary's capital adequacy entry holds RBI's minimum (its "how"); its judging words are left out.
GLOSSARY_MIN = {"car": ("capital adequacy ratio", re.compile(r"RBI requires[^;.]*?(\d+(?:\.\d+)?)%[^;.]*"))}


def minimum_lines(asked: Sequence[str], row: Dict[str, Any], defs: Dict[str, Any]) -> List[str]:
    """For each capital KPI asked: the minimum as the FinLit Glossary words it, with the filed ratio's distance from it as a plain subtraction;
    plainly not held where the Glossary does not hold it. Pure: tested."""
    from . import kpicards as KC
    from .cards import GLOSSARY_SOURCE, term_of
    out = []
    for k in [x for x in asked if x in CAPITAL]:
        name = defs[k].name if k in defs else k
        got = None
        if k in GLOSSARY_MIN:
            word, rx = GLOSSARY_MIN[k]
            t = term_of(word) or {}
            got = rx.search(str(t.get("how") or ""))
        if not got:
            out.append(f"- {name}, the minimum: not held in FinLit's Glossary or KPI registry, so how far the ratio is above it is not worked out "
                       f"here [FinLit KPI registry]")
            continue
        cells = KC._filed(row, k)
        line = f"- {name}, the minimum: “{got.group(0).strip()}” [{GLOSSARY_SOURCE}: {t.get('term')}]"
        if cells and isinstance(cells[0].get("value"), (int, float)):
            v, m = float(cells[0]["value"]), float(got.group(1))
            about = "about " if re.search(r"\babout\s+" + re.escape(got.group(1)), got.group(0)) else ""   # never more exact than its source
            line += (f"; {cells[0]['quarter']}'s {cells[0]['valueText']} less that {about}{m:g}% is {about}{v - m:+.1f} percentage points, a plain "
                     f"subtraction [FinLit KPI registry; {GLOSSARY_SOURCE}]")
        out.append(line)
    return out


RESULTS_SRC = "FinLit results calendar, board meetings for results as announced to the exchanges"
RECORD_BACK = 120     # days of the company's exchange filings read for a record date (a final dividend's record date is filed weeks ahead)
RECORD_CATEGORIES = ("Record Date", "Dividend")


def results_line(nxt: Any, last: Any) -> str:
    """The next board meeting for results, or plainly that none is announced (with the last one held). Pure: tested."""
    if nxt:
        return f"- Next results: board meeting on {_day(nxt)} [{RESULTS_SRC}]"
    return ("- Next results: no date announced yet" + (f"; the last board meeting for results was on {_day(last)}" if last else "") + f" [{RESULTS_SRC}]")


def record_lines(rows: Sequence[Dict[str, Any]], today: Any, question: str) -> List[str]:
    """The record date still to come (soonest first), else the most recent one, from the company's exchange filings (newest first); a dividend's
    when the question asks about the dividend. Plainly none when the filings of the last RECORD_BACK days name none. Pure: tested."""
    from ..myinvest.week import record_event
    want_div = bool(re.search(r"\bdividends?\b", norm(question)))
    found = []
    for r in rows:
        ev = record_event(r.get("category") or "", r.get("title") or "", r.get("lead") or "", r["item_date"])
        if not ev or not ev["on"] or not ev["what"].startswith("Record date") or (want_div and ev["what"] != "Record date · dividend"):
            continue
        found.append((ev["on"], ev["what"], r))
    what = "Record date for the dividend" if want_div else "Record date"
    ahead = sorted((x for x in found if x[0] >= today), key=lambda x: x[0])
    if ahead:
        out = []
        for on, ev_what, r in ahead[:2]:
            purpose = "" if want_div or ev_what == "Record date" else f" ({ev_what.split(' · ', 1)[1]})"
            out.append(f"- {what}{purpose}: {_day(on)} [Exchange filing of {_day(r['item_date'])}]")
        return out
    gone = sorted((x for x in found if x[0] < today), key=lambda x: x[0], reverse=True)
    none = f"- {what}: none still to come in the company's exchange filings of the last {RECORD_BACK} days FinLit holds"
    if gone:
        on, _, r = gone[0]
        return [none + f"; the most recent was {_day(on)} [Exchange filing of {_day(r['item_date'])}]"]
    return [none + " [Exchange filings]"]


async def bse_line(store: Any, sym: str) -> List[str]:
    """Task #946: on a company listed only on BSE, up to which day its filings are held, so "none" is never read as "nothing filed"."""
    from ..bsefilings import for_symbols
    b = (await for_symbols(store.pool, [sym])).get(sym)
    return [f"- {b['text']} [Exchange filings]"] if b else []


async def dates_lines(store: Any, sym: str, question: str, today: Any = None) -> List[str]:
    """The next results date and, when asked, the record date, read from feed_items (public: the results calendar and exchange filings)."""
    from datetime import timedelta

    from ..calendars import SOURCE_RESULTS, today_ist
    from ..myinvest.week import FILING_SOURCE
    today = today or today_ist()
    q = norm(question)
    lines: List[str] = []
    async with store.pool.acquire() as conn:
        if re.search(r"\bresults?\b", q):
            nxt = await conn.fetchval("SELECT min(item_date) FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 AND item_date >= $3",
                                      sym, SOURCE_RESULTS, today)
            last = None if nxt else await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 "
                                                        "AND item_date < $3", sym, SOURCE_RESULTS, today)
            lines.append(results_line(nxt, last))
        if ASKS_RECORD.search(q):
            rows = await conn.fetch("SELECT id, item_date, title, lead, category FROM feed_items WHERE symbol = $1 AND source = $2 AND item_date BETWEEN $3 AND $4 "
                                    "AND (category = ANY($5::text[]) OR title ILIKE '%record date%') ORDER BY item_date DESC, id DESC LIMIT 60",
                                    sym, FILING_SOURCE, today - timedelta(days=RECORD_BACK), today, list(RECORD_CATEGORIES))
            lines += record_lines([dict(r) for r in rows], today, question)
            lines += await bse_line(store, sym)
    return lines


CALL_SRC = "FinLit's checked article of the call transcript"
MOST_QUOTES = 5


def topic_words(topics: Any) -> str:
    ts = [topics] if isinstance(topics, str) else list(topics)
    return " and ".join(TOPIC_WORDS[t] for t in ts)


def call_lines(call: Optional[Dict[str, Any]], topic: Any, question: str = "") -> List[str]:
    """What management said on the topic in the last earnings call FinLit has read: the transcript's own words (each point's quote), never the
    article's summary line; for demand, also the guidance points (the promise tracker's section) that speak of demand. Every quote is checked
    again here on its cited page of the transcript (call["pages"], the same normalising as the article's check): a quote not on that page is
    never shown. Plainly none when that call has no such point, or when no call has been read. Pure: tested."""
    from .articles import _norm
    topics = [topic] if isinstance(topic, str) else list(topic)
    words = topic_words(topics)
    if not call:
        return [f"- FinLit has not read an earnings call of this company yet, so there is nothing to quote on {words} [{CALL_SRC}s]"]
    filed = _day(call.get("filed"))
    art = call.get("article") or {}
    secs = art.get("sections") or {}
    pts = [p for t in topics for p in secs.get(t) or []]
    if "demand" in topics:
        pts += [p for p in secs.get("guidance") or [] if DEMAND_WORDS.search(str((p or {}).get("quote") or ""))]
    normed = [_norm(str(t or "")) for t in call.get("pages") or []]
    out, seen = [], set()
    for p in pts:
        quote = " ".join(str((p or {}).get("quote") or "").split()).strip(' "“”')
        if len(quote.split()) < 4 or quote.lower() in seen:
            continue
        seen.add(quote.lower())
        try:
            page = int((p or {}).get("page") or 0)
        except (TypeError, ValueError):
            page = 0
        if not (0 < page <= len(normed) and _norm(quote) in normed[page - 1]):
            continue                                  # not on its cited page: never shown
        out.append(f"- “{quote}” (page {page}) [Call transcript filed {filed}]")
        if len(out) >= MOST_QUOTES:
            break
    if not out:
        return [f"- The last earnings call FinLit has read (transcript filed {filed}) has no point on {words} checked on its page [{CALL_SRC}]"]
    if "capex" in topics and re.search(r"\bfund(?:ed|ing)?\b", norm(question)) and not any(FUNDING.search(x) for x in out):
        out.append(f"- How it is funded: none of these points of that call speaks of it [{CALL_SRC}]")
    return out


async def last_call(store: Any, sym: str) -> Optional[Dict[str, Any]]:
    """The newest call transcript FinLit has a checked article of (the article the promise tracker reads), with its pages' text, or None."""
    import json
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT a.link, a.filed, a.article, d.pages FROM doc_articles a JOIN document_pages d ON d.link = a.link "
                                "WHERE a.symbol = $1 AND a.kind = 'Call transcript' AND a.status = 'ok' AND a.filed IS NOT NULL ORDER BY a.filed DESC LIMIT 1", sym)
    if not r:
        return None

    def js(v: Any, empty: Any) -> Any:
        return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))
    return {"link": r["link"], "filed": r["filed"].isoformat() if hasattr(r["filed"], "isoformat") else r["filed"], "article": js(r["article"], {}),
            "pages": js(r["pages"], [])}


def _years_text(periods: Sequence[str]) -> str:
    return f"{len(periods)} financial year{'s' if len(periods) != 1 else ''}" + (f", {periods[0]} to {periods[-1]}" if len(periods) > 1 else
                                                                                  (f", {periods[0]}" if periods else ""))


def trend_lines(ratios: Dict[str, Any], key: str, asked_years: Optional[int], label: str) -> List[str]:
    """A ratio by financial year from the company report (its last ten), with the years held said, and plainly fewer than asked. Pure: tested."""
    hist = (ratios or {}).get("history") or {}
    per, vals = hist.get("periods") or [], (hist.get("rows") or {}).get(key) or []
    pairs = [(a, b) for a, b in zip(per, vals) if isinstance(b, (int, float)) and a != "TTM"]
    up = _updated(ratios)
    src = "FinLit company report, ratios" + (f" · updated {up}" if up else "")
    if not pairs:
        return [f"- {label}: FinLit's company report holds no yearly figures of it for this company [{src}]"]
    unit = (((ratios or {}).get("latest") or {}).get(key) or {}).get("unit") or ""
    shown = ", ".join(f"{a} {fmt_unit(float(b), unit)}" for a, b in pairs)
    out = [f"- {label} by financial year: {shown} [{src}]", f"- Years held: {_years_text([a for a, _ in pairs])} [{src}]"]
    if asked_years and asked_years > len(pairs):
        out.append(f"- {asked_years} years were asked; FinLit's company report holds {len(pairs)} for this company, so the earlier years are not shown [{src}]")
    return out


def cash_lines(ratios: Dict[str, Any], fin: Dict[str, Any]) -> List[str]:
    """Whether profit turns into cash, as figures only: the report's CFO / PAT and FCF / PAT (latest and by year), and free cash flow beside net
    profit by financial year, with what free cash flow means here and the years held. Pure: tested."""
    out = []
    up = _updated(ratios)
    src_r = "FinLit company report, ratios" + (f" · updated {up}" if up else "")
    lat, hist = (ratios or {}).get("latest") or {}, (ratios or {}).get("history") or {}
    for k in CASH_KEYS:
        v = lat.get(k) or {}
        if not isinstance(v.get("value"), (int, float)):
            continue
        per, vals = hist.get("periods") or [], (hist.get("rows") or {}).get(k) or []
        earlier = [f"{a} {fmt_unit(float(b), v.get('unit') or '%')}" for a, b in zip(per, vals) if isinstance(b, (int, float)) and a not in ("TTM", v.get("period"))]
        out.append(f"- {CASH_LABELS[k]}: {fmt_unit(float(v['value']), v.get('unit') or '%')} ({v.get('period') or 'latest'})"
                   + (f"; earlier years {', '.join(earlier[-5:])}" if earlier else "") + f" [{src_r}]")
    y = (fin or {}).get("yearly") or {}
    pl, cf = y.get("pl") or {}, y.get("cf") or {}
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    src_f = "FinLit company report, cash flow and profit and loss" + (f" · {basis}" if basis else "")
    np_ = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("net_profit") or []))
    fcf = dict(zip(cf.get("periods") or [], (cf.get("rows") or {}).get("free_cash_flow") or []))
    both = [p for p in (cf.get("periods") or []) if isinstance(fcf.get(p), (int, float)) and isinstance(np_.get(p), (int, float))]
    if both:
        rows = "; ".join(f"{p} free cash flow {fmt_unit(float(fcf[p]), 'Cr')}, net profit {fmt_unit(float(np_[p]), 'Cr')}" for p in both[-5:])
        out.append(f"- Free cash flow and net profit by financial year: {rows} [{src_f}]")
        out.append(f"- Free cash flow here is cash from operations minus capital expenditure, from the company's cash flow statement; "
                   f"years held: {_years_text(both)} [{src_f}]")
    return out


def doc_quote_lines(doc: Optional[Dict[str, Any]], section: str, words: str) -> List[str]:
    """The section's quotes from FinLit's checked article of the document, each found again on its cited page; never the summary line. Plainly
    none when the document has no such point, or when FinLit has read no such document. Pure: tested."""
    from .articles import _norm
    if not doc:
        return []
    kind, filed = doc.get("kind") or "document", _day(doc.get("filed"))
    normed = [_norm(str(t or "")) for t in doc.get("pages") or []]
    out, seen = [], set()
    for p in ((doc.get("article") or {}).get("sections") or {}).get(section) or []:
        quote = " ".join(str((p or {}).get("quote") or "").split()).strip(' "“”')
        try:
            page = int((p or {}).get("page") or 0)
        except (TypeError, ValueError):
            page = 0
        if len(quote.split()) < 4 or quote.lower() in seen or not (0 < page <= len(normed) and _norm(quote) in normed[page - 1]):
            continue
        seen.add(quote.lower())
        out.append(f"- “{quote}” (page {page}) [{kind} filed {filed}]")
        if len(out) >= MOST_QUOTES:
            break
    return out or [f"- The latest {kind.lower()} FinLit has read (filed {filed}) has no point on {words} checked on its page [FinLit's checked article of the {kind.lower()}]"]


def filing_lines_of(rows: Sequence[Dict[str, Any]], section: str, years: int) -> List[str]:
    """The company's exchange filings of the kind (an auditor's change; the related-party disclosure), newest first, or plainly none in the
    years read. Pure: tested."""
    what = {"auditor": "an auditor's change", "related_parties": "the related-party transactions disclosure"}[section]
    if not rows:
        return [f"- Exchange filings on {what}: none in the company's filings of the last {years} years FinLit holds [Exchange filings]"]
    return [f"- {_day(r['item_date'])}: {' '.join(str(r.get('title') or '').split())[:160]} [Exchange filing]" for r in rows[:3]]


async def doc_lines(store: Any, sym: str, section: str, kinds: Sequence[str], words: str, years: int = 2) -> List[str]:
    """The checked article of the newest document of each kind (with its pages' text) and the exchange filings of the kind."""
    import json
    from datetime import timedelta

    from ..calendars import today_ist
    from ..myinvest.week import FILING_SOURCE

    def js(v: Any, empty: Any) -> Any:
        return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))
    out: List[str] = []
    read_any = False
    async with store.pool.acquire() as conn:
        for kind in kinds:
            r = await conn.fetchrow("SELECT a.link, a.filed, a.article, d.pages FROM doc_articles a JOIN document_pages d ON d.link = a.link "
                                    "WHERE a.symbol = $1 AND a.kind = $2 AND a.status = 'ok' AND a.filed IS NOT NULL ORDER BY a.filed DESC LIMIT 1", sym, kind)
            if r:
                read_any = True
                out += doc_quote_lines({"kind": kind, "filed": r["filed"].isoformat() if hasattr(r["filed"], "isoformat") else r["filed"],
                                        "article": js(r["article"], {}), "pages": js(r["pages"], [])}, section, words)
        if not read_any:
            out.append(f"- FinLit has not read {' or '.join('an ' + k.lower() if k[0] in 'AEIOU' else 'a ' + k.lower() for k in kinds)} of this "
                       f"company yet, so there is nothing to quote on {words} [FinLit's checked articles of company documents]")
        if section in DOC_LINES:
            today = today_ist()
            rows = await conn.fetch("SELECT item_date, title FROM feed_items WHERE symbol = $1 AND source = $2 AND item_date BETWEEN $3 AND $4 "
                                    "AND (line = ANY($5::text[]) OR title ILIKE $6) ORDER BY item_date DESC, id DESC LIMIT 5",
                                    sym, FILING_SOURCE, today - timedelta(days=365 * years), today, list(DOC_LINES[section]),
                                    "%auditor%" if section == "auditor" else "%related party%")
            out += filing_lines_of([dict(x) for x in rows], section, years)
            out += await bse_line(store, sym)
    return out


TITLES = {"dates": "its dates, from FinLit's results calendar and its exchange filings", "cash": "its profit and its cash, from its FinLit company report",
          "trend": "the trend, from its FinLit company report", "dividends": "dividends, from its FinLit company report", "range52": "its 52-week range, from FinLit's quote",
          "insiders": "insider trades, as filed with the exchange", "holders": "what institutions hold, from its shareholding pattern"}


async def page_card(gw: Any, question: str, page_symbol: Optional[str], store: Any = None) -> Optional[Dict[str, Any]]:
    """The page card for the page's company, or None: no page, another company named, another ask, or nothing FinLit holds. `store` (the app's,
    for the dates: the results calendar and filings are read from feed_items, as the company report and the Week ahead read them)."""
    kind = asks_page(question)
    kpi = asks_page_kpi(question) if kind is None else None
    if kpi is not None:
        kind = "kpi"
    if not page_symbol or kind is None or (kind in ("dates", "call", "kpi", "doc") and store is None):
        return None
    names, symbols = await C.load(gw)
    if C.find(question, names, symbols, limit=1) or OTHER_NAME.search(question or ""):
        return None                                   # the question names a company (even one the index does not resolve): never the page's
    sym = page_symbol.upper()
    if kind == "kpi":
        return await kpi_page_card(store, sym, *kpi)
    stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    name = ((stock or {}).get("profile") or {}).get("name") or sym
    pages, title = [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}], TITLES.get(kind, "")
    if kind == "dates":
        lines, sources = await dates_lines(store, sym, question), ["get_company_section"]
        pages.append({"to": "/results", "label": "Results calendar"})
    elif kind == "call":
        topics = call_topics(question) or ["demand"]
        call = await last_call(store, sym)
        lines, sources = call_lines(call, topics, question), ["search_documents"]
        title = (f"what management said about {topic_words(topics)} in its last earnings call FinLit has read"
                 + (f" (transcript filed {_day(call['filed'])})" if call else "") + (", in the transcript's own words, each found on its page" if call else ""))
    elif kind == "doc":
        section, kinds, words = doc_ask(question) or ("", (), "")
        lines, sources = await doc_lines(store, sym, section, kinds, words), ["search_documents"]
        title = (f"what its latest {' and '.join(k.lower() for k in kinds)} FinLit has read {'says' if len(kinds) == 1 else 'say'} on {words}, "
                 f"in {'its' if len(kinds) == 1 else 'their'} own words, each found on its page")
    elif kind in ("trend", "cash"):
        from . import cards
        from ..snapshot import NOT_FOR_LENDERS as REPORT_LENDER_LEFT_OUT
        ratios = await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios")
        if kind == "trend":
            key = trend_metric(question) or ""
            label = (cards.LABELS.get(key) or cards.LENDER_LABELS.get(key) or (((ratios or {}).get("latest") or {}).get(key) or {}).get("label")
                     or cards._label_of(key))
            title = f"{label} by year, from its FinLit company report"
            rows_held = ((ratios or {}).get("history") or {}).get("rows") or {}
            if key in REPORT_LENDER_LEFT_OUT and not rows_held.get(key) and await cards._is_lender(gw, sym):
                if key == "operating_margin" and rows_held.get("opm"):     # a lender's operating margin is the report's own, after interest
                    label = (((ratios or {}).get("latest") or {}).get("opm") or {}).get("label") or "Operating margin (after interest)"
                    title = f"{label} by year, from its FinLit company report"
                    lines = trend_lines(ratios, "opm", years_asked(question), label)
                else:
                    lines = [f"- {label}: {cards.LENDER_LINES.get(key, cards.LENDER_RATIO_WHY)} [FinLit company report]"]
            else:
                lines = trend_lines(ratios, key, years_asked(question), label)
            sources = ["get_ratios"]
        else:
            if not any(isinstance((((ratios or {}).get("latest") or {}).get(k) or {}).get("value"), (int, float)) for k in CASH_KEYS) \
                    and await cards._is_lender(gw, sym):
                lines = [f"- Cash conversion (CFO / PAT, FCF / PAT): {LENDER_CASH_WHY} [FinLit company report]"]
            else:
                lines = cash_lines(ratios, await gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements"))
            sources = ["get_ratios", "get_financials"]
    elif kind == "dividends":
        lines = dividends_lines(await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios"),
                                await gw.json(f"/api/stocks/{sym}/events", subject="The dividends"))
        sources = ["get_ratios", "get_company_section"]
    elif kind == "range52":
        lines, sources = range52_lines(stock, question), ["get_stock_quote"]
    elif kind == "insiders":
        lines, sources = insider_lines(await gw.json(f"/api/insider/{sym}", subject="The insider trades")), ["get_company_section"]
    else:
        lines = holder_lines(await gw.json(f"/api/stocks/{sym}/ownership", subject="The shareholding"), question)
        sources = ["get_shareholding"]
    if not lines:
        return None
    text = "\n".join([f"{name} ({sym}), the company of this page: {title}:"] + lines)
    return {"kind": "page", "text": text, "pages": pages, "sources": sources, "shared": False,
            "subject": {"kind": "company", "id": sym}}
