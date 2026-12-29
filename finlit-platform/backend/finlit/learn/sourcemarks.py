"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4): a deep report's statement figures linked to the company's own results filing for that
exact period, added when the report is served (the coordinator's approval of 22 Dec 2026; the contract is docs/finlit-ai/SOURCES.md).

What gets a mark: a sentence of a report section (a paragraph or list item, never a table) that names exactly one company of the report's group,
exactly one period (Jul–Sep 2026, Q2 FY27, FY26 ...) and a statement figure (an amount or a percentage written right after revenue, profit,
margin, EBITDA, sales, income, loss ...). The figure is wrapped in <a class="fsrc" href="<the exchange's file>" title="<label>"> and its text is
never changed; the page (frontend learn/FigureSources.tsx) numbers it and lists the source under the section, as it does every fsrc mark.

    "Deepak Fertilizers & Petrochemicals earned revenue of ₹3,334 Cr in Jul–Sep 2026"
      ->  ... revenue of <a class="fsrc" href="https://nsearchives.nseindia.com/...pdf"
              title="Deepak Fertilizers & Petrochemicals: check in the company's results for Jul–Sep 2026, filed 7 Nov 2026">₹3,334 Cr</a> ...

The link and the label say only what is true: the figure is in the company's results for that period, and the link opens that filing as the
exchange keeps it. No page is named (the figure's page in the filing is not known). Rules, each needing positive evidence:
  - the filing is one FinLit stores, in the feed (feed_items) or the filing history (doc_history, a Results filing of that fiscal year and
    quarter). In the feed: an exchange filing that is the results (results.is_declaration), or the outcome of the board meeting filed on the
    day the results calendar names for that company's results; its period is the one its title names, else the quarter that ended last
    before it was filed, when that is within 75 days (results.assign's rule; the feed keeps the exchange's subject cut short);
  - for a fiscal year (FY26), the filing for the quarter that ends it (31 Mar 2026), which carries the year's results;
  - the period matches exactly; a sentence naming two periods, two companies, a half-year (H1, 9M), four quarters added up or a forecast
    gets no mark, and so does a figure that is a group's, another company's, or the other end of a comparison or a range;
  - more than one filing for the pair: the earliest (the results themselves; a later one is a revision or a reply);
  - the exchange's own file is the link; FinLit's kept copy (/filing/<id>/1) only when the filing history found the exchange's file gone (HTTP
    404 or 410) and FinLit keeps its text; no stored filing, no mark (never a search page or an exchange's home page);
  - every src passes sources.check (an https link, a day, no research site) before it is written;
  - one mark per company and period in a section.

Fail-open (the coordinator, 22 Dec 2026): any error in reading the filings or adding the marks serves the report as it was, unmarked, and is
counted in STATS (GET /api/admin/learn/source-marks). The switch learn_source_marks (Console > Feature switches, migration 335, on by
default) turns every mark off within FLAG_TTL seconds with no deploy. The marking itself (`candidates`, `pick_filings`, `apply_marks`) is
pure, so the tests run the same code as the page; `candidates` is cached by the sections' own text, so the filings (read on every view) are
always the newest.
"""
from __future__ import annotations

import hashlib
import html as htmlmod
import logging
import re
import time
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

from . import sources

log = logging.getLogger(__name__)

# ------------------------------------------------------------------------------------------------------------------------------ periods
_MON = {m: i + 1 for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))}
_QUARTER = re.compile(r"\b(Jan|Apr|Jul|Oct)\s?[–-]\s?(Mar|Jun|Sep|Dec)\s+(20\d\d)\b")
_QFY = re.compile(r"\bQ([1-4])\s?FY\s?(\d\d)\b")
_FY = re.compile(r"(?<!Q[1-4] )(?<!Q[1-4])(?<![A-Za-z0-9])FY\s?(\d\d)(?!\s?[–-]?\s?\d)(?![A-Za-z0-9])")
_FYLONG = re.compile(r"\bFY\s?(20\d\d)\s?[–-]\s?(\d\d)\b|\b(20\d\d)[–-](\d\d)\b")
_HALF = re.compile(r"\b(?:H[12]\s?FY|9M\s?FY|nine months|half[- ]year|first half|second half|Apr\s?[–-]\s?Sep|Oct\s?[–-]\s?Mar|Apr\s?[–-]\s?Dec)", re.I)
# a sentence whose figures are not one quarter's or one year's results as filed: a half-year or nine months, four quarters added up, or what a
# company expects (a figure the results filing does not hold)
_NOT_FILED = re.compile(r"\b(?:over|across|in) (?:the )?(?:last )?(?:four|4|five|5|eight|8) quarters|\bfour quarters\b|\btrailing\b|\bTTM\b|"
                        r"twelve months|12 months|not a full year|\bperiod to\b|\bsums?\b|\badd(?:s|ed)? up\b|\b(?:two|three|five|ten|\d+)[- ]year\b|\bCAGR\b|\bexpect|\bguid|\btarget|\baims?\b|\bplans?\b|\bforecast|\boutlook|\bestimate|\bwill\b", re.I)
# sentences only (a table's caption may say "over five years" of its columns): growth a year over several years ("grew 15.7% a year over five
# years"), and a figure the sentence itself says differs from the company's own ("23.6% in FinLit's data, 27.4% as the company reported it")
_NOT_ONE_PERIOD = re.compile(r"\b(?:a|per) year (?:over|for) (?:the )?(?:last |past )?(?:two|three|four|five|six|seven|eight|nine|ten|\d+) years\b|"
                             r"\b(?:grew|grown|rose|risen|growth|fell|declined)\b[^;]{0,40}?\bover (?:the )?(?:last |past )?"
                             r"(?:two|three|four|five|six|seven|eight|nine|ten|\d+) years\b|\bas the company reported\b", re.I)
# a sentence that refers back to a company named before it ("Its margin ...") names no company of its own
_REFERS_BACK = re.compile(r"^\W*(?:it|its|it's|their|they|this|these|those|the company|the bank|both|each|the same)\b", re.I)
# words between a company's name and a figure that make the figure another's: a group of companies, a total, a median
_GROUP = re.compile(r"\b\d+\s+(?:listed\s+|large\s+|largest\s+)?(?:companies|makers|banks|firms|lenders|insurers|stocks|peers|players)\b|"
                    r"\b(?:the|all|other|these|those|its)\s+(?:\w+\s+){0,2}(?:companies|makers|banks|firms|lenders|insurers|stocks|peers|players|rivals)\b|"
                    r"\bcombined\b|\btogether\b|\btotal\b|\bmedian\b|\baverage\b|\bsub-industry\b|\bindustry\b|\bsector\b|\bgroup\b|"
                    r"\bunlisted\b|\bsubsidiar|\bparent\b|\balone\b|\bof that\b|\bwhile\b|\bwhereas\b|\bbut\b|\bunlike\b|\bcompared\b|"
                    r"\brelease\b|\bpresentation\b|\bcall\b|\bsaid\b|\bsays\b|\baccording\b|\bsegment\b|\bvolumes?\b|"
                    r"\b(?:the\s+)?(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)\s+(?:with|of|largest|listed|that|which|others?)\b", re.I)
_ANY_PERIOD = re.compile(r"(?:Jan|Apr|Jul|Oct)\s?(?:[–-]|&ndash;|&#8211;)|Q[1-4]\s?FY|FY\s?\d\d|20\d\d\s?(?:[–-]|&ndash;)\s?\d\d")
_PAIR = {("Jan", "Mar"): 3, ("Apr", "Jun"): 6, ("Jul", "Sep"): 9, ("Oct", "Dec"): 12}
_LAST = {3: 31, 6: 30, 9: 30, 12: 31}


def quarter_end(year: int, month: int) -> date:
    return date(year, month, _LAST[month])


def period_spans(text: str) -> List[Tuple[int, int, date, str]]:
    """Every period a sentence names: (start, end, the period's last day, the words the label uses). Pure."""
    out: List[Tuple[int, int, date, str]] = []
    for m in _QUARTER.finditer(text):
        end = _PAIR.get((m.group(1), m.group(2)))
        if end:
            out.append((m.start(), m.end(), quarter_end(int(m.group(3)), end), f"{m.group(1)}–{m.group(2)} {m.group(3)}"))
    for m in _QFY.finditer(text):
        q, fy = int(m.group(1)), 2000 + int(m.group(2))
        first, last, month = {1: ("Apr", "Jun", 6), 2: ("Jul", "Sep", 9), 3: ("Oct", "Dec", 12), 4: ("Jan", "Mar", 3)}[q]
        year = fy if q == 4 else fy - 1
        out.append((m.start(), m.end(), quarter_end(year, month), f"{first}–{last} {year}"))
    for m in _FYLONG.finditer(text):
        y = int(m.group(1) or m.group(3)) + 1
        if str(y)[2:] == (m.group(2) or m.group(4)):
            out.append((m.start(), m.end(), quarter_end(y, 3), f"the year ended 31 Mar {y} (FY{str(y)[2:]})"))
    for m in _FY.finditer(text):
        y = 2000 + int(m.group(1))
        out.append((m.start(), m.end(), quarter_end(y, 3), f"the year ended 31 Mar {y} (FY{m.group(1)})"))
    return sorted(out)


def periods(text: str) -> Set[Tuple[date, str]]:
    """Every period a sentence names: (its last day, the words the label uses). Pure."""
    return {(p[2], p[3]) for p in period_spans(text)}


def fy_quarter_end(fy: int, quarter: int) -> Optional[date]:
    """doc_history's (fiscal year, quarter) as the quarter's end: FY27 Q2 -> 30 Sep 2026; quarter 0 (an annual report) -> None."""
    if quarter not in (1, 2, 3, 4):
        return None
    month = {1: 6, 2: 9, 3: 12, 4: 3}[quarter]
    return quarter_end(fy if quarter == 4 else fy - 1, month)


# ------------------------------------------------------------------------------------------------------------------------------ companies
_MONTHISH = re.compile(r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Q[1-4]|FY|H[12]|Cr)", re.I)
# the deep reports' audit's naming rules (scripts/deep_report_audit.py _company_keys and GENERIC, task #890's live-mark check): a company is
# named by its symbol, its short name, its first two words, or its first word when that is an acronym or a word the report never writes in
# lower case; an ordinary word never names a company
GENERIC = {"india", "indian", "state", "bank", "union", "central", "national", "global", "first", "united", "the", "small", "punjab", "western",
           "eastern", "southern", "northern", "hindustan", "bharat", "power", "infra", "cement", "motors", "auto", "tech", "software", "worth",
           "investment", "investments", "finance", "financial", "capital", "housing", "credit", "securities", "asset", "money", "fund", "home",
           "general", "insurance", "energy", "electric", "electricals", "retail", "consumer", "paints", "industries", "holdings", "ventures",
           "enterprises", "trust", "cables", "wires", "systems", "services", "share"}


class Alias(NamedTuple):
    brand: str          # as the company writes it; matched as a whole word, in this case
    symbol: str
    words: str          # the company's own words with the brand in them
    where: str          # the filing FinLit stores (the exchange's file) or the company's website
    on: str             # the filing's date, or the day the website was read


# Task #890 (A14; the coordinator's go of 23 Dec 2026): a company the reports name by its brand. Each brand is taken from the company's own words,
# a filing FinLit stores or its website, and names that one listed company only; tests/test_learn_890_brand_aliases.py checks that no brand is
# another company's symbol or name or a word the reports write in lower case. Left out: a brand two listed companies use (Airtel: Bharti Airtel
# and Bharti Hexacom), a brand that is another listed company's first word (Zee: Zee Media), and a brand with no such source found yet.
ALIASES: Tuple[Alias, ...] = (
    Alias("IndiGo", "INDIGO", 'press release "IndiGo and CFM sign MoU"',
          "https://nsearchives.nseindia.com/corporate/Indigo1_20072026203321_PressRelease20072026.pdf", "2026-07-20"),
    Alias("L&T", "LT", "L&T Corporate | EPC, Hi-Tech Manufacturing, Services", "https://www.larsentoubro.com/", "2026-12-23"),
    Alias("SBI", "SBIN", "Presentation: SBI Investor Day 15.09.2026",
          "https://nsearchives.nseindia.com/corporate/SBIN_14092026190750_BSE_NSE_InvestorMeet_Intimation_15092026.pdf", "2026-09-14"),
    Alias("DMart", "DMART", "DMart", "https://www.dmartindia.com/", "2026-12-23"),
    Alias("Sun Pharma", "SUNPHARMA", "Sun Pharma Establishes Endowed Professorship at Mount Sinai",
          "https://nsearchives.nseindia.com/corporate/SUNSEC_06102026182517_SEintimationPRforMSP.pdf", "2026-10-06"),
    Alias("Nykaa", "NYKAA", "Nykaa Quarterly Revenue Update Q2 FY2027",
          "https://nsearchives.nseindia.com/corporate/NYKAA_04102026182957_NykaaQ2FY27Revenueupdate.pdf", "2026-10-04"),
    Alias("Paytm", "PAYTM", "update on Block Market Trade by Resilient in Paytm shares",
          "https://nsearchives.nseindia.com/corporate/PAYTM_02122026183608_SEDisclosureNRCESOPAllotmentandUpdateonBlockMarketTradesd.pdf", "2026-12-02"),
    Alias("MedPlus", "MEDPLUS", "Allotment of equity shares under the MedPlus Employee Stock Option Plan, 2021",
          "https://nsearchives.nseindia.com/corporate/MEDPLUS_27102026183834_ESOP_outcome_-_10_c__intimation.pdf", "2026-10-27"),
    Alias("HCLTech", "HCLTECH", "Rapidus and HCLTech announce partnership for next-generation semiconductor tech",
          "https://nsearchives.nseindia.com/corporate/HCLTECH_26102026123553_Release26October2026.pdf", "2026-10-26"),
    Alias("Royal Enfield", "EICHERMOT", 'press release "Royal Enfield at EICMA 2026"',
          "https://nsearchives.nseindia.com/corporate/rahulrathore_royalenfield_com_03112026133859_Press_Release_03-11-2026_EICMA_Himalayan_750_Signed.pdf",
          "2026-11-03"),
    Alias("Naukri", "NAUKRI", "Company Update on Naukri Jobspeak Report",
          "https://nsearchives.nseindia.com/corporate/NAUKRI2_01122026160809_IEIL_JobSpeak_IntimationNovember_2026.pdf", "2026-12-01"),
    Alias("KFintech", "KFINTECH", 'press release "KFintech Redefines"',
          "https://nsearchives.nseindia.com/corporate/KFINTECHNSE_02092026125451_Intimation.pdf", "2026-09-02"),
)


def short_name(name: str) -> str:
    n = re.sub(r"\s+(?:Ltd|Limited|Ltd\.)$", "", (name or "").strip(), flags=re.I)
    return re.sub(r"^The\s+", "", n, flags=re.I)


def company_keys(names: Dict[str, str], lower_words: Optional[Set[str]] = None) -> Dict[Tuple[bool, str], Set[str]]:
    """{(case-sensitive, key text): symbols}. A key two companies share names both, so a sentence with it names two companies (no mark)."""
    by: Dict[Tuple[bool, str], Set[str]] = {}
    for sym, name in names.items():
        short = short_name(name)
        keys: List[Tuple[bool, str]] = []
        if re.fullmatch(r"[A-Z][A-Z&-]{1,19}", sym or ""):
            keys.append((True, sym))
        if len(short) >= 3:
            keys.append((False, short.lower()))
        words = re.findall(r"[A-Za-z][A-Za-z0-9&'.-]*", re.sub(r"\(.*?\)", " ", short))
        if len(words) >= 2 and not all(w.lower() in GENERIC for w in words[:2]):
            keys.append((False, " ".join(words[:2]).lower()))
        if words and re.fullmatch(r"[A-Z][A-Z&]{2,}", words[0]) and words[0].lower() not in GENERIC:
            keys.append((True, words[0]))
        elif words and len(words[0]) >= 5 and words[0].lower() not in GENERIC and lower_words is not None and words[0].lower() not in lower_words:
            keys.append((True, words[0]))
        for k in keys:
            by.setdefault(k, set()).add(sym)
    for a in ALIASES:                                   # a brand is its own company's only: never another's first word or first two words
        for k in [k for k in by if k[1] == (a.brand if k[0] else a.brand.lower())]:
            by[k] &= {a.symbol}
            if not by[k]:
                del by[k]
        if a.symbol in names:
            by.setdefault((True, a.brand), set()).add(a.symbol)
    return by


def name_words(names: Dict[str, str]) -> Dict[str, Set[str]]:
    return {sym: {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9&'.-]*", n)} for sym, n in names.items()}


def named(text: str, keys: Dict[Tuple[bool, str], Set[str]], words: Optional[Dict[str, Set[str]]] = None) -> Dict[str, List[Tuple[int, int]]]:
    """{symbol: where the sentence names it, as (start, end)} (plain text, entities decoded). A key followed by a capitalised word that is not
    part of the company's own name names another entity ("Coffee Day Global" is not Coffee Day Enterprises; "HDFC Bank" is not HDFC Life). Pure."""
    out: Dict[str, List[Tuple[int, int]]] = {}
    low = text.lower()
    for (cs, k), syms in keys.items():
        hay = text if cs else low
        if k not in hay:
            continue
        for m in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", hay):
            run = []                                    # the capitalised words that follow the key, up to a period's name
            for w in re.findall(r"\s+([A-Z][A-Za-z0-9&.-]*)", re.match(r"(?:\s+[A-Z][A-Za-z0-9&.-]*)*", text[m.end():]).group(0)):
                if _MONTHISH.match(w):
                    break
                run.append(w.lower().rstrip("."))
            for sym in syms:
                if words is not None and any(w not in words.get(sym, set()) for w in run):
                    continue
                out.setdefault(sym, []).append((m.start(), m.end()))
    return out


# ------------------------------------------------------------------------------------------------------------------------------ the text
_TABLE = re.compile(r"<table\b[\s\S]*?</table>", re.I)
_BLOCK = re.compile(r"<(p|li)\b[^>]*>([\s\S]*?)</\1>", re.I)
_TOKEN = re.compile(r"<[^>]*>|&#?\w+;|[^<&]|&")
_SENTENCE = re.compile(r"(?:[^.!?]|[.!?](?=\d)|\.(?=\s*[a-z,;]))+(?:[.!?](?!\d)|$)")    # a decimal point or "e.g." never ends a sentence
# a statement figure: an amount in crore or lakh crore, or a percentage
_FIG = re.compile(r"(?<![\w.])(?:₹\s?[\d,]+(?:\.\d+)?\s?(?:lakh\s)?(?:Cr|crore)\b|[\d,]+(?:\.\d+)?\s?%)")
_STMT = re.compile(r"revenue|\bsales\b|net profit|\bprofit|\bloss|\blost\b|\bearned\b|\bkept\b|\bebitda\b|operating margin|\bmargin|\bincome\b|"
                   r"earnings per share|\beps\b|turnover|\binterest income|net interest", re.I)
_NOT_STMT = re.compile(r"market value|market cap|\bworth\b|\bvalued\b|order book|order inflow|\bcapex\b|guidance|target|dividend|share price|"
                       r"\bprice\b|\bshares?\b of|\bstake\b|\bholds?\b|promoter|\bpledge|\bp\s*/\s*e\b|\bp\s*/\s*b\b|\broe\b|\broce\b|"
                       r"market share|of the group|of the industry|of the sector|\bmedian\b|cash conversion|receivable|inventory days|"
                       r"\bdays\b|net debt|net cash|capital spending|worked out", re.I)
# a figure that is the other end of a comparison or a range: "from 7.6%", "from a loss of ₹3 Cr", "against ₹386 Cr", "between 15.0% and",
# "than ₹...", or one followed by "a year earlier"
_COMPARED = re.compile(r"(?:\bfrom\b(?!\s+operations)[^₹%\d;]*|\bbetween\s*|\bagainst\s*(?:a\s+\w+\s+of\s*)?|\bversus\s*|\bvs\.?\s*|"
                       r"\bthan\s*(?:a\s+\w+\s+of\s*)?|\bon\s*)(?:₹\s?)?$", re.I)
# a figure written as an approximation is not the filed figure ("fell about 12%", "over ₹1,000 Cr")
_ROUGH = re.compile(r"\b(?:about|around|nearly|almost|roughly|approximately|some|over|above|below|under|more than|less than|close to|up to)\s*(?:₹\s?)?$", re.I)
_EARLIER = re.compile(r"^\W{0,3}(?:a year earlier|a year ago|year-ago|the year before|earlier|before|in the same quarter of)", re.I)
_UNIT = re.compile(r"(%|Cr|crore)$")
_PROTECT_OPEN = re.compile(r"<(a|span|sup|sub|code)\b", re.I)


def _tokens(inner: str) -> Tuple[str, List[Tuple[int, int, bool]]]:
    """A block's plain text (entities decoded, a tag read as a space) and, for each plain character, (start, end) in the block's HTML and whether
    it is protected (inside a link, a live mark or any other inline element a figure must not be cut out of)."""
    plain: List[str] = []
    at: List[Tuple[int, int, bool]] = []
    stack: List[str] = []
    for m in _TOKEN.finditer(inner):
        t = m.group(0)
        if t.startswith("<") and len(t) > 1:
            if t.startswith("</"):
                name = re.match(r"</\s*(\w+)", t)
                if name and stack and stack[-1] == name.group(1).lower():
                    stack.pop()
            else:
                o = _PROTECT_OPEN.match(t)
                if o and not t.endswith("/>"):
                    stack.append(o.group(1).lower())
            plain.append(" ")
            at.append((m.start(), m.end(), True))
            continue
        ch = htmlmod.unescape(t) if t.startswith("&") and len(t) > 1 else t
        ch = ch.replace("\xa0", " ")
        for c in ch:
            plain.append(c)
            at.append((m.start(), m.end(), bool(stack)))
    return "".join(plain), at


def _unit(fig: str) -> str:
    m = _UNIT.search(fig.strip())
    return "Cr" if m and m.group(1) in ("Cr", "crore") else (m.group(1) if m else "")


def _figure(sent: str, base: int, at: List[Tuple[int, int, bool]], where: List[Tuple[int, int]],
            spans: List[Tuple[int, int, date, str]]) -> Optional[Tuple[int, int]]:
    """The first statement figure of a sentence that is the named company's own for the period named, as (start, end) in plain text:
      - the company is named before it in the same part of the sentence (up to a semicolon), with no group, total or median words between;
      - a statement word is within the words before it, and no market or ownership word between the company and it;
      - it is not the other end of a comparison or a range ("from 7.6%", "against ₹386 Cr", "between 15.0% and 21.7%", "₹4 Cr to ₹7 Cr");
      - the period is its own: a period written right after another figure ("₹304 Cr in Jul–Sep 2025") belongs to that figure only, and a period
        written after this figure has no other figure between them;
      - it is not inside another element."""
    figs = list(_FIG.finditer(sent))
    if any(re.search(r"\b(?:from|since|than|against|versus|vs\.?|over|on|after|before|compared with)\s+(?:the\s+|its\s+)?$", sent[:a])
           for a, _, _, _ in spans):
        return None                                     # the period is a comparison's base ("fell 41.5% from Apr–Jun 2026")
    p0, p1 = spans[0][0], spans[0][1]
    owner = None
    if len(spans) == 1:
        for f in figs:
            if f.end() <= p0 and re.fullmatch(r"\s+(?:in|for)\s+(?:the\s+)?", sent[f.end():p0]):
                owner = f.start()
            if owner is None and f.start() >= p1 and re.fullmatch(r"\s*,?\s*(?:at|of|was|were|:)\s*(?:₹\s?)?", sent[p1:f.start()]):
                owner = f.start()                       # "its first profit coming in FY24 at ₹64 Cr": the period is that figure's
    for i, m in enumerate(figs):
        if owner is not None and m.start() != owner:
            continue
        before = sent[max(0, m.start() - 60):m.start()]
        cut = max(before.rfind(";"), before.rfind("("))
        before = before[cut + 1:]
        if not _STMT.search(before):
            continue
        part = sent.rfind(";", 0, m.start()) + 1
        prior = [z for a, z in where if part <= a and z <= m.start()]
        if not prior:
            continue
        between = sent[max(prior):m.start()]
        if _GROUP.search(between) or _NOT_STMT.search(between) or _COMPARED.search(between) or _EARLIER.match(sent[m.end():m.end() + 40]):
            continue
        if _ROUGH.search(between):
            continue
        if re.search(r"\b[A-Z][A-Za-z&.-]+(?:'s|’s)(?!\w)", between):
            continue                                    # another's possessive between the company and the figure ("..., while Airtel's ...")
        if re.match(r"\s*to\s+[\d,.]+\s+(?!Cr\b|crore\b|lakh\b)[a-z]", sent[m.end():m.end() + 40]):
            continue                                    # a growth in units ("rose 53.9% to 1,764 machines"), not a filed figure
        if m.group(0).endswith("%") and re.match(r"\s+of\s+(?:its|their|the)\b", sent[m.end():m.end() + 12]):
            continue                                    # a share of something ("51% of its automotive revenue")
        u = _unit(m.group(0))
        if i and _unit(figs[i - 1].group(0)) == u and re.fullmatch(r"\s*(?:to|and|-|–)\s*(?:₹\s?)?", sent[figs[i - 1].end():m.start()]):
            continue                                    # the far end of a range
        if i + 1 < len(figs) and _unit(figs[i + 1].group(0)) == u and re.fullmatch(r"\s*(?:to|and|-|–)\s*(?:₹\s?)?", sent[m.end():figs[i + 1].start()]):
            continue                                    # the near end of a range
        if m.end() <= p0 and any(m.end() <= f.start() and f.end() <= p0 for f in figs):
            continue                                    # another figure sits between this one and the period
        if m.end() <= p0 and re.search(r",\s+and\b", sent[m.end():p0]):
            continue                                    # the period opens the next clause ("…a ₹339 Cr charge, and in Apr–Jun 2026 it booked…")
        lo_, hi_ = (m.end(), p0) if m.end() <= p0 else (p1, m.start())
        if ";" in sent[lo_:hi_] or (m.end() <= p0 and _GROUP.search(sent[lo_:hi_])):
            continue                                    # the period is in another part of the sentence, or about a group
        s, e = base + m.start(), base + m.end()
        if any(at[i][2] for i in range(s, e)):
            continue
        return s, e
    return None


SKIP_SECTIONS = ("gloss", "meth")       # the glossary and the method notes define terms; their examples are not the report's figures


def candidates(sections: List[Dict[str, Any]], names: Dict[str, str]) -> List[Dict[str, Any]]:
    """Where marks could go, before any filing is read: one entry per (section, field, block, figure) with its symbol and period. Pure; the
    result depends only on the sections' text and the group's names."""
    allp = " ".join((s.get("lead") or "") + " " + (s.get("body_html") or "") for s in sections)
    lower_words = set(re.findall(r"\b[a-z][a-z]{3,}\b", htmlmod.unescape(re.sub(r"<[^>]+>", " ", allp))))
    keys = company_keys(names, lower_words)
    words = name_words(names)
    out: List[Dict[str, Any]] = []
    for si, s in enumerate(sections):
        if s.get("locked") or s.get("key") in SKIP_SECTIONS:
            continue
        seen: Set[Tuple[str, date]] = set()
        for field in ("lead", "body_html"):
            h = s.get(field) or ""
            if not h or not re.search(r"\d", h):
                continue
            heads = _headings(h, names, keys, words) if field == "body_html" else []
            tables = [(m.start(), m.end()) for m in _TABLE.finditer(h)]
            blocks = list(_BLOCK.finditer(h)) if "<p" in h or "<li" in h else []
            parts = [(b.start(2), b.group(2)) for b in blocks] if blocks else [(0, h)]
            for off, inner in parts:
                if any(a <= off < z for a, z in tables) or not _ANY_PERIOD.search(inner):
                    continue                    # a block that names no period cannot take a mark: not read further (most of a report)
                plain, at = _tokens(inner)
                for sm in _SENTENCE.finditer(plain):
                    sent = sm.group(0)
                    if _HALF.search(sent) or _NOT_FILED.search(sent) or _NOT_ONE_PERIOD.search(sent):
                        continue
                    spans = period_spans(sent)
                    ps = {(p[2], p[3]) for p in spans}
                    ends = {p[0] for p in ps}
                    if not ends:
                        continue
                    who = named(sent, keys, words)
                    via = ""
                    if not who:             # a company snapshot's own sentence: "In Jul–Sep 2026 its revenue was ₹38,280 Cr" under its heading
                        who = _heading_company(sent, h, off + at[sm.start()][0] if sm.start() < len(at) else off, heads, names, keys, words)
                        via = "heading" if who else ""
                    elif _REFERS_BACK.match(sent):
                        continue
                    if len(who) != 1:
                        continue
                    if len(ends) > 1:       # several periods: only a figure written right before its own period ("₹1,023 Cr in Oct–Dec 2025")
                        sym = next(iter(who))
                        for fs, fe, end, said in _own_period(sent, sm.start(), at, who[sym], spans):
                            hs, he = at[fs][0], at[fe - 1][1]
                            if (sym, end) in seen or "<" in inner[hs:he]:
                                continue
                            seen.add((sym, end))
                            out.append({"section": si, "field": field, "start": off + hs, "end": off + he, "symbol": sym, "end_date": end.isoformat(),
                                        "period": said, "figure": inner[hs:he], "sentence": sent.strip(),
                                        "via": "own period, heading" if via == "heading" else "own period"})
                        continue
                    sym, end = next(iter(who)), next(iter(ends))
                    if (sym, end) in seen:
                        continue
                    fig = _figure(sent, sm.start(), at, who[sym], spans)
                    if not fig:
                        continue
                    hs, he = at[fig[0]][0], at[fig[1] - 1][1]
                    if "<" in inner[hs:he]:
                        continue
                    said = sorted(p[1] for p in ps if p[0] == end)[0]
                    seen.add((sym, end))
                    out.append({"section": si, "field": field, "start": off + hs, "end": off + he, "symbol": sym, "end_date": end.isoformat(),
                                "period": said, "figure": inner[hs:he], "sentence": sent.strip(), **({"via": via} if via else {})})
            for tm in _TABLE.finditer(h):
                out.extend(dict(c, section=si, field=field, start=tm.start() + c["start"], end=tm.start() + c["end"])
                           for c in table_candidates(tm.group(0)))
    return out


# ------------------------------------------------------------------------------------------------------------------------------ own periods
# Task #890 (A14, after #2469): a sentence naming several periods, each figure written right before its own ("revenue stepped up from
# ₹1,023 Cr in Oct–Dec 2025 to ₹1,456 Cr in Jan–Mar 2026"). Each such figure is the named company's for its own period when: the company is
# named before it in the same part of the sentence, a statement word is between them and no group, market or ownership word, no other's
# possessive and no approximation; it is not followed by "a year earlier" and is not a share ("51% of its"). "From", "against" and "than" do
# not make it another period's here: its period is written beside it.
_OWN_GAP = re.compile(r"\s+(?:in|for)\s+(?:the\s+)?")


def _own_period(sent: str, base: int, at: List[Tuple[int, int, bool]], where: List[Tuple[int, int]],
                spans: List[Tuple[int, int, date, str]]) -> List[Tuple[int, int, date, str]]:
    """[(start, end in plain text, period end, the period as written)] for each figure written right before its own period. Pure."""
    out: List[Tuple[int, int, date, str]] = []
    figs = list(_FIG.finditer(sent))
    for i, m in enumerate(figs):
        p = next((x for x in spans if x[0] >= m.end() and _OWN_GAP.fullmatch(sent[m.end():x[0]])), None)
        if p is None:
            continue
        part = sent.rfind(";", 0, m.start()) + 1
        prior = [z for a, z in where if part <= a and z <= m.start()]
        if not prior:
            continue
        between = sent[max(prior):m.start()]
        if not _STMT.search(between) or _GROUP.search(between) or _NOT_STMT.search(between) or _ROUGH.search(between):
            continue
        if re.search(r"\b[A-Z][A-Za-z&.-]+(?:'s|’s)(?!\w)", between) or _EARLIER.match(sent[m.end():m.end() + 40]):
            continue
        if m.group(0).endswith("%") and re.match(r"\s+of\s+(?:its|their|the)\b", sent[m.end():m.end() + 12]):
            continue
        s, e = base + m.start(), base + m.end()
        if any(at[k][2] for k in range(s, e)):
            continue
        out.append((s, e, p[2], p[3]))
    return out


# ------------------------------------------------------------------------------------------------------------------------------ snapshots
# Task #890 (A14, train 24): a company snapshot (an <h3> that names one company, then its paragraphs) writes "its revenue" and "It earned", not
# the name again. Such a sentence is the heading's company's when: the heading names exactly one company of the group (its /stocks/ link or its
# name); no other company is named between the heading and the sentence (else "its" could be either); the sentence says "its" or "It" before
# the figure and names no company, industry, sector, group or peers. The next <h2> or <h3> ends the snapshot.
_HEAD = re.compile(r"<h3\b[^>]*>([\s\S]*?)</h3>|<h2\b", re.I)
_PRONOUN = re.compile(r"(?<![A-Za-z])(?:[Ii]ts|It)(?![A-Za-z'’])")
_ABOUT_MANY = re.compile(r"\bindustry\b|\bindustries\b|\bsector\b|\bsub-industry\b|\bgroup\b|\bpeers?\b|\brivals?\b|\bcompanies\b|"
                         r"\bmarket\b|\bcountry\b|\bindia's\b|\bthe economy\b", re.I)


def _stock_links(h: str) -> Set[str]:
    return {htmlmod.unescape(x) for x in re.findall(r'href="/stocks/([^"/?#]+)', h)}


def _headings(h: str, names: Dict[str, str], keys: Dict[Tuple[bool, str], Set[str]], words: Dict[str, Set[str]]) -> List[Tuple[int, int, Optional[str]]]:
    """The body's snapshot headings, in order: (start, end, the one company it names or None). An <h2> is a heading naming none. Pure."""
    out: List[Tuple[int, int, Optional[str]]] = []
    for m in _HEAD.finditer(h):
        if m.group(1) is None:
            out.append((m.start(), m.end(), None))
            continue
        syms = (_stock_links(m.group(1)) | set(named(_text_of(m.group(1)), keys, words))) & set(names)
        out.append((m.start(), m.end(), next(iter(syms)) if len(syms) == 1 else None))
    return out


def _heading_company(sent: str, h: str, at_html: int, heads: List[Tuple[int, int, Optional[str]]], names: Dict[str, str],
                     keys: Dict[Tuple[bool, str], Set[str]], words: Dict[str, Set[str]]) -> Dict[str, List[Tuple[int, int]]]:
    """{symbol: the pronoun's spans} when the sentence is its snapshot's company's own (rules above), else {}. Pure."""
    head = next((x for x in reversed(heads) if x[0] < at_html), None)
    if head is None or head[2] is None or _ABOUT_MANY.search(sent):
        return {}
    where = [(m.start(), m.end()) for m in _PRONOUN.finditer(sent)]
    if not where:
        return {}
    between = h[head[1]:at_html]
    others = (_stock_links(between) | set(named(_text_of(between), keys, words))) - {head[2]}
    return {} if others else {head[2]: where}


# ------------------------------------------------------------------------------------------------------------------------------ tables
# A report table whose rows are companies (each row's first cell links /stocks/<SYMBOL>, the exact company) and whose period is named by its
# caption ("Jul–Sep 2026, company by company") or by a column's header ("Jul–Sep 2026", "Net profit FY26 ₹ Cr"). In each row, the first
# statement figure of each period gets the mark (one a row and period, so a table is not a wall of numbers). Never: a column of another measure
# (P/E, ROE, market value, share, return, CAGR ...) or about a year earlier, a cell with a footnote mark (a figure from another source), a blank.
_ROW = re.compile(r"<tr\b[^>]*>([\s\S]*?)</tr>", re.I)
_CELL = re.compile(r"<(t[hd])\b[^>]*>([\s\S]*?)</\1>", re.I)
_STOCK = re.compile(r'<a\b[^>]*href="/stocks/([^"/?#]+)', re.I)
_CAPTION = re.compile(r"<caption\b[^>]*>([\s\S]*?)</caption>", re.I)
_CELL_FIG = re.compile(r"^[+−-]?\s?(?:₹\s?)?[\d,]+(?:\.\d+)?\s?(?:%|Cr|crore)?$")
_COL_NOT = re.compile(r"a year earlier|year ago|previous|last year|earlier|\bp\s*/\s*[eb]\b|\broe\b|\broce\b|market|\bvalue\b|share|return|"
                      r"\bcagr\b|\bprice|\bweight|dividend|\bdebt\b|\byield|five-year|\d+[- ]year|\bttm\b|four quarters|per share target|"
                      r"guidance|target|\bexpect|order|capex|\bdays\b|\bh[12]\b|9m|half", re.I)


def _text_of(h: str) -> str:
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", h))).replace("\xa0", " ").strip()


def table_candidates(t: str) -> List[Dict[str, Any]]:
    """The marks a company table could take, before any filing is read: offsets inside the table's HTML. Pure."""
    cap = _CAPTION.search(t)
    cap_text = _text_of(cap.group(1)) if cap else ""
    if _HALF.search(cap_text) or _NOT_FILED.search(cap_text):
        return []
    rows = list(_ROW.finditer(t))
    if len(rows) < 2:
        return []
    head = [_text_of(c.group(2)) for c in _CELL.finditer(rows[0].group(1))]
    cap_periods = {(p[2], p[3]) for p in period_spans(cap_text)}
    cols: Dict[int, Tuple[date, str]] = {}
    for i, hd in enumerate(head):
        if i == 0 or _COL_NOT.search(hd) or _HALF.search(hd):
            continue
        own = {(p[2], p[3]) for p in period_spans(hd)}
        if len(own) > 1 or (own and _NOT_FILED.search(hd)):
            continue
        period = next(iter(own)) if own else (next(iter(cap_periods)) if len({p[0] for p in cap_periods}) == 1 else None)
        if period is None:
            continue
        measure = hd if _STMT.search(hd) else (cap_text if own and _STMT.search(cap_text) and not _COL_NOT.search(cap_text) else "")
        if not measure:
            continue
        cols[i] = period
    if not cols:
        return []
    out: List[Dict[str, Any]] = []
    for r in rows[1:]:
        cells = list(_CELL.finditer(r.group(1)))
        if not cells:
            continue
        link = _STOCK.search(cells[0].group(2))
        if not link:
            continue
        sym = htmlmod.unescape(link.group(1))
        done: Set[date] = set()
        for i, c in enumerate(cells):
            if i not in cols or cols[i][0] in done:
                continue
            inner = c.group(2)
            txt = _text_of(inner)
            if "<a" in inner.lower() or 'class="fsrc"' in inner or not _CELL_FIG.match(txt):
                continue                                # a link, a mark, a blank ("–"), a footnote (*, †, a letter) or words: no mark
            base = r.start(1) + c.start(2)
            out.append({"start": base, "end": base + len(inner), "symbol": sym, "end_date": cols[i][0].isoformat(), "period": cols[i][1],
                        "figure": inner, "sentence": f"table: {cap_text} | {head[i]} | {_text_of(cells[0].group(2))}"})
            done.add(cols[i][0])
    return out


# ------------------------------------------------------------------------------------------------------------------------------ the marks
def label(name: str, period_words: str, filed: str) -> str:
    """The mark's title, as the page lists it: honest about what it links to."""
    return f"{short_name(name)}: check in the company's results for {period_words}, filed {sources.day_words(filed)}"


def mark_html(figure: str, name: str, period_words: str, filing: Dict[str, Any]) -> Optional[str]:
    """The figure wrapped in its mark, or None when the filing's src fails sources.check (the figure then stays as it is)."""
    src = sources.check({"doc": f"{short_name(name)}, results for {period_words}", "url": filing.get("link"), "date": filing.get("filed"),
                         "kind": "results"})
    if not src or not src.get("url"):
        return None
    href = filing.get("kept") or sources.href(src)
    t = htmlmod.escape(label(name, period_words, src["date"]), quote=True)
    return f'<a class="{sources.CLASS}" href="{htmlmod.escape(href, quote=True)}" title="{t}" target="_blank" rel="noopener noreferrer">{figure}</a>'


def apply_marks(sections: List[Dict[str, Any]], cands: List[Dict[str, Any]], names: Dict[str, str],
                filings: Dict[Tuple[str, str], Dict[str, Any]]) -> int:
    """Each candidate whose (symbol, period end) has a stored filing gets its mark, in place; returns the number of marks. The figure's text is
    checked unchanged at its place before the mark goes in (the sections changed since the candidates were read: no mark there)."""
    n = 0
    by: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}
    for c in cands:
        if (c["symbol"], c["end_date"]) in filings:
            by.setdefault((c["section"], c["field"]), []).append(c)
    for (si, field), cs in by.items():
        h = sections[si].get(field) or ""
        for c in sorted(cs, key=lambda c: -c["start"]):          # from the end, so earlier offsets stay right
            if h[c["start"]:c["end"]] != c["figure"]:
                continue
            m = mark_html(c["figure"], names.get(c["symbol"]) or c["symbol"], c["period"], filings[(c["symbol"], c["end_date"])])
            if not m:
                continue
            h = h[:c["start"]] + m + h[c["end"]:]
            n += 1
        sections[si][field] = h
    return n


# ------------------------------------------------------------------------------------------------------------------------------ filings
FEED_SQL = """
SELECT id, kind, symbol, title, link, item_date, category, source FROM feed_items
WHERE kind IN ('result', 'news') AND symbol = ANY($1::text[]) AND item_date BETWEEN $2 AND $3
  AND (source = 'FinEdge results calendar'
       OR (source = 'Exchange filing' AND link LIKE 'https://%' AND (kind = 'result' OR lower(category) LIKE 'outcome of board meeting%')))
"""
HISTORY_SQL = """
SELECT h.link, h.symbol, h.filed, h.fy, h.quarter, h.state, h.reason, (p.link IS NOT NULL) AS kept
FROM doc_history h LEFT JOIN document_pages p ON p.link = h.link
WHERE h.kind = 'Results filing' AND h.symbol = ANY($1::text[]) AND h.filed BETWEEN $2 AND $3
"""
NAMES_SQL = "SELECT symbol, name, bse_code FROM companies WHERE symbol = ANY($1::text[])"
GONE = re.compile(r"^HTTP (?:404|410)\b")


def pick_filings(pairs: Set[Tuple[str, str]], feed: Iterable[Dict[str, Any]], history: Iterable[Dict[str, Any]],
                 bse: Dict[str, str]) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """{(symbol, period end): {"link", "filed", "kept"?}} for the pairs whose results filing FinLit stores. Pure. The feed's rows (the
    exchange's filings and the results calendar's dates) and the filing history's (fiscal year and quarter); the earliest filing of a pair wins
    (the feed's first on the same day); a link the history found gone (HTTP 404 or 410) is linked through FinLit's kept copy when FinLit keeps
    its text, and otherwise not at all."""
    from ..ask.figcheck import filing_id
    from ..calendars import SOURCE_RESULTS
    from ..results import FILING_SOURCE, is_declaration, period_in_title, quarter_end_before
    hist = list(history)
    gone = {h["link"]: bool(h.get("kept")) for h in hist if h.get("state") == "failed" and GONE.search(str(h.get("reason") or ""))}
    found: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def offer(key: Tuple[str, str], link: str, filed: date, order: Tuple[Any, ...]) -> None:
        if key not in pairs or not link:
            return
        f = {"link": link, "filed": filed.isoformat(), "order": order}
        if link in gone:
            if not gone[link]:
                return
            f["kept"] = "/filing/" + filing_id(link) + "/1"      # the /filing page's own id (ask/figcheck.filing_id), one definition
        if key not in found or order < found[key]["order"]:
            found[key] = f

    feed = list(feed)
    meetings = {(str(r.get("symbol") or ""), r["item_date"]) for r in feed if r.get("source") == SOURCE_RESULTS and isinstance(r.get("item_date"), date)}
    for r in feed:
        if not isinstance(r.get("item_date"), date) or r.get("source") != FILING_SOURCE:
            continue
        sym0 = str(r.get("symbol") or "")
        low = str(r.get("title") or "").lower()
        # the results themselves (results.is_declaration), or the outcome of the board meeting the results calendar names for that day (the
        # feed keeps many results outcomes as news, titled "Outcome of the Board Meeting held on ..."), never a clarification or an intimation
        outcome = (str(r.get("category") or "").lower().startswith("outcome of board meeting") and "clarification" not in low
                   and "intimation" not in low and any((sym0, r["item_date"] + timedelta(days=k)) in meetings for k in (-1, 0, 1)))
        if not (is_declaration(r.get("source"), r.get("category"), r.get("title")) or outcome):
            continue
        # the period the title names; the feed keeps the exchange's subject cut at about 165 characters, so most titles lose "period ended ...",
        # and then the quarter that ended last before the filing (results.assign's rule), when the filing is within 75 days of it (results are
        # due 45 days after a quarter, 60 after the year)
        end = period_in_title(r.get("title") or "")
        if end is None or not (0 < (r["item_date"] - end).days <= 400):
            end = quarter_end_before(r["item_date"])
            if (r["item_date"] - end).days > 75:
                continue
        sym = bse.get(str(r.get("symbol") or ""), str(r.get("symbol") or "").upper())
        offer((sym, end.isoformat()), r.get("link") or "", r["item_date"], (r["item_date"], 0, r.get("id") or 0))
    for h in hist:
        end = fy_quarter_end(int(h.get("fy") or 0), int(h.get("quarter") or 0))
        if end and isinstance(h.get("filed"), date):
            offer((str(h.get("symbol") or ""), end.isoformat()), h.get("link") or "", h["filed"], (h["filed"], 1, 0))
    return {k: {x: y for x, y in v.items() if x != "order"} for k, v in found.items()}


# ------------------------------------------------------------------------------------------------------------------------------ serving
FLAG = "learn_source_marks"         # the off switch (migration 335; Console > Feature switches), read at most every FLAG_TTL seconds
FLAG_TTL = 20
_flag: Dict[str, Any] = {"at": float("-inf"), "on": False}


async def switched_on(conn) -> bool:
    """Whether the marks are on. Off when the switch says so, when its row is missing, or when it cannot be read (the report is then served
    as written, unmarked)."""
    if time.monotonic() - _flag["at"] > FLAG_TTL:
        try:
            on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:
            on = False
        _flag.update(at=time.monotonic(), on=on)
    return _flag["on"]


def reset() -> None:
    """Forget the cached switch (an administrator changed it; tests)."""
    _flag["at"] = float("-inf")


STATS: Dict[str, Any] = {"served": 0, "switchedOff": 0, "withMarks": 0, "marks": 0, "failed": 0, "lastError": None, "lastErrorAt": None, "lastMs": None}
_CANDS: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_NAMES: Dict[str, Tuple[float, Dict[str, str], Dict[str, str]]] = {}
CACHE_N = 256                       # report views kept (each a few kilobytes)
NAMES_TTL = 6 * 3600


def _digest(sections: List[Dict[str, Any]], names: Dict[str, str]) -> str:
    h = hashlib.blake2b(digest_size=16)
    for s in sections:
        for k in ("lead", "body_html"):
            h.update((s.get(k) or "").encode())
            h.update(b"\x00")
        h.update(b"\x01" if s.get("locked") else b"\x02")
    h.update(repr(sorted(names.items())).encode())
    return h.hexdigest()


def _keep(cache: Dict[str, Any], key: str, value: Any) -> None:
    if len(cache) >= CACHE_N:
        for k in sorted(cache, key=lambda k: cache[k][0])[:CACHE_N // 4]:
            cache.pop(k, None)
    cache[key] = value


async def _names(conn, symbols: List[str]) -> Tuple[Dict[str, str], Dict[str, str]]:
    key = hashlib.blake2b(",".join(sorted(symbols)).encode(), digest_size=16).hexdigest()
    hit = _NAMES.get(key)
    if hit and time.time() - hit[0] < NAMES_TTL:
        return hit[1], hit[2]
    rows = await conn.fetch(NAMES_SQL, symbols)
    names = {r["symbol"]: r["name"] for r in rows if r["name"]}
    bse = {str(r["bse_code"]): r["symbol"] for r in rows if r["bse_code"]}
    _keep(_NAMES, key, (time.time(), names, bse))
    return names, bse


async def add(conn, doc: Dict[str, Any], figs: Optional[Dict[str, Any]]) -> int:
    """The served doc's sections with their filing marks, in place; returns the number of marks. Never raises: on any error the sections are
    left exactly as they were (fail-open) and the error is counted."""
    t0 = time.perf_counter()
    STATS["served"] += 1
    sections = doc.get("sections") or []
    before = [(s.get("lead"), s.get("body_html")) for s in sections]
    try:
        if not await switched_on(conn):
            STATS["switchedOff"] += 1
            return 0
        linked = {htmlmod.unescape(m.group(1)) for x in sections for m in _STOCK.finditer(x.get("body_html") or "")}
        symbols = sorted(set((figs or {}).get("companies") or {}) | linked)
        if not symbols or not sections:
            return 0
        names, bse = await _names(conn, symbols)
        if not names:
            return 0
        dg = _digest(sections, names)
        hit = _CANDS.get(dg)
        cands = hit[1] if hit else candidates(sections, names)
        if not hit:
            _keep(_CANDS, dg, (time.time(), cands))
        if not cands:
            return 0
        pairs = {(c["symbol"], c["end_date"]) for c in cands}
        syms = sorted({p[0] for p in pairs})
        ends = [date.fromisoformat(p[1]) for p in pairs]
        lo, hi = min(ends), max(ends) + timedelta(days=150)     # results are filed within 60 days of a quarter's end (90 for the year)
        codes = [c for c, s in bse.items() if s in syms]
        feed = [dict(r) for r in await conn.fetch(FEED_SQL, syms + codes, lo, hi)]
        hist = [dict(r) for r in await conn.fetch(HISTORY_SQL, syms, lo, hi)]
        filings = pick_filings(pairs, feed, hist, bse)
        n = apply_marks(sections, cands, names, filings)
        if n:
            STATS["withMarks"] += 1
            STATS["marks"] += n
        return n
    except Exception as e:      # fail-open: the report as it was, unmarked
        for s, (lead, body) in zip(sections, before):
            for k, v in (("lead", lead), ("body_html", body)):
                if v is not None or k in s:
                    s[k] = v
        STATS["failed"] += 1
        STATS["lastError"] = f"{type(e).__name__}: {str(e)[:160]}"
        STATS["lastErrorAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        log.exception("source marks: %s served unmarked", doc.get("doc_id"))
        return 0
    finally:
        STATS["lastMs"] = round((time.perf_counter() - t0) * 1000, 1)
