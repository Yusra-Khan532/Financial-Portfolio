"""The fund answer (the coordinator, 27 Dec 2026): a question about one mutual fund, two funds' overlap, the funds that hold a stock, one thing
about a fund (its returns, cost, holdings, managers, falls or risk), or an ETF's price against its NAV, answered as a document
(ask/answerdoc.py) from FinLit's own fund reads. Nothing is estimated: a figure not held is left out or said to be not held.

    asked(question, page_symbol, page)   which of these the question is, or None: strict, so a company's question never lands here
    build(gw, pool, ask, question, ...)  the document, or None (no fund found, a read failed)

Rules (the coordinator's, 27 Dec 2026):
  - 10 years is worked out from the fund's stored NAV series by the same day rule and formula as the 1, 3 and 5-year figures (finlit/mf.py
    trailing_returns), only where the series reaches back ten years to the day, and only when the 5-year figure worked out the same way from
    the series equals the served one. Labelled "worked out by FinLit from the fund's NAVs"; the median has none ("not worked out", no rank).
  - An index fund is compared with the funds that follow the same index (the list's index tag), never with every index fund.
  - Two funds with a like name: ask which, never guess. Never "best"; a "which fund" ranking question is not this file's.
  - Overlap uses the one rule of the portfolio page and the compare page (mfportfolio/spread.py: shares_of, pair_overlap, no_isin_weight),
    imported, never copied: a fund whose share part is more than 5% without an ISIN is "Not known", never a 0% overlap.
Information only, not investment advice. Pure but for the reads: tested (tests/test_answer_fund.py)."""
from __future__ import annotations

import copy
import json
import logging
import re
import statistics
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import fundnames
from .answerfill import _Doc
from ..mfportfolio.spread import NO_ISIN_MAX, no_isin_weight, pair_overlap, shares_of, stock_key

log = logging.getLogger(__name__)

DOC_TYPE = "fund" if "fund" in D.TYPES else "report"           # ANSWER-FORMAT adds "fund" to the types; until then a report
SUBJECT = "fund" if "fund" in D.schema()["properties"]["subject"]["properties"]["kind"]["enum"] else "general"     # the page's subject kinds may gain "fund"
LIST_SRC = "FinLit fund list (AMFI NAVs, figures worked out by FinLit)"
NAV_SRC = "AMFI NAV file, on FinLit's fund page"
TER_SRC = "AMFI expense ratio (TER) file"
TEN_SRC = "Worked out by FinLit from the fund's NAVs"
FACTS_SRC = "The fund house's scheme page, read by FinLit"
HOLD_SRC = "FinLit's store of fund portfolios (the latest monthly disclosures)"
_ADDRESS = re.compile(r"https?://|www\.|[a-z0-9]\.(?:com|in|org|net|gov)\b", re.I)


def _source_name(held: Dict[str, Any], other: str) -> str:
    """The stored source's name without a web address: "AMFI fund performance", not "... (amfiindia.com/...)"; the address is the source's link."""
    name = re.sub(r"\(([^()]*)\)", lambda m: "" if _ADDRESS.search(m[1]) else m[0], str(held.get("source") or ""))
    return " ".join(w for w in name.split() if not _ADDRESS.search(w)) or other
GROSS = 10.0                    # the made-up yearly return before costs in the cost table (the coordinator: "made-up 10% a year" stays in the title)
LUMP = 100000                   # Rs 1 lakh
COST_YEARS = 20
AT_NAV = 0.25                   # an ETF's price this close to its NAV (percent) is "about at NAV"
HOLD_ROWS, HOLD_AUTO = 10, 6    # holdings table: ten rows in Detailed, six on Auto
SECTOR_BARS = 6
SHARED_ROWS = 8
LEVEL, WELL = 1.0, 3.0          # percentage points: closer than LEVEL is "about level with", further than WELL is "well ahead of / behind"
IN_LINE = 0.2                   # an index fund this close to its median over one year and five is "in line with" it
SAME_CAPTURE, SAME_FALL = 5.0, 1.0   # down capture within 5 points of 100, a largest fall within 1 point of the median's: about the same, neither side
NO_REASON = 3.0                 # a year this far from the median: FinLit says it holds no reason
MISSING_NAMED = 6               # houses with no portfolio held: the largest six named, then "and n more"
TOP_HOUSES = 10                 # a house among the ten largest missing: line one says the list is of the funds FinLit holds
FRACTIONS = ((0.1, "a tenth"), (0.2, "a fifth"), (0.25, "a quarter"), (1 / 3, "a third"), (0.4, "two-fifths"), (0.5, "half"), (0.6, "three-fifths"),
             (2 / 3, "two-thirds"), (0.75, "three-quarters"), (0.8, "four-fifths"), (0.9, "nine-tenths"))

# ------------------------------------------------------------------------------------------------ what was asked
HOUSES = ("360 ONE", "Aditya Birla", "Angel One", "Axis", "Bajaj", "Bandhan", "Baroda", "BNP", "Canara", "Capitalmind", "DSP", "Edelweiss", "Franklin",
          "Groww", "HDFC", "Helios", "HSBC", "ICICI", "Invesco", "ITI", "Jio", "JM", "Kotak", "LIC", "Mahindra", "Mirae", "Motilal", "Navi", "Nippon",
          "Old Bridge", "Parag Parikh", "PPFAS", "PGIM", "Quant", "Quantum", "Samco", "SBI", "Shriram", "Sundaram", "Tata", "Taurus", "Trust", "Union",
          "UTI", "WhiteOak", "Zerodha", "Unifi", "Abakkus", "Wealth Company", "Choice")
# the listed companies that carry a fund house's name: "HDFC Bank", "Tata Motors", "SBI Life" are companies, never funds
COMPANY_AFTER = r"(?:Bank|Life|Motors?|Securities|Steel|Power|Consumer|Chemicals|Capital|Elxsi|Communications|Ergo|General|AMC|Asset Management|Finance|Finserv|Housing|Cards|Investment|Technologies|Tech|Coffee|Comm|Teleservices|Industries|Pharma|Sons|Global|Realty|Lombard|Direct|Ltd|Limited|Prudential Life|Bank's|Corp\w*|Cement|Agro|Energy|Logistics|Shares|Stock|share|stock)\b"
CATEGORY = (r"etf(?:\s+[\w&-]+){0,3}?\s+bees|fund|scheme|etf|bees|flexi ?cap|large ?cap|mid ?cap|small ?cap|multi ?cap|large (?:&|and) mid ?cap|focused|value|contra|elss|tax saver|"
            r"index|nifty(?: next)? \d+|sensex|liquid|arbitrage|hybrid|balanced advantage|multi asset|gilt|bond|overnight|money market|dividend yield|"
            r"bluechip|equity savings|ultra short|short duration|psu|banking (?:&|and) psu|corporate bond|dynamic|fof|fund of funds")
_BRAND = "|".join(re.escape(h) for h in sorted(HOUSES, key=len, reverse=True))
_NAME = re.compile(rf"\b(?:{_BRAND})\b(?!\s+{COMPANY_AFTER})(?:\s+[\w&'.-]+){{0,5}}?\s+(?:{CATEGORY})\b(?:\s+(?:index fund|fund|etf|bees|plan))*", re.I)
_BEES = re.compile(r"\b([a-z]+)(?:\s+\d+)?\s?bees\b", re.I)                  # "Nifty 50 BeES" and "Nifty BeES" are NIFTYBEES
_CALC = re.compile(r"\bgrow to\b|\bat \d+(?:\.\d+)?% a year\b|\bcost me over\b|\bemi\b|\brule of 72\b|\bpresent value\b|\breal return\b|\bcagr if\b|"
                   r"\bto get back\b|\bdouble\b", re.I)
_RANKING = re.compile(r"\bwhich (?:mutual )?funds? should\b|\bbest\b|\btop \d+ funds\b|\bwhich\b[^?]*\b(?:lowest|highest|cheapest|least|beaten)\b|"
                      r"\bwhich (?:[\w-]+ )*(?:funds?|etfs?) (?:have|has|give|gives)\b", re.I)
_HOLDS = re.compile(r"\b(?:which|what|how many) (?:mutual )?funds? (?:hold|own|have)\b|\bfunds? (?:that )?(?:hold|own)s? (?:the most of )?(?:this|the|it)\b|"
                    r"\bwho holds\b", re.I)
_OVERLAP = re.compile(r"\boverlap", re.I)
_COST_SUM = re.compile(r"\bcost me over\b", re.I)
PAGE_WHATS = ("risk", "cost", "managers", "falls", "holdings")       # things only a fund has, asked on its page without "this fund"
_IDEA = re.compile(r"\bwhat (?:is|are) (?:a|an)\b|\bwhat does\b[^?]*\bmean\b|\bdifference between\b|\bwhy does it matter\b|\bhow (?:is|are)\b[^?]*\bworked out\b|"
                   r"\bexplain\b|\bmeaning of\b", re.I)
_MANY = re.compile(r"\b(?:funds|etfs|schemes)\b|\bmutual funds\b", re.I)     # funds in general, not the page's
_THIS = re.compile(r"\b(?:this|the) (?:fund|scheme|etf)\b", re.I)
_REGULAR = re.compile(r"\bregular\b", re.I)
WHAT = (("premium", r"\bpremium\b|\bdiscount\b"), ("liquidity", r"\bliquid(?:ity)?\b(?! fund)|\bvolume\b|bid-ask|market makers?"),
        ("tracking", r"\btracking\b"), ("managers", r"\bmanagers?\b|\bmanaged\b"),
        ("risk", r"\bsharpe\b|\bstandard deviation\b|\bdrawdown\b|\bvolatil"), ("falls", r"\bmarket falls?\b|\bfalls?\b|\bcrash|\bdown markets?\b|\bfell\b"),
        ("cost", r"\bexpense ratio\b|\bter\b|\bexit load\b|\bcosts?\b|\bfees?\b"),
        ("holdings", r"\bholdings\b|\bsector weights?\b|\bportfolio\b|\bwhat (?:is in|does it hold)\b|\bconcentrated\b|\bholds?\b"),
        ("returns", r"\breturns?\b|\bperformance\b|\bcagr\b"))
_PAGE_FUND = re.compile(r"^/funds/(\d{1,7})\b")
_PAGE_ETF = re.compile(r"^/etfs/([A-Z0-9&-]{2,20})\b", re.I)


def names_in(question: str) -> List[str]:
    """The fund names a question writes: a fund house's name followed, within a few words, by a fund word or a category ("HDFC Flexi Cap",
    "UTI Nifty 50 Index Fund"); never a company that carries a fund house's name ("HDFC Bank"). Pure."""
    out: List[str] = []
    for m in _NAME.finditer(question or ""):
        name = " ".join(m.group(0).split())
        if fundnames.about_company(question, m.start(), m.end()):
            continue                                       # "Is HDFC a large cap?", "SBI fund raising plan": the company, not a fund
        if name.lower() not in (n.lower() for n in out):
            out.append(name)
    for name in fundnames.from_list(question):             # "Kotak Emerging Equity"
        if not any(name.lower() in n.lower() or n.lower() in name.lower() for n in out):
            out.append(name)
    for m in _BEES.finditer(question or ""):
        if not any("bees" in n.lower() for n in out):
            out.append(m.group(1) + " BeES")
    return out


def asked(question: str, page_symbol: Optional[str] = None, page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Which fund question this is, or None. Strict: only a question that names a fund (or asks of "this fund" on a fund's page), asks how two named
    funds overlap, or asks which funds hold the stock of the page. A sum (SIP, CAGR, EMI), a ranking ("which fund should I buy", "the lowest
    tracking error") and an idea ("what is NAV") are not this file's. Pure."""
    q = " ".join(str(question or "").split())
    sum_too = bool(_COST_SUM.search(q)) and bool(re.search(r"\bexpense ratio\b|\bter\b", q, re.I))   # MFD-16: the ratio is held, the sum is said not to be
    if not q or (_CALC.search(q) and not sum_too):
        return None
    if _HOLDS.search(q) and not names_in(q):
        return {"shape": "holds", "symbol": str(page_symbol).upper()} if page_symbol and not _PAGE_FUND.match(page or "") else None
    if _RANKING.search(q):
        return None
    names = names_in(q)
    on_page = _PAGE_FUND.match(page or "") or _PAGE_ETF.match(page or "")
    whats_seen = [k for k, rx in WHAT if re.search(rx, q, re.I)]
    of_page = on_page and (_THIS.search(q) or (whats_seen and whats_seen[0] in PAGE_WHATS and not _IDEA.search(q) and not _MANY.search(q)))
    if _PAGE_FUND.match(page or "") and not names and re.search(r"\betfs?\b", q, re.I):
        of_page = False                                    # an ETF asked about on a fund's page is not that fund
    if not names and not of_page:                          # on a fund's page, "Is there an exit load?" asks of that fund; "What is an exit load?" doesn't
        return None
    plan = "Regular" if _REGULAR.search(q) else "Direct"
    whats = [k for k, rx in WHAT if re.search(rx, q, re.I)]
    base = {"names": names, "plan": plan, "page": page if on_page and not names else None, **({"sum": True} if sum_too else {})}
    if _OVERLAP.search(q):
        return {**base, "shape": "overlap"} if len(names) == 2 else None
    if len(names) >= 2:
        return {**base, "shape": "compare"}                # two named funds side by side: returns, falls, cost, overlap; never a winner
    etf = any("bees" in n.lower() or re.search(r"\betf\b", n, re.I) for n in names) or bool(_PAGE_ETF.match(page or "") and not names)
    if etf and whats[:1] and whats[0] in ("premium", "liquidity"):
        return {**base, "shape": "etf", "what": whats[0]}
    if whats and whats[0] in ("premium", "liquidity", "tracking"):
        return None
    if len(whats) == 1 or (whats and whats[0] in ("managers", "risk", "falls")):
        return {**base, "shape": "single", "what": whats[0]}
    return {**base, "shape": "fund"}


# ------------------------------------------------------------------------------------------------ finding the fund
FILLER = frozenset({"fund", "plan", "scheme", "direct", "regular", "growth", "option", "the", "india", "mutual", "of", "an", "a"})


def _tokens(name: str) -> List[str]:
    t = re.sub(r"\([^()]*\)", " ", str(name or "").lower()).replace("&", " and ")
    t = re.sub(r"\b(mid|small|large|multi|flexi) cap\b", r"\1cap", t)
    return [w for w in re.findall(r"[a-z0-9]+", t) if w not in FILLER]


def tidy(name: str) -> str:
    """A fund's name as an answer writes it: without "(erstwhile ...)" and spaces cleaned."""
    n = " ".join(re.sub(r"\s*\((?:erstwhile|formerly)[^)]*\)", "", str(name or "")).split())
    return re.sub(r"^([A-Za-z0-9&.]+(?: [A-Za-z0-9&.]+)?) - ", r"\1 ", n)          # "UTI - Large Cap Fund" -> "UTI Large Cap Fund"


def scheme(name: str) -> str:
    """The scheme alone: "Alpha Flexi Cap Fund - Direct Plan - Growth" -> "Alpha Flexi Cap Fund", since every plan of it holds the same shares."""
    n = re.sub(r"\s*[-\u2013(]\s*(?:direct|regular|growth|idcw|dividend)\b.*$", "", tidy(name), flags=re.I)
    return re.sub(r"\s+(?:direct|regular)(?: plan)?(?: growth(?: option)?)?$", "", n, flags=re.I) or tidy(name)


def pick(asked_name: str, groups: Sequence[Dict[str, Any]]) -> Tuple[str, Any]:
    """("one", group) when one fund of the search answer is the one named, ("which", [groups]) when two or more are as like it, ("none", None)
    when none holds every word of the name. Pure."""
    want = set(_tokens(asked_name))
    hits = []
    for g in groups:
        house = set(_tokens(g.get("amc")))
        have = set(_tokens(g.get("name"))) | house
        if want and want <= have:
            hits.append((g, set(_tokens(g.get("name"))) - want - house - {"etf"}))      # the house's name and "ETF" say nothing about which fund
    if not hits:
        return "none", None
    exact = [g for g, extra in hits if not extra]
    if len(exact) == 1:
        return "one", exact[0]
    if len(hits) == 1:
        return "one", hits[0][0]
    return "which", [g for g, _ in hits[:3]]


def variant(group: Dict[str, Any], plan: str) -> Optional[Dict[str, Any]]:
    """The plan's Growth option of a fund (search answer group), or None."""
    for v in group.get("variants") or []:
        opt = str(v.get("option") or "")
        if v.get("plan") == plan and v.get("active", True) and re.search(r"growth", opt, re.I) and not re.search(r"idcw|dividend|bonus", opt, re.I):
            return v
    return None


async def _read(gw: Any, path: str, subject: str, params: Optional[Dict[str, Any]] = None) -> Any:
    try:
        return await (gw.json(path, params, subject=subject) if params else gw.json(path, subject=subject))
    except Exception:                                      # noqa: BLE001 (a part not read is left out)
        return None


async def find(gw: Any, name: str, plan: str) -> Tuple[str, Any]:
    """("one", variant), ("which", [names]) or ("none", None), from FinLit's fund search."""
    got = await _read(gw, "/api/mf/search", "Fund search", {"q": name[:80], "limit": 10})
    kind, g = pick(name, (got or {}).get("items") or [])
    if kind == "which":
        return kind, [tidy(x["name"]) for x in g]
    if kind == "one":
        v = variant(g, plan) or variant(g, "Direct" if plan == "Regular" else "Regular") or variant(g, "Unspecified")
        return ("one", {**v, "fund": tidy(g["name"])}) if v else ("none", None)
    return "none", None


# ------------------------------------------------------------------------------------------------ the 10-year return
def worked_return(series: Dict[str, Any], key: str, months: int) -> Optional[Tuple[float, str, str]]:
    """(percent a year, start date, end date) from one range of a fund page's NAV series, by mf.trailing_returns' rule: the start NAV is the
    first of the range (the latest on or before the date `months` before the last NAV, at most MAX_STALE days before it), the rate is
    (end / start) ** (365 / days) - 1. None when the range does not reach back to the day. Pure."""
    from ..mf import MAX_STALE, shift_months, unit_ratio
    s = (series or {}).get(key) or {}
    t, v = s.get("t") or [], s.get("v") or []
    if len(t) < 2 or len(t) != len(v) or not isinstance(v[0], (int, float)) or v[0] <= 0:
        return None
    start, end = date.fromisoformat(t[0]), date.fromisoformat(t[-1])
    target = shift_months(end, months)
    span = (end - start).days
    if start > target or (target - start).days > MAX_STALE or span <= 0:
        return None
    return (unit_ratio(v[-1] / v[0], months) ** (365.0 / span) - 1) * 100, t[0], t[-1]


def ten_year(detail: Dict[str, Any]) -> Optional[Tuple[float, str, str]]:
    """The 10-year return worked out from the page's series, only when the 5-year figure worked out the same way equals the served one."""
    five = worked_return(detail.get("series") or {}, "5Y", 60)
    served = (((detail.get("returns") or {}).get("5y")) or {}).get("value")
    if five is None or not isinstance(served, (int, float)) or round(five[0], 2) != round(served, 2):
        return None
    return worked_return(detail.get("series") or {}, "10Y", 120)


# ------------------------------------------------------------------------------------------------ words
_SMALL = {"of", "and", "the", "for", "in", "&"}
SHOUTED = {"HDFC", "ICICI", "SBI", "LIC", "NTPC", "ONGC", "BPCL", "HPCL", "GAIL", "BHEL", "NMDC", "IRFC", "IRCTC", "NHPC", "SJVN", "CDSL", "IIFL", "KPIT",
           "LTIM", "HDFC", "IDFC", "RBL", "TVS", "MRF", "SRF", "DLF", "UPL", "ACC", "ABB", "REC", "PFC", "HCL", "BSE", "IEX", "ITC", "AU"}


def holding_name(name: Any) -> str:
    """A holding's name as a reader writes it: "EQ - HDFC BANK LIMITED" -> "HDFC Bank Limited"; a name in mixed case stays as filed."""
    n = re.sub(r"^\s*(?:EQ|EQUITY|SHARES?)\s*[-:]\s*", "", " ".join(str(name or "").split()), flags=re.I)[:80]
    if n.isupper():
        words = n.split()
        n = " ".join(w.lower() if w.lower() in _SMALL and i else w if w.strip(".,()") in SHOUTED or (len(w) <= 3 and w.isalpha() and w != "LTD") else w.capitalize()
                     for i, w in enumerate(words))
    for end in (" Limited", " Ltd.", " Ltd", " (India)"):  # the name FinLit uses for the company elsewhere: "HDFC Bank", not "HDFC Bank Limited"
        n = n.removesuffix(end)
    return n or "Not named"


def fact_text(fact: Any) -> str:
    """A fund fact's value as text ("Nifty 500 TRI"), '' when the route says it is unavailable."""
    v = fact.get("value") if isinstance(fact, dict) else fact
    return " ".join(str(v).split()) if isinstance(v, (str, int, float)) and str(v).strip() else ""


def fact_number(fact: Any) -> Optional[float]:
    """The number of a fact written as text ("1.29% a year" -> 1.29), or None."""
    v = fact.get("value") if isinstance(fact, dict) else fact
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*%", str(v or ""))
    return float(m.group(1)) if m else None


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def category_words(category: Any) -> str:
    """"Equity Scheme - Flexi Cap Fund" -> "flexi cap"."""
    c = re.sub(r"^.*? - ", "", str(category or "")).strip()
    c = re.sub(r"\s+Funds?$", "", c, flags=re.I)
    keep = {"ELSS", "ETF", "ETFs", "FoF", "PSU"}
    return " ".join(w if w in keep else w.lower() for w in c.split()) or "similar"


INDEX_TAGS = {"i_nifty50": "Nifty 50", "i_next50": "Nifty Next 50", "i_midcap150": "Nifty Midcap 150", "i_smallcap250": "Nifty Smallcap 250",
              "i_nifty500": "Nifty 500", "i_nifty100": "Nifty 100", "i_sensex": "Sensex", "i_bank": "Nifty Bank", "i_it": "Nifty IT"}


def index_of(row: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """(tag, index name) when an index fund follows exactly one index FinLit tags; else None."""
    if (row.get("x") or {}).get("ckey") != "index-funds":
        return None
    tags = [t for t in (row.get("x") or {}).get("tags") or [] if t in INDEX_TAGS]
    return (tags[0], INDEX_TAGS[tags[0]]) if len(tags) == 1 else None


def compared(gap: float) -> str:
    """How far a fund stood from the median, in words; never "best"."""
    if abs(gap) < LEVEL:
        return "about level with"
    return ("well " if abs(gap) > WELL else "") + ("ahead of" if gap > 0 else "behind")


def fraction(pct: float) -> str:
    """A share in words, the nearest of a tenth to nine-tenths: 41% -> "two-fifths"."""
    return min(FRACTIONS, key=lambda f: abs(f[0] - pct / 100))[1]


def house(amc: Any) -> str:
    """"HDFC Mutual Fund" -> "HDFC"."""
    return re.sub(r"\s+Mutual Fund$", "", " ".join(str(amc or "").split()), flags=re.I)


def houses_missing(rows: Sequence[Dict[str, Any]]) -> Tuple[List[Tuple[str, float]], bool, str]:
    """The fund houses with no portfolio held for the newest month or the one before, largest by money managed first, whether one of them is among
    the ten largest houses, and the two months in words ("November or October 2026"). rows: one per fund {amc, aum, asof}. Pure."""
    by: Dict[str, List[Any]] = {}
    for r in rows:
        h = house(r.get("amc"))
        if not h:
            continue
        got = by.setdefault(h, [0.0, None])
        got[0] += float(r.get("aum") or 0)
        a = str(r.get("asof") or "")[:10] or None
        got[1] = max(got[1] or "", a or "") or None
    newest = max((v[1] for v in by.values() if v[1]), default=None)
    if not newest:
        return [], False, ""
    n = date.fromisoformat(newest)
    prev_end = date(n.year, n.month, 1) - timedelta(days=1)
    words = f"{D.MONTHS[n.month - 1]} or {D.MONTHS[prev_end.month - 1]} {prev_end.year}" if n.year == prev_end.year else f"{D.MONTHS[n.month - 1]} {n.year} or {D.MONTHS[prev_end.month - 1]} {prev_end.year}"
    words = words.replace("Nov ", "November ").replace("Oct ", "October ").replace("Dec ", "December ").replace("Sep ", "September ")
    order = sorted(by.items(), key=lambda kv: -kv[1][0])
    missing = [(h, v[0]) for h, v in order if not v[1] or v[1] < prev_end.isoformat()]
    top = {h for h, _ in order[:TOP_HOUSES]}
    return missing, any(h in top for h, _ in missing), words


def named_list(names: Sequence[str], most: int = MISSING_NAMED) -> str:
    """"A, B, C and 4 more"."""
    if len(names) <= most:
        return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1] if names else ""
    return ", ".join(names[:most]) + f" and {len(names) - most} more"


# ------------------------------------------------------------------------------------------------ the pieces
class _Fund:
    """One fund's reads and the cells made from them."""

    def __init__(self, d: _Doc, code: int, name: str, plan: str, detail: Dict[str, Any], row: Dict[str, Any], peers: Dict[str, Any],
                 port: Optional[Dict[str, Any]], facts: Optional[Dict[str, Any]], same_index: Optional[List[Dict[str, Any]]] = None) -> None:
        self.d, self.code, self.name, self.plan = d, code, name, plan
        self.detail, self.row, self.peers, self.port = detail or {}, row or {}, peers or {}, port
        self.facts = (facts or {}).get("facts") if isinstance((facts or {}).get("facts"), dict) else (facts or {})
        self.x = self.row.get("x") or {}
        self.link = f"/funds/{code}"
        self.ret_day = D.day(self.row.get("retDate") or self.detail.get("retDate"))
        self.index = index_of(self.row)
        self.same_index = same_index if self.index else None
        self.size_cat = category_words(self.row.get("category") or self.detail.get("category"))     # what the size rank is among: the whole category
        self.cat = f"{self.index[1]} index" if self.index and self.same_index else self.size_cat
        self.nav_src = d.source(NAV_SRC, link=self.link, date=self.row.get("retDate"))
        self.list_src = d.source(LIST_SRC, link=self.link, date=self.row.get("retDate"))

    def put(self, cid: str, value: Any, unit: str, period: str, src: Optional[str] = None) -> Optional[str]:
        if value is None:
            return None
        return self.d.put(cid, D.cell(round(value, 2) if isinstance(value, float) else value, unit, period, src or self.list_src))

    # returns ---------------------------------------------------------------------------------------------------------
    def returns(self) -> Dict[str, Dict[str, Optional[str]]]:
        """Cells for 1, 3, 5 (and 10) years: the fund's, the median's and the rank; by the same index for an index fund."""
        out: Dict[str, Dict[str, Optional[str]]] = {}
        for k, field, period in (("1y", "r1y", "1 year"), ("3y", "r3y", "3 years, a year"), ("5y", "r5y", "5 years, a year")):
            per = f"{period} to {self.ret_day}"
            own = self.put(f"r{k}", self.row.get(field), "pct", per, self.nav_src)
            med = rank = None
            if self.same_index is not None:
                vals = [r.get(field) for r in self.same_index if isinstance(r.get(field), (int, float))]
                if own and len(vals) >= 3:
                    med = self.put(f"m{k}", round(statistics.median(vals), 2), "pct", per)
                    mine = self.row.get(field)
                    rank = self.put(f"k{k}", f"{ordinal(1 + sum(v > mine for v in vals))} of {len(vals)}", "text", per)
            else:
                gap = (self.x.get("ex") or {}).get(k)
                if own and isinstance(gap, (int, float)):
                    gid = self.put(f"g{k}", gap, "pct", per)
                    if gid:
                        self.d.cells[f"m{k}"] = D.derive("difference", "the fund's return less its gap to the category median", [own, gid], self.d.cells, "pct", per)
                        med = f"m{k}"
                rk = (self.x.get("rank") or {}).get(k) or {}
                if own and rk.get("rank") and rk.get("of"):
                    rank = self.put(f"k{k}", f"{ordinal(rk['rank'])} of {rk['of']}", "text", per)
            out[k] = {"own": own, "med": med, "rank": rank}
        ten = ten_year(self.detail)
        if ten:
            src = self.d.source(TEN_SRC, link=self.link, date=ten[2])
            out["10y"] = {"own": self.put("r10y", round(ten[0], 2), "pct", f"10 years, a year, {D.day(ten[1])} to {D.day(ten[2])}", src), "med": None, "rank": None}
        elif (self.x.get("age") or 0) >= 10:
            out["10y"] = {"own": None, "med": None, "rank": None}
        return out

    def returns_table(self, r: Dict[str, Dict[str, Optional[str]]]) -> Optional[Dict[str, Any]]:
        label = {"1y": "1 year", "3y": "3 years, a year", "5y": "5 years, a year", "10y": "10 years, a year"}
        rows = []
        for k in ("1y", "3y", "5y", "10y"):
            got = r.get(k)
            if got is None or (k != "10y" and not got["own"]):
                continue
            own = {"cell": got["own"]} if got["own"] else {"text": "not worked out: the NAVs on file don't reach back ten years to the day"}
            med = {"cell": got["med"]} if got["med"] else {"text": "not worked out"}
            rank = {"cell": got["rank"]} if got["rank"] else {"blank": "no rank"}
            rows.append({"cells": {"period": {"text": label[k]}, "own": own, "med": med, "rank": rank}})
        if len(rows) < 2:
            return None
        return {"kind": "table", "title": f"Returns against the median {self.cat} fund",
                "columns": [{"key": "period", "label": "Period", "type": "text", "priority": 1}, {"key": "own", "label": "This fund", "type": "percent", "priority": 1},
                            {"key": "med", "label": f"Median {self.cat} fund", "type": "percent", "priority": 2}, {"key": "rank", "label": "Rank", "type": "text", "priority": 3}],
                "rows": rows}

    def growth_chart(self) -> Optional[Dict[str, Any]]:
        """What Rs 10,000 put in five years ago is worth on each month's last NAV."""
        s = (self.detail.get("series") or {}).get("5Y") or {}
        t, v = s.get("t") or [], s.get("v") or []
        if len(t) < 3 or not v or not v[0]:
            return None
        last: Dict[str, Tuple[str, float]] = {}
        for day_, nav in zip(t, v):
            last[day_[:7]] = (day_, nav)
        pts = [last[m] for m in sorted(last)]
        if pts[0][0] != t[0]:
            pts.insert(0, (t[0], v[0]))
        x = [f"{D.MONTHS[int(p[0][5:7]) - 1]} {p[0][:4]}" for p in pts]
        x[0], x[-1] = D.day(pts[0][0]), D.day(pts[-1][0])     # the first and the last point carry their day
        self.put("k10", 10000, "inr0", "made-up sum")
        return {"kind": "chart", "title": "What {k10} put in five years ago is worth now", "form": "line", "unit": "inr0", "x": x,
                "series": [{"name": "Value", "values": [round(10000 * p[1] / v[0]) for p in pts]}], "source": self.nav_src}

    # costs -----------------------------------------------------------------------------------------------------------
    def cost_cells(self) -> Tuple[Optional[str], Optional[str]]:
        ter = self.row.get("ter")
        src = self.d.source(TER_SRC, link=self.link, date=self.row.get("terDate"))
        own = self.put("ter", ter, "pct2", f"a year, as of {D.day(self.row.get('terDate'))}", src) if isinstance(ter, (int, float)) else None
        peer = self.peers.get((self.row.get("checklist") or {}).get("peer") or "") or {}
        if self.same_index:
            ters = [r.get("ter") for r in self.same_index if isinstance(r.get("ter"), (int, float))]
            mid = round(statistics.median(ters), 3) if len(ters) >= 3 else None
        else:
            mid = peer.get("ter") if isinstance(peer.get("ter"), (int, float)) else None
        med = self.put("mter", mid, "pct2", f"a year, median of {self.cat} funds, {self.plan} plans")
        return own, med

    def cost_table(self) -> Optional[Dict[str, Any]]:
        own, med = self.cost_cells()
        if not own:
            return None
        self.put("lump", LUMP, "inr0", "made-up sum")
        self.put("gross", GROSS, "pctn", "made-up return a year, before costs")
        per = f"after {COST_YEARS} years"

        def grown(rate: float) -> float:
            return LUMP * (1 + GROSS / 100 - rate / 100) ** COST_YEARS
        base = grown(0.0)
        rows = [{"cells": {"what": {"text": "No cost, for comparison"}, "rate": {"text": "none"}, "value": {"cell": self.put("v0", round(base), "inr0", per)}, "lost": {"blank": "nothing"}}}]
        for key, cid, label in (("own", own, f"This fund, {self.plan} plan"), ("med", med, f"Median {self.cat} fund")):
            if not cid:
                continue
            rate = self.d.cells[cid]["value"]
            v = round(grown(rate))
            rows.append({"cells": {"what": {"text": label}, "rate": {"cell": cid}, "value": {"cell": self.put(f"v{key}", v, "inr0", per)},
                                   "lost": {"cell": self.put(f"l{key}", round(base) - v, "inr0", per)}}})
        return {"kind": "table", "title": f"What costs take from {{lump}} in {COST_YEARS} years, at a made-up {{gross}} a year before costs",
                "note": f"Costs as of {D.day(self.row.get('terDate'))}, from AMFI's expense ratio file.",
                "columns": [{"key": "what", "label": "Fund", "type": "text", "priority": 1}, {"key": "rate", "label": "Cost a year", "type": "percent", "priority": 1},
                            {"key": "value", "label": f"Value after {COST_YEARS} years", "type": "money", "priority": 1},
                            {"key": "lost", "label": "Lost to costs", "type": "money", "priority": 2}], "rows": rows}

    def exit_point(self) -> Dict[str, str]:
        e = self.x.get("exit") or {}
        if e.get("state") == "read" and isinstance(e.get("pct"), (int, float)) and e["pct"] > 0:
            self.put("exitpct", e["pct"], "pctn", "exit load", self.list_src)
            if isinstance(e.get("days"), (int, float)):
                self.put("exitdays", e["days"], "days", "exit load")
                return {"claim": "An exit load of up to {exitpct} if sold within {exitdays}.", "meaning": "The fund house's terms set the steps; after that none is charged."}
            return {"claim": "An exit load of up to {exitpct} when sold.", "meaning": "The fund house's terms set when it applies."}
        if e.get("state") == "read":
            return {"claim": "No exit load is charged when it is sold."}
        return {"claim": "FinLit hasn't read its exit load.", "meaning": "The fund house's scheme page names it."}

    def regular_words(self) -> str:
        """The coordinator's line, said once: the Regular plan returns less because it costs more, with its expense ratio."""
        if self.plan != "Direct":
            return ""
        val = fact_number(self.facts.get("terRegular"))
        if val is None:
            return ""
        reg = self.facts.get("terRegular") or {}
        self.put("terreg", val, "pct2", f"a year, Regular plan, as of {D.day(reg.get('asOf'))}", self.d.source(TER_SRC, link=self.link, date=reg.get("asOf")))
        return " The Regular plan returns less, because it costs more: {terreg} a year."

    def fact_cell(self, cid: str, key: str, period: str) -> Optional[str]:
        """A fact of the fund's facts route as a text cell with its own source and day, or None when the route says it is unavailable."""
        fact = self.facts.get(key) or {}
        val = fact_text(fact)
        if not val:
            return None
        src = self.d.source(_source_name(fact, FACTS_SRC), link=fact.get("sourceUrl") or self.link, date=fact.get("asOf"))
        return self.put(cid, val, "text", period, src)

    def facts_words(self) -> str:
        """The fund's own benchmark by name and its risk-o-meter level, for the scope line, where held (the coordinator, 27 Dec 2026)."""
        out = ""
        if self.fact_cell("bench", "benchmark", "benchmark"):
            out += " Benchmark: {bench}."
        if self.fact_cell("risk", "riskometer", "risk-o-meter level"):
            out += " Risk level {risk}, by the fund house."
        return out

    def size_point(self) -> Optional[Dict[str, str]]:
        aum, rk = self.row.get("aum"), self.x.get("aumRank") or {}
        if not isinstance(aum, (int, float)):
            return None
        self.put("aum", aum, "inr_cr", f"quarterly average to {D.day(self.row.get('aumAsOf'))}")
        if rk.get("rank") and rk.get("of"):
            self.put("aumrank", f"{ordinal(rk['rank'])} of {rk['of']}", "text", f"by size, {self.plan} plans")
            self.put("aumof", rk["of"], "count", f"{self.size_cat} funds, {self.plan} plans")
            return {"claim": "It manages {aum}, " + (f"the largest of {{aumof}} {self.size_cat} funds." if rk["rank"] == 1 else f"{{aumrank}} by size among {self.size_cat} funds."),
                    "meaning": f"A quarterly average to {D.day(self.row.get('aumAsOf'))}, all plans together."}
        return {"claim": "It manages {aum}, all plans together.", "meaning": f"A quarterly average to {D.day(self.row.get('aumAsOf'))}."}

    # holdings --------------------------------------------------------------------------------------------------------
    def hold_src(self) -> Optional[str]:
        p = self.port or {}
        if not p.get("holdings"):
            return None
        return self.d.source(_source_name(p, "The fund house's monthly portfolio disclosure"), link=p.get("sourceUrl") or self.link, date=p.get("asOf"))

    def holdings_table(self) -> Optional[Dict[str, Any]]:
        src = self.hold_src()
        if not src:
            return None
        p = self.port or {}
        per = f"share of the fund, {D.day(p.get('asOf'))}"
        lines = sorted([h for h in p["holdings"] if isinstance(h.get("pct"), (int, float)) and str(h.get("assetClass") or "").lower() != "cash"], key=lambda h: -h["pct"])
        if len(lines) < 2:
            return None
        rows = []
        for i, h in enumerate(lines[:HOLD_ROWS]):
            r = {"cells": {"name": {"text": holding_name(h.get("name"))},
                           "pct": {"cell": self.d.put(f"h{i + 1}", D.cell(round(h["pct"], 2), "pct2", per, src))},
                           "sector": {"text": h.get("sector") or h.get("industry") or str(h.get("assetClass") or "other")}}}
            if i >= HOLD_AUTO:
                r["detail"] = True
            rows.append(r)
        summ = p.get("summary") or {}
        count = summ.get("count") if isinstance(summ.get("count"), int) else len(lines)
        self.d.put("hcount", D.cell(count, "count", f"holdings without cash, {D.day(p.get('asOf'))}", src))
        note = None
        if isinstance(summ.get("top10Pct"), (int, float)):
            self.d.put("top10", D.cell(round(summ["top10Pct"], 1), "pct", per, src))
            note = "The ten largest are {top10} of the fund."
        nsh = len(shares_of(p["holdings"], self.code))
        self.d.put("nshares", D.cell(nsh, "count", f"shares held, {D.day(p.get('asOf'))}", src))
        out = {"kind": "table", "title": f"What it holds: the largest of its {{hcount}} holdings, {{nshares}} of them shares, {D.day(p.get('asOf'))}",
               "columns": [{"key": "name", "label": "Holding", "type": "text", "priority": 1}, {"key": "pct", "label": "Share of the fund", "type": "percent", "priority": 1},
                           {"key": "sector", "label": "Sector", "type": "text", "priority": 2}], "rows": rows}
        return {**out, "note": note} if note else out

    def sector_chart(self) -> Optional[Dict[str, Any]]:
        src = self.hold_src()
        secs = [s for s in ((self.port or {}).get("summary") or {}).get("sectors") or [] if isinstance(s.get("pct"), (int, float))][:SECTOR_BARS]
        if not src or len(secs) < 3:
            return None
        return {"kind": "chart", "title": f"Its largest sectors, {D.day((self.port or {}).get('asOf'))}", "form": "bar", "unit": "pct",
                "x": [str(s.get("sector")) for s in secs], "series": [{"name": "Share of the fund", "values": [round(s["pct"], 1) for s in secs]}], "source": src}

    def mix(self) -> Dict[str, float]:
        """What the fund's money is in, as FinLit's portfolio read has it: Indian shares, shares abroad (a share line with a foreign ISIN), debt and
        deposits, cash, other. {} when no portfolio is held."""
        p = self.port or {}
        split = (p.get("summary") or {}).get("assetSplit") or {}
        if not p.get("holdings") or not isinstance(split.get("equity"), (int, float)):
            return {}
        keys = [(stock_key(h, self.code), h.get("pct")) for h in p["holdings"]]
        abroad = sum(v for k, v in keys if k and not k.startswith(("IN:", "noisin:")) and isinstance(v, (int, float)) and v > 0)
        eq = float(split["equity"])
        return {"Indian shares": round(max(eq - abroad, 0.0), 1), "Shares abroad": round(abroad, 1), "Debt and deposits": round(float(split.get("debt") or 0), 1),
                "Cash": round(float(split.get("cash") or 0), 1), "Other": round(float(split.get("other") or 0), 1)}

    def outside(self) -> Optional[str]:
        """The cell of the share of the fund outside shares (debt, deposits, cash, other), or None."""
        m = self.mix()
        if not m:
            return None
        src = self.hold_src()
        return self.d.put("outside", D.cell(round(100 - m["Indian shares"] - m["Shares abroad"], 1), "pct", f"outside shares, {D.day((self.port or {}).get('asOf'))}", src))

    def mix_words(self) -> str:
        """What its money is in, as one sentence of cells: "{mx.0} Indian shares, {mx.1} shares abroad, ..."; '' when nearly all is Indian shares."""
        m = self.mix()
        if not m or m["Indian shares"] > 99.0:
            return ""
        parts = []
        for i, (k, v) in enumerate((k, v) for k, v in m.items() if v >= 0.1):
            self.d.put(f"mx.{i}", D.cell(v, "pct", f"share of the fund, {D.day((self.port or {}).get('asOf'))}", self.hold_src()))
            parts.append(f"{{mx.{i}}} {k[0].lower() + k[1:] if k != 'Indian shares' else k}")
        return "What its money is in: " + ", ".join(parts) + "."

    def mix_chart(self) -> Optional[Dict[str, Any]]:
        """What its money is in: only when a part other than Indian shares is at least 1% of the fund."""
        m = self.mix()
        if not m or m["Indian shares"] > 99.0:
            return None
        return {"kind": "chart", "title": f"What its money is in, {D.day((self.port or {}).get('asOf'))}", "form": "bar", "unit": "pct", "x": list(m),
                "series": [{"name": "Share of the fund", "values": list(m.values())}], "source": self.hold_src()}

    # falls -----------------------------------------------------------------------------------------------------------
    def fall_points(self) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]], List[Tuple[str, str]]]:
        """(fell less, about the same, fell more): down capture in plain words with its base named, and the largest fall against the median's.
        Within 5 points of 100, and within 1 point on the largest fall, a figure is about the same: on neither side (the coordinator)."""
        risk = self.x.get("risk") or {}
        peer = self.peers.get((self.row.get("checklist") or {}).get("peer") or "") or {}
        less: List[Tuple[str, str]] = []
        same: List[Tuple[str, str]] = []
        more: List[Tuple[str, str]] = []
        if self.same_index:
            return less, same, more
        dc = risk.get("downCapture")
        if isinstance(dc, (int, float)):
            self.put("dcap", round(dc), "pctn", "the last 3 years, months the category median fell")
            line = ("It fell about {dcap} as much as the median.", f"In the months the median {self.cat} fund fell, over three years.")
            (same if abs(dc - 100) <= SAME_CAPTURE else less if dc < 100 else more).append(line)
        f3, mf = self.row.get("fall3y"), peer.get("fall")
        if isinstance(f3, (int, float)) and isinstance(mf, (int, float)):
            self.put("fall3y", f3, "pct", "largest fall, month-end NAVs, the last 3 years", self.nav_src)
            self.put("mfall", mf, "pct", f"largest fall, median of {self.cat} funds, the last 3 years")
            line = ("Its largest fall over three years was {fall3y}.", f"The median {self.cat} fund's was {{mfall}}.")
            (same if abs(f3 - mf) <= SAME_FALL else less if f3 > mf else more).append(line)
        return less, same, more

    def falls(self) -> Optional[Dict[str, Any]]:
        """Two sides only when both hold something; else plain points under one heading, with what the money was in beside them (never as a cause)."""
        less, same, more = self.fall_points()
        if less and more:
            return {"kind": "twosides", "title": "In market falls", "left": {"title": "Fell less than similar funds", "points": [f"{a} {b}" for a, b in less + same[:1]]},
                    "right": {"title": "Fell more than similar funds", "points": [f"{a} {b}" for a, b in more]}}
        items = [{"claim": a, "meaning": b} for a, b in less + more + same]
        if not items:
            return None
        title = "In market falls: " + ("fell less than similar funds" if less and not same else "fell more than similar funds" if more and not same
                                       else "about the same as similar funds" if not less and not more else "against similar funds")
        out = self.outside()
        if out and self.d.cells[out]["value"] >= 1:
            items.append({"claim": f"On {D.day((self.port or {}).get('asOf'))}, {{outside}} of the fund was outside shares."})
        return {"kind": "points", "title": title, "items": items} if len(items) >= 2 else None

    def standout(self, r: Dict[str, Dict[str, Optional[str]]], keep_cost: bool = False, falls_below: bool = False) -> Optional[Dict[str, Any]]:
        """What stands out (the coordinator, 7): at most three points, each with its figure, only from what is held: the long run against the last
        year, how it did in falls, its cost against the median, how concentrated it is or how much isn't in shares."""
        pts: List[Dict[str, str]] = []
        c = self.d.cells
        g5 = (c[r["5y"]["own"]]["value"] - c[r["5y"]["med"]]["value"]) if r["5y"]["own"] and r["5y"]["med"] else None
        g1 = (c[r["1y"]["own"]]["value"] - c[r["1y"]["med"]]["value"]) if r["1y"]["own"] and r["1y"]["med"] else None
        if g5 is not None and g1 is not None and abs(g1 - g5) > WELL:
            self.put("gap1abs", round(abs(g1), 1), "pp", f"1 year to {self.ret_day}, against the median")
            pts.append({"claim": f"Over the last year it was {{gap1abs}} {'ahead of' if g1 > 0 else 'behind'} the median.",
                        "meaning": f"Over five years it was {compared(g5)} the median {self.cat} fund."})
        less, same, more = self.fall_points()
        if any("{dcap}" in a for a, _ in less + more) and not falls_below:   # about the same as the median is no finding; said once, in "In market falls"
            pts.append({"claim": "In falls it fell about {dcap} as much as the median.", "meaning": f"The months the median {self.cat} fund fell, over three years."})
        own, med = self.cost_cells()
        if own and med:
            pts.append({"claim": "It costs {ter} a year; the median costs {mter}.", "meaning": f"The median {self.cat} fund, {self.plan} plans."})
        out = self.outside()
        if out and c[out]["value"] >= 5 and not falls_below:      # the falls block says it ("of the fund was outside shares"): said once, there
            pts.append({"claim": f"{{outside}} of the fund was outside shares on {D.day((self.port or {}).get('asOf'))}."})
        elif self.hold_src() and isinstance(((self.port or {}).get("summary") or {}).get("top10Pct"), (int, float)):
            self.d.put("top10", D.cell(round(self.port["summary"]["top10Pct"], 1), "pct", f"share of the fund, {D.day(self.port.get('asOf'))}", self.hold_src()))
            pts.append({"claim": "Its ten largest holdings are {top10} of the fund."})
        cost = next((p for p in pts if p["claim"].startswith("It costs {ter}")), None)
        pts = pts[:3] if not (keep_cost and cost and cost not in pts[:3]) else pts[:2] + [cost]
        return {"kind": "points", "title": "What stands out", "items": pts} if len(pts) >= 2 else None

    # follow-ups ------------------------------------------------------------------------------------------------------
    def offers(self, skip: str = "") -> List[str]:
        """The next questions this fund's figures can answer: none that would come back with no document (the coordinator, 4)."""
        out = []
        if skip != "holdings" and self.hold_src():
            out.append(f"What are {self.name}'s top 10 holdings?")
        if skip != "falls" and (self.x.get("risk") or {}).get("downCapture") is not None and not self.same_index:
            out.append(f"How did {self.name} do in market falls?")
        if skip != "cost" and isinstance(self.row.get("ter"), (int, float)):
            out.append(f"What is the expense ratio of {self.name}?")
        if skip != "returns":
            out.append(f"What are {self.name}'s 1, 3, 5 and 10-year returns?")
        return out


# ------------------------------------------------------------------------------------------------ documents
AUTO_ROWS = 6


def _doc(d: _Doc, code: Any, name: str, blocks: List[Dict[str, Any]], follow: Sequence[str]) -> Dict[str, Any]:
    """The document: only the cells its blocks show (and those they were worked out from), and only the sources those cells and blocks rest on."""
    out = [b for b in blocks if b]
    for b in out:                                          # six rows on Auto at most (the drawn check): the rest are shown on Detailed
        if b.get("kind") == "table":
            shown = [r for r in b["rows"] if not r.get("detail")]
            if len(shown) > AUTO_ROWS:
                b["rows"] = [{**r, "detail": True} if r in shown[AUTO_ROWS:] else r for r in b["rows"]]
    todo, keep = [i for b in out for i in D._cell_ids(b)], set()
    while todo:
        cid = todo.pop()
        if cid in d.cells and cid not in keep:
            keep.add(cid)
            todo += (d.cells[cid].get("derived") or {}).get("inputs") or []
    d.cells = {k: v for k, v in d.cells.items() if k in keep}
    used = {c["source"] for c in d.cells.values()} | {b["source"] for b in out if isinstance(b.get("source"), str)}
    d.sources = [s for s in d.sources if s["id"] in used]
    if d.sources:
        out.append({"kind": "sources", "items": list(d.sources)})
    out.append({"kind": "followups", "items": [{"text": t} for t in list(dict.fromkeys(follow))[:3]]})
    return {"v": D.VERSION, "type": DOC_TYPE, "subject": {"kind": SUBJECT, "id": str(code), "name": name}, "private": False, "cells": d.cells, "blocks": out}


def which_doc(names: Sequence[str]) -> Dict[str, Any]:
    """Two funds or more with a like name: ask which, never guess (the coordinator, 10)."""
    d = _Doc()
    src = d.source("FinLit's fund list", link="/funds")
    ids = [d.put(f"n{i + 1}", D.cell(n, "text", "funds named alike", src)) for i, n in enumerate(names[:3])]
    said = ", ".join("{" + i + "}" for i in ids[:-1]) + " or {" + ids[-1] + "}"            # type: ignore[operator]
    blocks = [{"kind": "verdict", "text": f"Which fund do you mean: {said}? FinLit holds more than one with a name like that."},
              {"kind": "scope", "text": "Funds whose names hold every word of the question, from FinLit's fund list."}]
    return _doc(d, "", "", blocks, [f"How has {n} done?" for n in names[:3]])


def fund_doc(f: _Fund) -> Optional[Dict[str, Any]]:
    """One fund: line one on five years and the last against the median, the returns table, what stands out, five years of growth, holdings and
    sectors, what its money is in, costs, falls."""
    r = f.returns()
    if not r["5y"]["own"] and not r["3y"]["own"]:
        return None
    c = f.d.cells
    long_k = "5y" if r["5y"]["own"] and r["5y"]["med"] else "3y"
    long_w = "five" if long_k == "5y" else "three"
    gap = c[r[long_k]["own"]]["value"] - c[r[long_k]["med"]]["value"] if r[long_k]["med"] else None
    gap1 = c[r["1y"]["own"]]["value"] - c[r["1y"]["med"]]["value"] if r["1y"]["own"] and r["1y"]["med"] else None
    if f.same_index and gap is not None and gap1 is not None and abs(gap) < IN_LINE and abs(gap1) < IN_LINE:
        v = (f"{f.name} returned {{r{long_k}}} a year over {long_w} years and {{r1y}} over the last year, to {f.ret_day}, "
             f"in line with the median {f.cat} fund over one year and {long_w}.")
    else:
        v = f"{f.name} returned {{r{long_k}}} a year over {long_w} years to {f.ret_day}"
        if gap is not None:
            v += f", {compared(gap)} the median {f.cat} fund ({{m{long_k}}})"
        if gap1 is not None:
            v += ", and about level with it over the last year ({r1y})" if abs(gap1) < LEVEL else f", and {compared(gap1)} it over the last year: {{r1y}} against {{m1y}}"
        v += "."
    scope = f"{f.plan} plan, Growth option. NAV {{nav}}. Compared with other {f.cat} funds, {f.plan} plans" + (", not with every index fund." if f.same_index else ".") + \
        f.facts_words() + f.regular_words()
    f.put("nav", f.row.get("nav") or f.detail.get("nav"), "inr", f"NAV, {D.day(f.row.get('navDate') or f.detail.get('navDate'))}", f.nav_src)
    if "nav" not in c:
        scope = scope.replace(" NAV {nav}.", "")
    falls = f.falls()
    sectors = f.sector_chart()                             # the coordinator (27 Dec): the sectors kept, the money mix one sentence under them
    words = f.mix_words() if sectors else ""
    if sectors and words:
        sectors["note"] = words
    costs = f.cost_table()
    if costs:                                              # the cost stays in "What stands out"; the table shows on Detailed only
        costs["rows"] = [{**row, "detail": True} for row in costs["rows"]]
    blocks: List[Optional[Dict[str, Any]]] = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope}, f.returns_table(r), f.standout(r, keep_cost=True, falls_below=bool(falls) and "{dcap}" in json.dumps(falls)),
                                              f.growth_chart(), f.holdings_table(), sectors or f.mix_chart(), costs]
    more = [p for p in (f.exit_point(), f.size_point()) if p]
    if len(more) >= 2:
        blocks.append({"kind": "points", "title": "Other costs and its size", "items": [{**p, "detail": True} for p in more]})
    blocks.append(falls)
    held_not: List[str] = []
    if not f.hold_src():
        why = str((f.port or {}).get("unavailable") or "The fund house's monthly portfolio disclosure is not loaded yet.")
        held_not.append(f"Its holdings: {why[0].lower() + why[1:]}")
    if gap1 is not None and abs(gap1) > NO_REASON and not f.index:
        held_not.append(f"Why it {'led' if gap1 > 0 else 'trailed'} similar funds over the last year: FinLit doesn't hold the fund house's own explanation.")
    if not f.same_index:
        held_not.append("Its benchmark's returns: FinLit doesn't hold the benchmark's total-return series, so the comparison is with similar funds.")
    if held_not:
        blocks.append({"kind": "nothold", "text": " ".join(held_not)})
    blocks.append({"kind": "howtoread", "text": "Returns over three years or more are yearly rates. The median fund is the middle one of its group: half did better, half worse. "
                                               "Past returns don't tell what comes next."})
    return _doc(f.d, f.code, f.name, blocks, f.offers("returns"))


def single_doc(f: _Fund, what: str, question: str, ask_sum: bool = False) -> Optional[Dict[str, Any]]:
    """One thing asked, first and alone (shape d): returns, cost, holdings, managers, falls or risk."""
    scope = f"{f.plan} plan, Growth option." + (f.facts_words() if what in ("returns", "cost", "falls", "risk") else "")
    follow = f.offers(what)
    blocks: List[Optional[Dict[str, Any]]] = []
    if what == "returns":
        r = f.returns()
        if not r["1y"]["own"]:
            return None
        parts = [p for p in (("{r1y} over one year" if r["1y"]["own"] else ""), ("{r3y} a year over three years" if r["3y"]["own"] else ""),
                             ("{r5y} a year over five years" if r["5y"]["own"] else "")) if p]
        v = f"{f.name} returned " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + f", to {f.ret_day}."
        if (r.get("10y") or {}).get("own"):
            v += " Over ten years it returned {r10y} a year, worked out by FinLit from the fund's NAVs."
        elif re.search(r"\b10\b|\bten\b", question):
            v += " FinLit hasn't worked out a ten-year figure: the NAVs on file don't reach back ten years to the day."
        blocks = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope + f" Compared with other {f.cat} funds, {f.plan} plans."}, f.returns_table(r)]
        if f.index:
            blocks.append({"kind": "howtoread", "text": "An index fund aims to match its index, so the gap to the index and how steady that gap is say more than the return itself. "
                                                       "Its median here is that of the funds that follow the same index."})
    elif what == "cost":
        own, med = f.cost_cells()
        if not own:
            return None
        v = f"{f.name}'s {f.plan} plan costs {{ter}} a year" + (f"; the median {f.cat} fund's {f.plan} plan costs {{mter}}." if med else ".")
        if re.search(r"\bexit load\b", question, re.I) and not re.search(r"\bexpense ratio\b|\bter\b|\bcosts?\b(?! me)", question, re.I):
            claim = f.exit_point()["claim"]                # MFD-17: the exit load asked leads, the yearly cost follows
            v = (claim.replace("An exit load", f"{f.name} charges an exit load").replace("No exit load is charged when it is sold.", f"{f.name} charges no exit load when it is sold.")
                 .replace("FinLit hasn't read its exit load.", f"FinLit hasn't read {F_whose(f.name)} exit load; the fund house's scheme page names it.")) + \
                f" Its {f.plan} plan costs {{ter}} a year."
        table = f.cost_table()
        more = [p for p in ((f.exit_point() if "exitpct" not in v and "exit load" not in v else None), f.size_point()) if p]
        blocks = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope + f.regular_words()}, table,
                  {"kind": "points", "title": "Other costs and its size", "items": more} if len(more) >= 2 else None,
                  {"kind": "nothold", "text": "What it costs over the years asked depends on the money put in and on the fund's returns, which the question doesn't give, so "
                                              "no rupee sum is worked out. The expense ratio is taken from the fund's assets every year, so it compounds."} if ask_sum else None]
    elif what == "holdings":
        table = f.holdings_table()
        if not table:
            return _not_loaded(f)
        p = f.port or {}
        largest = next((r for r in table["rows"]), None)
        v = f"{f.name} held {{hcount}} holdings on {D.day(p.get('asOf'))}" + ("; the ten largest were {top10} of the fund" if "top10" in f.d.cells else "") + \
            (f", the largest {largest['cells']['name']['text']} at {{h1}}." if largest else ".")
        blocks = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope + " Holdings without cash, from the fund house's monthly portfolio."},
                  table, f.sector_chart()]
    elif what == "managers":
        mg = f.facts.get("managers") or {}
        val = mg.get("value") if isinstance(mg, dict) else mg
        people = [str(m.get("name") if isinstance(m, dict) else m) for m in val] if isinstance(val, list) else re.split(r"\s*,\s*|\s+and\s+", str(val or ""))
        people = [" ".join(re.sub(r"\([^)]*\)", "", x).split()) for x in people]
        people = [x for x in people if x]
        names = (", ".join(people[:-1]) + " and " + people[-1]) if len(people) > 1 else "".join(people)
        if not names.strip():
            d = _Doc()
            where = mg.get("sourceUrl") if isinstance(mg, dict) else None
            blocks = [{"kind": "verdict", "text": f"FinLit doesn't hold who manages {f.name}, so it can't say whether that changed."},
                      {"kind": "nothold", "text": "Its managers: the fund house names them in the scheme's monthly factsheet."}]
            if where:
                d.source("The fund house's scheme page", link=where)
                blocks[1]["source"] = "s1"
            return _doc(d, f.code, f.name, blocks, f.offers("managers"))
        read = D.day(mg.get("asOf"))
        f.put("mgr", names, "text", f"the fund house's page, read on {read}" if read else "the fund house's page", f.d.source(_source_name(mg, FACTS_SRC), link=mg.get("sourceUrl") or f.link, date=mg.get("asOf")))
        by = f"by the fund house's page read on {read}" if read else "by the fund house's page"
        blocks = [{"kind": "verdict", "text": f"{{mgr}} {'manage' if len(people) > 1 else 'manages'} {f.name}, {by}."},
                  {"kind": "scope", "text": scope + " The managers as the fund house's scheme page names them."},
                  {"kind": "nothold", "text": "FinLit doesn't hold when they took over, so it can't say whether that changed: it keeps one reading of the names, not their history."}]
    elif what == "falls":
        less, same, more = f.fall_points()
        if not (less or same or more):
            return None
        dc, f3 = "dcap" in f.d.cells, "fall3y" in f.d.cells
        word = lambda line: "less than" if line in less else "more than" if line in more else "about as much as"          # noqa: E731
        fline = next((x for x in less + same + more if "{fall3y}" in x[0]), ("", ""))
        v = (f"When {f.cat} funds fell, over three years, {f.name} fell about {{dcap}} as much as their median." if dc else f"{f.name}'s largest fall over three years was {{fall3y}}.")
        if dc and f3:
            v += f" Its largest fall, {{fall3y}}, was {'about the same as' if word(fline) == 'about as much as' else 'smaller than' if word(fline) == 'less than' else 'larger than'} the median's {{mfall}}."
        money = None
        if f.outside() and f.d.cells["outside"]["value"] >= 1:
            day_ = D.day((f.port or {}).get("asOf"))
            f.put("nsh2", len(shares_of((f.port or {})["holdings"], f.code)), "count", f"shares held, {day_}", f.hold_src())
            f.put("hcount2", ((f.port or {}).get("summary") or {}).get("count") or len((f.port or {})["holdings"]), "count", f"holdings, {day_}", f.hold_src())
            money = {"kind": "points", "title": f"What its money was in, {day_}", "items": [{"claim": "{outside} of the fund was outside shares."},
                                                                                            {"claim": "Of its {hcount2} holdings, {nsh2} were shares."}]}
        blocks = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope + " Month-end NAVs over the last three years, against the median of its category."}, money,
                  {"kind": "howtoread", "text": f"Down capture: in the months the median {f.cat} fund fell, this fund's average fall as a share of the median's. "
                                                "Below a hundred, it fell less; above, more. The largest fall is from a month-end high to a later month-end low."}]
    elif what == "risk":
        risk = f.x.get("risk") or {}
        got = [(k, n, risk.get(k), u) for k, n, u in (("sharpe", "Sharpe ratio, 3 years", "num"), ("vol3", "Volatility a year, 3 years", "pct"))]
        items = [{"name": n, "cell": f.put(k, val, u, "the last 3 years", f.nav_src)} for k, n, val, u in got if isinstance(val, (int, float))]
        if isinstance(f.row.get("fall3y"), (int, float)):
            items.append({"name": "Largest fall, 3 years", "cell": f.put("fall3y", f.row["fall3y"], "pct", "largest fall, month-end NAVs, the last 3 years", f.nav_src)})
        if len(items) < 2:
            return None
        blocks = [{"kind": "verdict", "text": f"Over the three years to {f.ret_day}, {f.name} had a Sharpe ratio of " + ("{sharpe}" if "sharpe" in f.d.cells else "not worked out")
                   + (", a volatility of {vol3} a year" if "vol3" in f.d.cells else "") + (" and a largest fall of {fall3y}." if "fall3y" in f.d.cells else ".")},
                  {"kind": "scope", "text": scope + " Worked out by FinLit from the fund's NAVs."}, {"kind": "keyfigures", "items": items},
                  {"kind": "howtoread", "text": "The Sharpe ratio is the return above a safe rate for each unit of ups and downs: higher means more return for the swings taken. "
                                                "Volatility is how much the NAV swings in a year. The largest fall is from a month-end high to a later month-end low."}]
    else:
        return None
    return _doc(f.d, f.code, f.name, blocks, follow)


def _not_loaded(f: _Fund) -> Dict[str, Any]:
    why = (f.port or {}).get("unavailable") or "The fund house's monthly portfolio disclosure is not loaded yet."
    return _doc(_Doc(), f.code, f.name, [{"kind": "verdict", "text": f"FinLit can't say what {f.name} holds: {why[0].lower() + why[1:]}"}], f.offers("holdings"))


def overlap_doc(d: _Doc, a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """Two funds' overlap by the one rule (spread.shares_of and pair_overlap); "Not known" when one fund's holdings are not loaded or more than 5%
    of its share part has no ISIN (spread.no_isin_weight)."""
    names = f"{a['name']} and {b['name']}"
    follow = [f"What are {f['name']}'s top 10 holdings?" for f in (a, b) if (f.get("port") or {}).get("holdings")] + [f"How has {f['name']} done?" for f in (a, b)]
    for f in (a, b):
        p = f.get("port") or {}
        if not p.get("holdings"):
            why = p.get("unavailable") or "its fund house's monthly portfolio is not loaded yet"
            return _doc(d, a["code"], names, [{"kind": "verdict", "text": f"Not known: FinLit can't say how much {names} overlap. {f['name']}'s holdings aren't in FinLit."},
                                              {"kind": "nothold", "text": f"{f['name']}'s holdings: {why[0].lower() + why[1:].rstrip('.')}."}], follow)
        if no_isin_weight(p["holdings"], f["code"]) > NO_ISIN_MAX:
            d.put("noisin", D.cell(round(no_isin_weight(p["holdings"], f["code"]) * 100), "pctn", f"share part without an ISIN, {D.day(p.get('asOf'))}",
                                   d.source(_source_name(p, "Monthly portfolio disclosure"), link=p.get("sourceUrl") or f"/funds/{f['code']}", date=p.get("asOf"))))
            return _doc(d, a["code"], names, [
                {"kind": "verdict", "text": f"Not known: FinLit can't say how much {names} overlap. {f['name']}'s portfolio names {{noisin}} of its shares without an ISIN, "
                                            "and FinLit matches stocks only by ISIN, never by name."},
                {"kind": "scope", "text": f"{f['name']}'s latest monthly portfolio, as its fund house filed it."}], follow)
    srcs = {f["code"]: d.source(_source_name(f["port"], "Monthly portfolio disclosure"), link=f["port"].get("sourceUrl") or f"/funds/{f['code']}", date=f["port"].get("asOf")) for f in (a, b)}
    sa, sb = shares_of(a["port"]["holdings"], a["code"]), shares_of(b["port"]["holdings"], b["code"])
    pct, n = pair_overlap(sa, sb)
    days = {D.day(f["port"].get("asOf")) for f in (a, b)}
    when = days.pop() if len(days) == 1 else None
    per = f"portfolios of {when}" if when else "each fund's latest portfolio"
    d.put("ov", D.cell(round(pct, 1), "pct", per, srcs[a["code"]]))
    d.put("shared", D.cell(n, "count", per, srcs[a["code"]]))
    d.put("na", D.cell(len(sa), "count", f"stocks held, {D.day(a['port'].get('asOf'))}", srcs[a["code"]]))
    d.put("nb", D.cell(len(sb), "count", f"stocks held, {D.day(b['port'].get('asOf'))}", srcs[b["code"]]))
    named: Dict[str, str] = {}
    for f in (a, b):
        for h in f["port"]["holdings"]:
            k = stock_key(h, f["code"])
            if k and k not in named:
                named[k] = holding_name(h.get("name"))
    common = sorted((k for k in sa if k in sb), key=lambda k: -min(sa[k], sb[k]))[:SHARED_ROWS]
    v = f"{names} share {{shared}} stocks. Counting each at the smaller of its two weights, they overlap by {{ov}}" + (f" ({when} portfolios)" if when else "") + \
        (f", so about {fraction(pct)} of each fund is the same stocks." if pct >= 5 else ", so little of either fund is the same stocks.")
    blocks: List[Optional[Dict[str, Any]]] = [
        {"kind": "verdict", "text": v},
        {"kind": "scope", "text": "Each fund's latest monthly portfolio." +
                                  ("" if when else f" The portfolios are of different months: {a['name']}'s of {D.day(a['port'].get('asOf'))}, {b['name']}'s of {D.day(b['port'].get('asOf'))}.")},
        {"kind": "keyfigures", "items": [{"name": "Overlap", "cell": "ov"}, {"name": "Stocks in both", "cell": "shared"}, {"name": f"Stocks in {a['name']}", "cell": "na"},
                                         {"name": f"Stocks in {b['name']}", "cell": "nb"}]}]
    if len(common) >= 2:
        rows = []
        for i, k in enumerate(common):
            rows.append({"cells": {"name": {"text": named.get(k) or "Not named"}, "a": {"cell": d.put(f"sa{i}", D.cell(round(sa[k], 2), "pct2", "share of the fund", srcs[a["code"]]))},
                                   "b": {"cell": d.put(f"sb{i}", D.cell(round(sb[k], 2), "pct2", "share of the fund", srcs[b["code"]]))}}})
        blocks.append({"kind": "table", "title": "The largest stocks both hold", "rows": rows,
                       "columns": [{"key": "name", "label": "Stock", "type": "text", "priority": 1}, {"key": "a", "label": a["name"], "type": "percent", "priority": 1},
                                   {"key": "b", "label": b["name"], "type": "percent", "priority": 1}]})
    blocks.append({"kind": "howtoread", "text": "Overlap counts each stock both funds hold at the smaller of its two weights and adds them up: the share of each fund that is the same "
                                               "holdings. A stock is matched by its ISIN, so two share classes of one company are one stock."})
    return _doc(d, a["code"], names, blocks, follow)


# ------------------------------------------------------------------------------------------------ two funds compared (MFD-06)
_PERIODS = (("5y", "five years"), ("3y", "three years"), ("1y", "the last year"))


def _fold(d: _Doc, part: _Doc, pre: str, fund: str = "") -> Dict[str, str]:
    """One fund's cells and sources, worked out on their own, into the comparison: each cell id carries the fund's prefix ("a." or "b."), and
    each source names its fund, so the two funds' NAV files are not two like lines."""
    remap = {s["id"]: d.source(f"{s['name']}, {fund}" if fund and fund not in s["name"] else s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")})
             for s in part.sources}
    for cid, c in part.cells.items():
        c2 = copy.deepcopy(dict(c))
        if c2.get("source") in remap:
            c2["source"] = remap[c2["source"]]
        if c2.get("derived"):
            c2["derived"] = {**c2["derived"], "inputs": [pre + i for i in c2["derived"]["inputs"]]}
        d.cells[pre + cid] = c2
    return remap


def _side(f: _Fund) -> Dict[str, Any]:
    """A fund's returns, cost, falls and Sharpe ratio, as cells of its own document."""
    r = f.returns()
    ter, mter = f.cost_cells()
    f.fall_points()
    if "fall3y" not in f.d.cells and isinstance(f.row.get("fall3y"), (int, float)):     # an index fund: no fall against a median, its own largest fall still
        f.put("fall3y", f.row["fall3y"], "pct", "largest fall, month-end NAVs, the last 3 years", f.nav_src)
    sharpe = (f.x.get("risk") or {}).get("sharpe")
    f.put("sharpe", sharpe, "num", "the last 3 years", f.nav_src) if isinstance(sharpe, (int, float)) else None
    return {"r": r, "ter": ter, "mter": mter}


def compare_doc(a: _Fund, b: _Fund) -> Optional[Dict[str, Any]]:
    """Two funds side by side (the coordinator): whether they are of one category said first, returns side by side, falls, swings and cost, how
    much they overlap where both portfolios are held; never a winner. Each fund's own medians stand beside it when the categories differ."""
    _side(a), _side(b)
    d = _Doc()
    srcs = {"a": _fold(d, a.d, "a.", a.name), "b": _fold(d, b.d, "b.", b.name)}
    c = d.cells
    peer = lambda f: (f.row.get("checklist") or {}).get("peer")           # noqa: E731  "flexi-cap|Direct": category and plan
    same = bool(peer(a)) and peer(a) == peer(b)
    an, bn = a.name, b.name
    both = [(k, words) for k, words in _PERIODS if f"a.r{k}" in c and f"b.r{k}" in c]
    if not both:
        return None
    k, words = both[0]
    day = a.ret_day if a.ret_day == b.ret_day else None
    to = f" to {day}" if day else ""
    a_year = "" if k == "1y" else " a year"
    if same:
        v = f"{an} and {bn} are both {a.size_cat} funds. Over {words}{to}, {an} returned {{a.r{k}}}{a_year} and {bn} {{b.r{k}}}"
    else:
        art = lambda w: ("an " if w[:1].lower() in "aeiou" else "a ") + w          # noqa: E731
        v = f"{an} is {art(a.size_cat)} fund and {bn} {art(b.size_cat)} fund: unlike funds. Over {words}{to}, {an} returned {{a.r{k}}}{a_year} and {bn} {{b.r{k}}}"
    v += ("; over the last year, {a.r1y} and {b.r1y}." if k != "1y" and "a.r1y" in c and "b.r1y" in c and len(v.split()) < 32 else ".")
    plans = a.plan if a.plan == b.plan else f"{a.plan} and {b.plan}"
    scope = f"{plans} plans, Growth option. Returns{to} from AMFI's NAVs; falls and the Sharpe ratio over three years, from month-end NAVs; costs from AMFI's file."
    if not same:
        scope += " Each fund is set against its own category's median."
    if not day:
        scope += f" The returns are to different days: {an}'s to {a.ret_day}, {bn}'s to {b.ret_day}."

    def cell(cid: str, blank: str = "not held") -> Dict[str, Any]:
        return {"cell": cid} if cid in c else {"blank": blank}
    rows = [{"cells": {"fund": {"text": f.name}, **{p: cell(f"{x}.r{p}") for p in ("1y", "3y", "5y")}}} for x, f in (("a", a), ("b", b))]
    if same and any(f"a.m{p}" in c for p in ("1y", "3y", "5y")):
        rows.append({"cells": {"fund": {"text": f"Median {a.size_cat} fund"}, **{p: cell(f"a.m{p}", "not worked out") for p in ("1y", "3y", "5y")}}})
    returns = {"kind": "table", "title": f"Returns side by side{to}", "rows": rows,
               "columns": [{"key": "fund", "label": "Fund", "type": "text", "priority": 1}, {"key": "1y", "label": "1 year", "type": "percent", "priority": 1},
                           {"key": "3y", "label": "3 years, a year", "type": "percent", "priority": 2}, {"key": "5y", "label": "5 years, a year", "type": "percent", "priority": 1}]}
    risk_rows = [{"cells": {"fund": {"text": f.name}, "fall": cell(f"{x}.fall3y"), "dcap": cell(f"{x}.dcap", "not worked out for an index fund" if f.same_index else "not held"), "sharpe": cell(f"{x}.sharpe"), "ter": cell(f"{x}.ter")}}
                 for x, f in (("a", a), ("b", b))]
    if same and ("a.mfall" in c or "a.mter" in c):
        risk_rows.append({"cells": {"fund": {"text": f"Median {a.size_cat} fund"}, "fall": cell("a.mfall", "not worked out"), "dcap": {"blank": "the measure itself"},
                                    "sharpe": {"blank": "not worked out"}, "ter": cell("a.mter", "not worked out")}})
    risk = {"kind": "table", "title": "Falls, swings and cost", "rows": risk_rows,
            "columns": [{"key": "fund", "label": "Fund", "type": "text", "priority": 1}, {"key": "fall", "label": "Largest fall, 3 years", "type": "percent", "priority": 1},
                        {"key": "dcap", "label": "In falls, against its category's median", "type": "percent", "priority": 2},
                        {"key": "sharpe", "label": "Sharpe ratio, 3 years", "type": "number", "priority": 2}, {"key": "ter", "label": "Cost a year", "type": "percent", "priority": 1}]}
    blocks: List[Optional[Dict[str, Any]]] = [{"kind": "verdict", "text": v}, {"kind": "scope", "text": scope}, returns]
    if all(f"{x}.r{p}" in c for x in ("a", "b") for p in ("1y", "3y", "5y")):
        gaps = [c[f"a.r{p}"]["value"] - c[f"b.r{p}"]["value"] for p in ("1y", "3y", "5y")]
        lead = a.name if all(g > 0 for g in gaps) else b.name if all(g < 0 for g in gaps) else ""
        blocks.append({"kind": "chart", "title": f"{lead} returned more over all three periods" if lead else "Returns side by side", "form": "bar", "unit": "pct",
                       "x": ["1 year", "3 years, a year", "5 years, a year"],
                       "series": [{"name": f.name, "values": [c[f"{x}.r{p}"]["value"] for p in ("1y", "3y", "5y")]} for x, f in (("a", a), ("b", b))],
                       "source": srcs["a"].get(a.nav_src, a.nav_src), "sources": [srcs["a"].get(a.nav_src, a.nav_src), srcs["b"].get(b.nav_src, b.nav_src)]})
    blocks.append(risk)
    if not same:
        def against(x: str, f: _Fund) -> Dict[str, str]:      # the fund's own five years is in line one: here only its median, never said twice
            gap = c[f"{x}.r5y"]["value"] - c[f"{x}.m5y"]["value"]
            if abs(gap) < 0.05:
                return {"claim": f"{f.name}: level with the median {f.cat} fund over five years."}
            return {"claim": f"{f.name}: {compared(gap)} the median {f.cat} fund over five years.", "meaning": f"The median's was {{{x}.m5y}} a year."}
        own = [against(x, f) for x, f in (("a", a), ("b", b)) if f"{x}.r5y" in c and f"{x}.m5y" in c]
        if len(own) == 2:
            blocks.append({"kind": "points", "title": "Each against its own category", "items": own})
    ports = [(f.port or {}) for f in (a, b)]
    if a.port is None or b.port is None:                   # a portfolio read that failed says nothing: no overlap line either way
        pass
    elif all(p.get("holdings") for p in ports) and all(no_isin_weight(p["holdings"], f.code) <= NO_ISIN_MAX for p, f in zip(ports, (a, b))):
        ha, hb = shares_of(ports[0]["holdings"], a.code), shares_of(ports[1]["holdings"], b.code)
        pct, n = pair_overlap(ha, hb)
        days = {D.day(p.get("asOf")) for p in ports}
        when = days.pop() if len(days) == 1 else None
        src = d.source(_source_name(ports[0], "Monthly portfolio disclosure"), link=ports[0].get("sourceUrl") or a.link, date=ports[0].get("asOf"))
        per = f"portfolios of {when}" if when else "each fund's latest portfolio"
        d.put("ov", D.cell(round(pct, 1), "pct", per, src))
        d.put("shared", D.cell(n, "count", per, src))
        blocks.append({"kind": "keyfigures", "items": [{"name": "Overlap of the two portfolios", "cell": "ov"}, {"name": "Stocks both hold", "cell": "shared"}]})
        blocks.append({"kind": "howtoread", "title": "How the overlap is counted",
                       "text": "Overlap counts each stock both funds hold at the smaller of its two weights and adds them up: the share of each fund "
                               "that is the same holdings" + (f", in the portfolios of {when}." if when else ", in each fund's latest portfolio.")})
    else:
        gone, p = next((f, p) for p, f in zip(ports, (a, b)) if not p.get("holdings") or no_isin_weight(p["holdings"], f.code) > NO_ISIN_MAX)
        why = (f"FinLit doesn't hold {gone.name}'s monthly portfolio yet." if not p.get("holdings")
               else f"{gone.name}'s portfolio names too many of its shares without an ISIN, and FinLit matches stocks only by ISIN.")
        blocks.append({"kind": "nothold", "text": f"How much the two overlap is not known: {why}"})
    blocks.append({"kind": "howtoread", "title": "How to read falls and the Sharpe ratio",
                   "text": "In falls: in the months the median fund of its category fell, the fund's average fall as a share of the median's; below a hundred, "
                                               "it fell less. The Sharpe ratio is the return above a safe rate for each unit of ups and downs. Past figures say how each fund did, "
                                               "not which will do better."})
    follow = ([f"How much do {an} and {bn} overlap?"] if all(p.get("holdings") for p in ports) else []) + [f"How did {an} do in market falls?", f"What are {bn}'s top 10 holdings?"]
    return _doc(d, a.code, f"{an} and {bn}", blocks, follow)


async def holders_doc(gw: Any, pool: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """The funds that hold the most of a stock, as a share of each fund (COM-33), from mf_screen_hold: one row per fund, its Direct Growth plan's
    name. The houses with no portfolio held for the newest month or the one before are named, from the same store (the coordinator, 1). The rupee
    value is not shown: fund sizes are a quarter's average, the holdings a month's end."""
    if pool is None or not re.fullmatch(r"[A-Z0-9&-]{1,20}", symbol or ""):
        return None
    from .answersend import _listed, _name, _note          # the company's name as every answer writes it
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT h.pct, h.as_of, s.code, s.name, s.category FROM mf_screen_hold h JOIN disclosure_isin i ON i.isin = h.isin
                   JOIN LATERAL (SELECT code, name, category FROM mf_schemes WHERE family = h.fkey AND active ORDER BY (plan = 'Direct') DESC, (option_class = 'Growth') DESC, code LIMIT 1) s ON true
                   WHERE i.symbol = $1 ORDER BY h.pct DESC LIMIT 10""", symbol)
            n = await conn.fetchval("SELECT count(DISTINCT h.fkey) FROM mf_screen_hold h JOIN disclosure_isin i ON i.isin = h.isin WHERE i.symbol = $1", symbol)
            funds = await conn.fetch("""SELECT s.amc, max(s.aum_lakh) / 100 AS aum, max(x.x_port_asof) AS asof FROM mf_schemes s LEFT JOIN mf_screen x ON x.x_code = s.code
                                        WHERE s.active GROUP BY s.amc, s.family""")
    except Exception as e:                                 # noqa: BLE001 (the text answer stands alone)
        log.info("ask: the fund holders are not read (%s)", type(e).__name__)
        _note("funds", e)
        return None
    _note("funds", rows)
    name = _name(None, symbol, await _listed(gw, symbol))
    return holders_from(symbol, name, [dict(r) for r in rows], int(n or 0), houses_missing([dict(f) for f in funds]))


def holders_from(symbol: str, name: str, rows: Sequence[Dict[str, Any]], funds: int, missing: Tuple[List[Tuple[str, float]], bool, str]) -> Optional[Dict[str, Any]]:
    """The who-holds document from the rows read. `missing`: houses_missing(). Pure."""
    rows = [r for r in rows if isinstance(r.get("pct"), (int, float))]
    if len(rows) < 2:
        return None
    d = _Doc()
    days = sorted({str(r.get("as_of"))[:10] for r in rows})
    src = d.source(HOLD_SRC, link=f"/stocks/{symbol}", date=days[-1])
    per = f"share of the fund, portfolios of {D.day(days[-1])}" if len(days) == 1 else "share of the fund, each fund's latest portfolio"
    d.put("nfunds", D.cell(funds, "count", "funds, latest portfolios", src))
    table_rows = [{"cells": {"fund": {"text": scheme(r["name"])}, "pct": {"cell": d.put(f"w{i + 1}", D.cell(round(r["pct"], 2), "pct2", per, src))}}} for i, r in enumerate(rows)]
    gone, big_gone, months = missing
    lead = "Among the funds whose portfolios FinLit holds, " if big_gone else ""
    v = (f"{lead}{name} is held by {{nfunds}} funds in their latest portfolios. {scheme(rows[0]['name'])} holds the most as a share of the fund's own money, "
         "{w1}; FinLit doesn't hold the rupee amount each fund holds.")
    blocks: List[Optional[Dict[str, Any]]] = [
        {"kind": "verdict", "text": v[0].upper() + v[1:]},
        {"kind": "scope", "text": "Share of each fund's net assets, one row per fund (all its plans hold the same), from the latest monthly portfolios FinLit holds." +
                                  ("" if len(days) == 1 else " Not every fund's portfolio is of the same month.")},
        {"kind": "table", "title": f"The funds with the largest share in {name}", "rows": table_rows,
         "columns": [{"key": "fund", "label": "Fund", "type": "text", "priority": 1}, {"key": "pct", "label": "Share of the fund", "type": "percent", "priority": 1}]}]
    if any(re.search(r"arbitrage", str(r.get("category") or ""), re.I) for r in rows):
        blocks.append({"kind": "howtoread", "text": "An arbitrage fund buys a stock and sells its future at the same time, so the shares it holds don't make it gain or lose "
                                                   "with the stock's price."})
    if gone:
        d.put("gone", D.cell(named_list([h for h, _ in gone]), "text", f"fund houses with no portfolio held for {months}", src))
        blocks.append({"kind": "nothold", "text": f"Funds of the houses whose portfolios FinLit doesn't hold for {months} are not counted, largest first: {{gone}}. "
                                                  "The funds are ranked by the stock's share of each fund, not by the money in it."})
    top = scheme(rows[0]["name"])
    return _doc(d, symbol, name, blocks, [f"What are {top}'s top 10 holdings?", f"How has {top} done?"])


def F_whose(name: str) -> str:
    return name + ("'" if name.lower().endswith("s") else "'s")


async def twin_of(gw: Any, etf: Dict[str, Any]) -> str:
    """The largest index fund (Direct plan, by its money managed) that follows the same index as the ETF, by FinLit's own index tags; "" when none."""
    tag = f"i_{etf.get('category')}" if etf.get("category") else ""
    if tag not in INDEX_TAGS:
        return ""
    got = await _read(gw, "/api/mf", "Index funds", {"tags": tag, "plans": "Direct", "options": "Growth", "extra": "true", "size": 100})
    rows = [r for r in (got or {}).get("items") or [] if index_of(r) == (tag, INDEX_TAGS[tag]) and isinstance(r.get("aum"), (int, float))
            and not any(str(t).startswith("f_") for t in (r.get("x") or {}).get("tags") or [])]
    return tidy(max(rows, key=lambda r: r["aum"])["name"]) if rows else ""


def etf_doc(d: _Doc, name: str, sym: str, etf: Dict[str, Any], what: str, question: str = "", twin: str = "") -> Optional[Dict[str, Any]]:
    """An ETF's price against its NAV (ETF-07) or how much it trades (ETF-09). The price FinLit stores is the day's last trade on NSE, from its
    market-data feed (the broker's daily candle, or its quote after 15:45 when the candle isn't out yet: finlit/etf.py quote_candle,
    merge_series), never NSE's official close (an average of the last half hour): the premium is worked out from that trade, as the ETF page
    does, and the scope says what the price is (the coordinator, 27 Dec). `twin`: the largest index fund on the same index, for the next question."""
    link = f"/etfs/{sym}"
    nav = etf.get("nav") or {}
    price, pday = etf.get("price"), etf.get("priceDate") or etf.get("asOf")
    nse = d.source("NSE prices and volumes, from FinLit's market-data feed, on FinLit's ETF page", link=link, date=pday)
    if what == "premium":
        if not isinstance(price, (int, float)) or not isinstance(nav.get("value"), (int, float)):
            return None
        amfi = d.source(NAV_SRC.replace("fund page", "ETF page"), link=link, date=nav.get("date"))
        d.put("price", D.cell(round(price, 2), "inr", f"last trade, {D.day(pday)}", nse))
        d.put("enav", D.cell(round(nav["value"], 2), "inr", f"NAV, {D.day(nav.get('date'))}", amfi))
        same = str(pday)[:10] == str(nav.get("date"))[:10]
        blocks: List[Optional[Dict[str, Any]]] = []
        if nav.get("held"):
            v = f"{name}'s gap to its NAV is being checked before FinLit shows it: a gap of more than 10% is always checked first."
            v = v.replace("10%", "{chk}")
            d.put("chk", D.cell(10, "pctn", "the check's line", amfi))
        elif not isinstance(nav.get("premium"), (int, float)):
            return None
        else:
            prem = nav["premium"]
            d.put("prem", D.cell(abs(round(prem, 2)), "pct2", "last trade against NAV" + ("" if same else ", different days"), amfi))
            at = "about at its NAV of {enav}" if abs(prem) < AT_NAV else f"{{prem}} {'above' if prem > 0 else 'below'} its NAV of {{enav}}"
            v = (f"{name} last traded at {{price}} on NSE on {D.day(pday)}, {at}" +
                 (" that day." if same else f" of {D.day(nav.get('date'))}. The trade and the NAV are not of the same day."))
        blocks += [{"kind": "verdict", "text": v},
                   {"kind": "scope", "text": "FinLit holds the day's last trade, not NSE's official closing price, which is an average of the last half hour; the NAV is "
                                             "AMFI's" + (", of the same day." if same else ", of the day named.")},
                   {"kind": "howtoread", "title": "Why an ETF's price and its NAV differ",
                    "text": "NSE's official close is a weighted average of the last half hour's trades, so it can differ from the last trade. An ETF's price is set by buyers "
                            "and sellers on the exchange; its NAV is the value of what it holds. When the price runs above the NAV (a premium) or below it (a discount), large "
                            "dealers can create or redeem units with the fund house, which usually pulls the two back together. A gap can stay wide when trading is thin, "
                            "when the NAV is of another day than the price, or when the ETF holds shares traded abroad."}]
        follow = [f"How liquid is {name}?", f"How has {twin} done?" if twin else f"How much does {name} trade a day on NSE?"]
    else:
        turn = etf.get("avgTurnover")
        if not isinstance(turn, (int, float)):
            return None
        d.put("turn", D.cell(round(turn / 1e7, 2), "inr_cr", f"average a day, the 20 sessions to {D.day(pday)}", nse))
        items = [{"name": "Traded a day, average of twenty sessions", "cell": "turn"}]
        if isinstance(etf.get("volume"), (int, float)):
            items.append({"name": f"Units traded, {D.day(pday)}", "cell": d.put("vol", D.cell(etf["volume"], "count", f"units, {D.day(pday)}", nse))})
        if len(items) < 2 and isinstance(price, (int, float)):
            items.append({"name": f"Last trade, {D.day(pday)}", "cell": d.put("price", D.cell(round(price, 2), "inr", f"last trade, {D.day(pday)}", nse))})
        blocks = [{"kind": "verdict", "text": f"{name} traded {{turn}} a day on NSE on average over the twenty sessions to {D.day(pday)}."},
                  {"kind": "scope", "text": "NSE's daily traded value, averaged over twenty sessions."}, {"kind": "keyfigures", "items": items} if len(items) >= 2 else None,
                  {"kind": "nothold", "text": "FinLit doesn't hold bid-ask spreads or market makers' quotes. NSE shows them on the ETF's quote page."}]
        follow = [f"Why is {name} trading at a premium to its NAV?"] + ([f"How has {twin} done?"] if twin else [f"Is {name} trading at a discount to its NAV?"])
    return _doc(d, sym, name, blocks, follow)


# ------------------------------------------------------------------------------------------------ build
async def _fund(gw: Any, d: _Doc, code: int, name: str, plan: str, need_detail: bool = True) -> Optional[_Fund]:
    """`need_detail`: a comparison shows only the fund list's figures and the portfolio, so it goes on without the fund's own page read."""
    detail = await _read(gw, f"/api/mf/{code}", f"Fund {code}")
    if not isinstance(detail, dict):
        if need_detail:
            return None
        detail = {}
    lst = await _read(gw, "/api/mf", "Fund list", {"q": name[:80], "plans": detail.get("plan") or plan, "options": "Growth", "extra": "true", "size": 20})
    row = next((r for r in (lst or {}).get("items") or [] if r.get("code") == code), None)
    if row is None:
        return None
    port = await _read(gw, f"/api/mf/{code}/portfolio", f"Fund {code} portfolio")
    facts = await _read(gw, f"/api/mf/{code}/facts", f"Fund {code} facts")
    same = None
    idx = index_of(row)
    if idx:
        peers = await _read(gw, "/api/mf", "Index funds", {"tags": idx[0], "plans": row.get("plan") or plan, "options": "Growth", "extra": "true", "size": 100})
        same = [r for r in (peers or {}).get("items") or [] if index_of(r) == idx]
        same = same if len(same) >= 3 else None
    return _Fund(d, code, name, row.get("plan") or plan, detail, row, (lst or {}).get("peers") or {}, port, facts if isinstance(facts, dict) else {}, same)


async def build(gw: Any, pool: Any, ask: Dict[str, Any], question: str, page_symbol: Optional[str] = None, levels: Sequence[str] = ("free",),
                page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The fund document for what asked() found, or None: no fund found, a read failed, or a shape with no document yet (two funds compared)."""
    shape = ask.get("shape")
    if shape == "holds":
        return await holders_doc(gw, pool, ask.get("symbol") or "")
    page = page or ask.get("page")
    if shape == "etf":                                     # a BeES name is its NSE symbol: NIFTYBEES, BANKBEES, GOLDBEES
        for name in ask.get("names") or []:
            m = _BEES.search(name)
            etf = await _read(gw, f"/api/etf/{m.group(1).upper()}BEES", "ETF") if m else None
            if isinstance(etf, dict) and etf.get("symbol"):
                return etf_doc(_Doc(), tidy(etf.get("name") or etf["symbol"]), str(etf["symbol"]), etf, ask.get("what") or "premium", question, await twin_of(gw, etf))
    found: List[Dict[str, Any]] = []
    for name in ask.get("names") or []:
        kind, got = await find(gw, name, ask.get("plan") or "Direct")
        if kind == "which":
            return which_doc(got)
        if kind != "one":
            return None
        found.append(got)
    if not found and page:
        m = _PAGE_FUND.match(page)
        if m:
            det = await _read(gw, f"/api/mf/{m.group(1)}", "Fund page")
            if isinstance(det, dict) and det.get("code"):
                found.append({"code": det["code"], "fund": tidy(det.get("name")), "plan": det.get("plan")})
        m = _PAGE_ETF.match(page)
        if m and shape == "etf":
            etf = await _read(gw, f"/api/etf/{m.group(1).upper()}", "ETF page")
            return etf_doc(_Doc(), tidy(etf.get("name") or m.group(1).upper()), m.group(1).upper(), etf, ask.get("what") or "premium", question,
                           await twin_of(gw, etf)) if isinstance(etf, dict) else None
    if not found:
        return None
    d = _Doc()
    if shape == "compare" and len(found) == 2:
        pair = [await _fund(gw, _Doc(), int(v["code"]), v["fund"], v.get("plan") or ask.get("plan") or "Direct", need_detail=False) for v in found]
        return compare_doc(pair[0], pair[1]) if pair[0] and pair[1] and pair[0].code != pair[1].code else None
    if shape == "compare":
        return None
    if shape == "overlap" and len(found) == 2:
        both = []
        for v in found:
            both.append({"code": v["code"], "name": v["fund"], "port": await _read(gw, f"/api/mf/{v['code']}/portfolio", f"Fund {v['code']} portfolio") or {}})
        return overlap_doc(d, both[0], both[1])
    v = found[0]
    if shape == "etf":
        det = await _read(gw, f"/api/mf/{v['code']}", f"Fund {v['code']}")
        sym = (det or {}).get("etfSymbol")
        etf = await _read(gw, f"/api/etf/{sym}", f"ETF {sym}") if sym else None
        return etf_doc(d, v["fund"], sym, etf, ask.get("what") or "premium", question, await twin_of(gw, etf)) if isinstance(etf, dict) else None
    f = await _fund(gw, d, int(v["code"]), v["fund"], v.get("plan") or ask.get("plan") or "Direct")
    if f is None:
        return None
    return single_doc(f, ask["what"], question, bool(ask.get("sum"))) if shape == "single" else fund_doc(f)
