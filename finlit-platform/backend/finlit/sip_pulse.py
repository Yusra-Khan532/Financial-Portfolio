"""SIP Pulse (task #550, the team's design pack FinLit-SIP-Pulse of 6 Dec 2026): where India's fund money went last month, which kinds of equity
funds gained or lost buyers, and how every group of sector and theme funds has done. Information only, never advice.

Two sources, both already loaded by the site, nothing typed in by hand:
  1. AMFI's monthly category report (finlit/mf_insights.py, tables mf_industry and mf_industry_months): net inflow, assets and folios of every
     scheme category, month by month since April 2019. The flows, shares, rotation, breadth and the industry figures are worked out from it here.
  2. FinLit's fund data (finlit/mf.py and the nightly screen, tables mf_schemes and mf_screen): Direct Growth plans of the active sectoral, thematic
     and equity index funds, with their returns, SIP return, largest fall, expense ratio, fund size and launch date. The pack's grouping rules
     (docs DATA_SPEC section 1B) put each fund in one sector group by its name; every group figure is worked out from its funds (section 4).

AMFI publishes the SIP figures themselves (monthly SIP inflow, SIPs started and stopped, SIP accounts, SIP assets) only in its press note and as a
picture on its home page, not in the monthly data file FinLit reads. They are therefore not shown, and the page says so (SIP_WHY) instead of
showing a hand-typed number. Every other blank carries its own reason too.

GET /api/mf/sip-pulse. Free: everything on it is public AMFI data the site already shows (Fund industry trends, the fund list); Sector Pulse readings
(Platinum) are linked, never copied. Built once per data version (either source's refresh changes the key) and kept in Redis, with ETag / 304.
"""

from __future__ import annotations

import calendar
import re
import statistics
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Request, Response

from .background import etag_matches
from .store import dumps, etag_for

router = APIRouter(prefix="/api/mf")

CACHE_TTL = 6 * 3600
CACHE_HEADER = "public, max-age=600, stale-while-revalidate=3600"
DISCLAIMER = ("For learning only, not investment advice. FinLit describes how money moved and how fund groups have done; it does not tell you "
              "what to buy, sell or hold. Past returns and flows do not predict future returns.")
FLOW_SOURCE = "AMFI Monthly Category Report"
FLOW_PAGE = "https://www.amfiindia.com/research-information/amfi-monthly"
FUND_SOURCE = "FinLit fund data from AMFI's NAV, fund size (month-end assets, or the quarterly average where no month-end figure is held) and expense ratio files"
SIP_WHY = ("AMFI publishes SIP figures (SIP inflow, SIPs started and stopped, SIP accounts and SIP assets) only in its monthly press note and as a "
           "picture on its home page, not in the monthly data file FinLit loads. They are left blank rather than typed in by hand.")
SIP_MEASURES = ("SIP inflow each month", "SIPs started and stopped", "Stoppage ratio", "SIP accounts on the books", "SIP assets (AUM)")
NOT_LOADED = "AMFI's monthly category report has not been loaded yet; the figures appear after the next daily update."
NO_FUNDS = "The fund data has not been loaded yet; the sector groups appear after the next nightly update."
MONTHS_KEPT = 13                     # this month and the same month a year ago

# ------------------------------------------------------------------------------------------------------------- AMFI categories

# (id, page name, group, AMFI row label pattern). Matched on AMFI's row label (lower case), within the open-ended rows of the AMFI group given.
# A month that reports two categories as one row (before AMFI split them: "Value Fund/Contra Fund", "Sectoral/Thematic Funds",
# "Balanced Hybrid Fund/Aggressive Hybrid Fund") has no figure for either of the two; the combined row still counts in the equity total.
CATS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("lc", "Large Cap", "eq", "equity", r"^large cap fund$"),
    ("lmc", "Large & Mid Cap", "eq", "equity", r"^large & mid cap fund$"),
    ("mc", "Mid Cap", "eq", "equity", r"^mid cap fund$"),
    ("sc", "Small Cap", "eq", "equity", r"^small cap fund$"),
    ("mlc", "Multi Cap", "eq", "equity", r"^multi cap fund$"),
    ("fc", "Flexi Cap", "eq", "equity", r"^flexi cap fund$"),
    ("foc", "Focused", "eq", "equity", r"^focused fund$"),
    ("val", "Value", "eq", "equity", r"^value fund$"),
    ("con", "Contra", "eq", "equity", r"^contra fund$"),
    ("dy", "Dividend Yield", "eq", "equity", r"^dividend yield fund$"),
    ("elss", "ELSS (tax saver)", "eq", "equity", r"^elss"),
    ("sec", "Sectoral", "eq", "equity", r"^sectoral fund$"),
    ("thm", "Thematic", "eq", "equity", r"^thematic fund$"),
    ("arb", "Arbitrage", "hy", "hybrid", r"^arbitrage fund$"),
    ("maa", "Multi Asset", "hy", "hybrid", r"^multi asset allocation fund$"),
    ("agh", "Aggressive Hybrid", "hy", "hybrid", r"^aggressive hybrid fund$"),
    ("baf", "Balanced Advantage", "hy", "hybrid", r"^(balanced advantage|dynamic asset allocation)"),
    ("eqs", "Equity Savings", "hy", "hybrid", r"^equity savings fund$"),
    ("bh", "Balanced Hybrid", "hy", "hybrid", r"^balanced hybrid fund$"),
    ("ch", "Conservative Hybrid", "hy", "hybrid", r"^conservative hybrid fund$"),
    ("eidx", "Equity index funds", "ps", "other", r"^(equity funds|index funds)$"),
    ("eetf", "Equity ETFs", "ps", "other", r"^(equity etf|other etfs)$"),
    ("getf", "Gold ETFs", "ps", "other", r"^gold etf$"),
    ("setf", "Silver ETFs", "ps", "other", r"^silver etf$"),
    ("ofof", "Overseas FoFs", "ps", "other", r"^fund of funds investing overseas$"),
    ("liq", "Liquid", "debt", "debt", r"^liquid fund$"),
    ("ovn", "Overnight", "debt", "debt", r"^overnight fund$"),
)
_CAT_RE = [(c[0], c[3], re.compile(c[4])) for c in CATS]
EQ_IDS = tuple(c[0] for c in CATS if c[2] == "eq")
# One line each, what the category is: plain descriptions, not readings of the month.
CAT_TEXT = {
    "lc": "The 100 biggest listed companies.", "lmc": "Holds both big and mid-sized companies.", "mc": "Mid-sized companies (ranked 101 to 250).",
    "sc": "Smallest listed companies; the most volatile.", "mlc": "Must keep at least 25% each in large, mid and small companies.",
    "fc": "The manager may move between large, mid and small companies freely.", "foc": "At most 30 stocks.",
    "val": "Buys companies priced cheaply against their earnings or assets.", "con": "Buys what is out of favour.",
    "dy": "Companies that pay high dividends.", "elss": "Tax-saving funds with a 3-year lock-in.", "sec": "One sector only, such as banks or pharma.",
    "thm": "Built around a theme such as manufacturing or consumption.", "arb": "Earns the gap between cash and futures prices; used for parking money.",
    "maa": "Equity, debt and gold in one fund.", "agh": "65 to 80% equity, the rest debt.", "baf": "Moves between equity and debt based on a model.",
    "eqs": "Equity, arbitrage and debt mix.", "bh": "Roughly 40 to 60% equity.", "ch": "Mostly debt, 10 to 25% equity.",
    "eidx": "Index funds that copy an equity index.", "eetf": "Exchange-traded funds that copy an equity index, largely bought by institutions.",
    "getf": "Track the price of gold.", "setf": "Track the price of silver.", "ofof": "Invest in foreign funds; limited by an industry-wide cap.",
    "liq": "Very short-term debt; holds company cash for days or weeks.", "ovn": "Lends overnight; holds cash for a day.",
}
COMBINED_WHY = "AMFI reported this category together with another one in this month, so it has no figure of its own."


def cat_of(grp: str, section: str, category: str) -> Optional[str]:
    """The page's id for one AMFI row (open-ended rows only), or None."""
    if section != "open":
        return None
    label = re.sub(r"\s+", " ", category.strip().lower())
    for cid, g, rx in _CAT_RE:
        if g == grp and rx.search(label):
            return cid
    return None


# ------------------------------------------------------------------------------------------------------------- months and numbers

def add_months(d: date, n: int) -> date:
    k = d.year * 12 + d.month - 1 + n
    return date(k // 12, k % 12 + 1, 1)


def r(v: Optional[float], n: int = 2) -> Optional[float]:
    return None if v is None else round(float(v), n)


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """a against b, in % (None when either is missing or b is 0)."""
    if a is None or b is None or b == 0:
        return None
    return (a / b - 1) * 100


def share(part: Optional[float], whole: Optional[float]) -> Optional[float]:
    if part is None or whole is None or whole <= 0:
        return None
    return part / whole * 100


def ssum(vals: Iterable[Optional[float]]) -> Optional[float]:
    """The sum, or None when any value is missing (a total is never shown from part of its terms)."""
    out = 0.0
    for v in vals:
        if v is None:
            return None
        out += v
    return out


def mon(d: date) -> str:
    return d.strftime("%b")


def mon_year(d: date) -> str:
    return d.strftime("%b %Y")


def month_name(d: date) -> str:
    return d.strftime("%B %Y")


# ------------------------------------------------------------------------------------------------------------- flows

def flows_view(months: Sequence[dict], rows: Dict[date, List[dict]], equity_all: Dict[date, Optional[float]]) -> dict:
    """Everything the page shows from AMFI's report. `months`: the stored months (dicts with month, aum, net_flow, folios, released, source_url),
    oldest first; `rows`: each of the last months' category rows (grp, section, category, net_flow, aum, folios); `equity_all`: the open-ended
    equity net inflow of every stored month (for the streak). Months are kept only while they follow each other without a gap."""
    ms = [m for m in months if m["month"] in rows]
    # keep the latest run of consecutive months, at most MONTHS_KEPT of them
    keep: List[dict] = []
    for m in reversed(ms):
        if keep and add_months(m["month"], 1) != keep[-1]["month"]:
            break
        keep.append(m)
        if len(keep) == MONTHS_KEPT:
            break
    keep.reverse()
    if not keep:
        return {"status": "empty", "reason": NOT_LOADED}
    labels = [m["month"] for m in keep]
    n = len(labels)

    def per_month(fn) -> List[Optional[float]]:
        return [fn(rows[m]) for m in labels]

    cats: Dict[str, List[Optional[float]]] = {c[0]: [None] * n for c in CATS}
    combined: Dict[str, List[bool]] = {c[0]: [False] * n for c in CATS}
    for i, m in enumerate(labels):
        for row in rows[m]:
            cid = cat_of(row["grp"], row["section"], row["category"])
            if cid is not None and row["net_flow"] is not None:
                cats[cid][i] = (cats[cid][i] or 0.0) + row["net_flow"]
        for cid in ("val", "con", "sec", "thm", "agh", "bh"):
            if cats[cid][i] is None:
                combined[cid][i] = True
    equity = per_month(lambda rs: ssum(x["net_flow"] for x in rs if x["grp"] == "equity" and x["section"] == "open") if any(
        x["grp"] == "equity" and x["section"] == "open" for x in rs) else None)
    hybrid = per_month(lambda rs: ssum(x["net_flow"] for x in rs if x["grp"] == "hybrid" and x["section"] == "open") if any(
        x["grp"] == "hybrid" and x["section"] == "open" for x in rs) else None)
    equity_aum = per_month(lambda rs: ssum(x["aum"] for x in rs if x["grp"] == "equity") if any(x["grp"] == "equity" for x in rs) else None)
    equity_folios = per_month(lambda rs: ssum(x["folios"] for x in rs if x["grp"] == "equity") if any(x["grp"] == "equity" for x in rs) else None)
    aum = [m["aum"] for m in keep]
    net = [m["net_flow"] for m in keep]
    folios = [m["folios"] for m in keep]

    i, p = n - 1, n - 2
    cur, prev = labels[i], (labels[p] if n > 1 else None)
    yago = i - 12 if n >= 13 else None

    def at(series, k):
        return None if k is None or k < 0 else series[k]

    eq_now, eq_prev = equity[i], at(equity, p)
    eq_rows_now = {cid: cats[cid][i] for cid in EQ_IDS}
    eq_rows_prev = {cid: at(cats[cid], p) for cid in EQ_IDS}
    both = [cid for cid in EQ_IDS if eq_rows_now[cid] is not None and eq_rows_prev[cid] is not None]

    def sh(ids, k, tot):
        vals = [at(cats[c], k) for c in ids]
        return share(ssum(vals), tot)

    rot = None
    if eq_prev and both and len(both) == len(EQ_IDS):
        rot = sum(abs(eq_rows_now[c] - eq_rows_prev[c]) for c in both) / 2 / eq_prev * 100
    breadth = sum(1 for c in both if eq_rows_now[c] > eq_rows_prev[c]) if both else None
    positives = sorted((v for v in eq_rows_now.values() if v is not None and v > 0), reverse=True)
    top3_ids = sorted((c for c in EQ_IDS if eq_rows_now[c] is not None and eq_rows_now[c] > 0), key=lambda c: -eq_rows_now[c])[:3]
    momentum = None
    if n >= 6 and all(v is not None for v in equity[n - 6:]):
        momentum = pct(sum(equity[n - 3:]), sum(equity[n - 6:n - 3]))
    # how many months in a row equity funds took in more than they paid out, back from this month (all stored months, not just the last 13)
    streak = 0
    k = cur
    while equity_all.get(k) is not None and equity_all[k] > 0:
        streak += 1
        k = add_months(k, -1)
    gainer = max(both, key=lambda c: eq_rows_now[c] - eq_rows_prev[c]) if both else None
    loser = min(both, key=lambda c: eq_rows_now[c] - eq_rows_prev[c]) if both else None
    liq = [cats["liq"][j] for j in range(n)]
    ovn = [cats["ovn"][j] for j in range(n)]
    days = calendar.monthrange(cur.year, cur.month)[1]
    folio_chg = None if prev is None or folios[i] is None or folios[p] is None else folios[i] - folios[p]
    k6 = i - 6 if n > 6 else None
    metrics = {
        "equity": r(eq_now), "equityPrev": r(eq_prev), "equityChg": r(pct(eq_now, eq_prev), 1),
        "equityYago": r(at(equity, yago)), "equityYoy": r(pct(eq_now, at(equity, yago)), 1), "yagoMonth": at(labels, yago).isoformat() if yago is not None else None,
        "runRate": r(eq_now * 12 / 1e5, 2) if eq_now is not None else None, "momentum": r(momentum, 1),
        "momentumSpan": (f"{mon(labels[n - 3])}–{mon(labels[i])} against {mon(labels[n - 6])}–{mon(labels[n - 4])}" if n >= 6 else None),
        "equityAum": r(equity_aum[i] / 1e5 if equity_aum[i] is not None else None, 2),
        "equityAumChg": r(pct(equity_aum[i], at(equity_aum, p)), 1),
        "equityAumShare": r(share(equity_aum[i], aum[i]), 1),
        "folios": folios[i], "folioChg": folio_chg, "folios6": r(pct(folios[i], at(folios, k6)), 1),
        "folios6From": at(labels, k6).isoformat() if k6 is not None else None,
        "equityFolios": equity_folios[i], "equityFolioChg": (None if prev is None or equity_folios[i] is None or equity_folios[p] is None
                                                             else equity_folios[i] - equity_folios[p]),
        "avgPerFolio": r(aum[i] * 1e7 / folios[i], 0) if aum[i] and folios[i] else None,
        "rotation": r(rot, 1), "breadth": breadth, "breadthOf": len(both),
        "top3": r(share(sum(positives[:3]), eq_now), 1) if positives and eq_now else None, "top3Names": [dict((c[0], c[1]) for c in CATS)[x] for x in top3_ids],
        "big": r(sh(("lc", "lmc"), i, eq_now), 1), "bigPrev": r(sh(("lc", "lmc"), p, eq_prev), 1) if prev else None,
        "smid": r(sh(("sc", "mc"), i, eq_now), 1), "smidPrev": r(sh(("sc", "mc"), p, eq_prev), 1) if prev else None,
        "sect": r(sh(("sec", "thm"), i, eq_now), 1), "sectPrev": r(sh(("sec", "thm"), p, eq_prev), 1) if prev else None,
        "industryAum": r(aum[i] / 1e5 if aum[i] is not None else None, 2), "industryAumChg": r(pct(aum[i], at(aum, p)), 1),
        "industryNet": r(net[i] / 1e5 if net[i] is not None else None, 2), "industryNetPrev": r(at(net, p) / 1e5 if at(net, p) is not None else None, 2),
        "cashShare": r(share(ssum([liq[i], ovn[i]]), net[i]), 0) if net[i] and net[i] > 0 else None,
        "cash": r(ssum([liq[i], ovn[i]]), 0),
        "liquidSwing": r(liq[i] - liq[p], 0) if prev and liq[i] is not None and liq[p] is not None else None,
        "etf": r(cats["eetf"][i], 0), "etfChg": r(pct(cats["eetf"][i], at(cats["eetf"], p)), 0) if (at(cats["eetf"], p) or 0) > 0 else None,
        "metalEtf": r(ssum([cats["getf"][i], cats["setf"][i]]), 0), "silverChg": r(pct(cats["setf"][i], at(cats["setf"], p)), 0) if (at(cats["setf"], p) or 0) > 0 else None,
        "hybrid": r(hybrid[i], 0), "hybridPrev": r(at(hybrid, p), 0),
        "index": r(cats["eidx"][i], 0), "indexPrev": r(at(cats["eidx"], p), 0),
        "perSecond": r(eq_now * 1e7 / (days * 86400), 0) if eq_now is not None else None,
        "foliosPerMinute": r(folio_chg / (days * 1440), 0) if folio_chg is not None else None,
        "streak": streak, "gainer": gainer, "loser": loser, "days": days,
    }
    return {
        "status": "ok", "source": FLOW_SOURCE, "sourcePage": FLOW_PAGE, "sourceUrl": keep[-1].get("source_url"),
        "month": cur.isoformat()[:7], "monthName": month_name(cur), "prevMonth": prev.isoformat()[:7] if prev else None,
        "prevName": month_name(prev) if prev else None, "released": keep[-1]["released"].isoformat() if keep[-1].get("released") else None,
        "labels": [m.isoformat()[:7] for m in labels], "short": [mon(m) for m in labels], "long": [mon_year(m) for m in labels],
        "equity": [r(v) for v in equity], "hybrid": [r(v) for v in hybrid], "aum": [r(v) for v in aum], "net": [r(v) for v in net],
        "folios": folios, "equityFolios": equity_folios, "equityAum": [r(v) for v in equity_aum],
        "cats": [{"id": c[0], "n": c[1], "g": c[2], "t": CAT_TEXT[c[0]], "v": [r(v) for v in cats[c[0]]],
                  "combined": combined[c[0]]} for c in CATS],
        "combinedWhy": COMBINED_WHY, "metrics": metrics,
        "sip": {"available": False, "why": SIP_WHY, "measures": list(SIP_MEASURES)},
    }


# ------------------------------------------------------------------------------------------------------------- sector groups

# The pack's rules (DATA_SPEC 1B), in order: the first that matches the scheme name (after a leading fund-house name that could cause a false match
# is removed) gives the group. Case-insensitive.
GROUP_RULES: Tuple[Tuple[str, str], ...] = (
    ("Defence", r"defen[cs]e"),
    ("IT and technology", r"\b(it|technology|tech|teck|digital|information technology|internet)\b"),
    ("Banking and financial", r"bank|financial|bfsi"),
    ("Pharma and healthcare", r"pharma|health"),
    ("Infrastructure", r"infra|build india|t\.i\.g\.e\.r"),
    ("Consumption", r"consum|fmcg|retail"),
    ("Manufacturing", r"manufactur|make in india|industrial|capital goods"),
    ("PSU", r"\bpsu\b|public sector|cpse"),
    ("Energy and commodities", r"energy|power|oil|commodit|metal|natural resources"),
    ("Auto and transport", r"auto|mobility|\bev\b|transport"),
    ("Services", r"services"),
    ("Housing and realty", r"housing|realty"),
    ("MNC", r"\bmnc\b"),
    ("Business cycle", r"business cycle|sector rotation"),
    ("Innovation", r"innovat|pioneer|ipo"),
    ("Factor and quant", r"quality|momentum|quant\b|multi-factor|minimum variance|low vol|alpha|quantamental"),
    ("ESG and ethical", r"esg|sustainab|ethical|comma"),
    ("Global", r"\bus\b|japan|taiwan|asian|international|global|nasdaq|world"),
    ("Opportunities", r"special (situation|opportunit)|opportunities fund"),
)
_GROUP_RE = [(g, re.compile(p, re.I)) for g, p in GROUP_RULES]
OTHER = "Other themes"
OTHER_MIN = 4
_HOUSE = re.compile(r"^(bank of india|canara robeco|icici prudential|union|bajaj finserv|mahindra manulife|kotak mahindra|baroda bnp paribas|quantum|quant|"
                    r"edelweiss|hdfc)\b\s*", re.I)
_DEBT_NAME = re.compile(r"debt|bond|\bsdl\b|gilt|g-sec|crisil|t-bill", re.I)
_SECT_CAT = re.compile(r"^equity schemes? - (sectoral|thematic|sectoral/ ?thematic)", re.I)
_INDEX_CAT = re.compile(r"^(index funds - equity funds|other scheme - index funds)$", re.I)

# Editorial text per group (the pack's SECT_PLAIN and DRIVERS): what the group is and what moves it. Descriptions, not readings or advice.
PLAIN = {
    "Defence": "Makers of military equipment, ships, aircraft parts and electronics, many of them government-owned.",
    "IT and technology": "Software and IT services companies, and digital and internet businesses.",
    "Banking and financial": "Banks, lenders, insurers, brokers and other financial companies.",
    "Pharma and healthcare": "Drug makers, hospitals and diagnostics.",
    "Infrastructure": "Builders of roads, power, ports and railways, and the companies that supply them.",
    "Consumption": "Companies whose customers are households: food, personal care, retail, autos and leisure.",
    "Manufacturing": "Factories: capital goods, chemicals, autos and electronics.",
    "PSU": "Companies the government owns or controls.",
    "Energy and commodities": "Oil, gas, power, metals and mining companies.",
    "Auto and transport": "Vehicle makers, parts suppliers and transport and logistics companies.",
    "Services": "Companies that offer services rather than goods: finance, healthcare, retail and telecom.",
    "Housing and realty": "Property developers, home lenders and building materials.",
    "MNC": "Indian arms of foreign multinational companies.",
    "Business cycle": "Funds that move between sectors as the economy moves through its cycle.",
    "Innovation": "New-age and recently listed companies, and businesses built on new ideas.",
    "Factor and quant": "Funds that pick stocks by a rule: momentum, quality, low volatility, value or a quant model.",
    "ESG and ethical": "Funds that screen companies on environmental, social and governance standards or ethical rules.",
    "Global": "Funds that invest in companies outside India, such as in the US, Japan or Taiwan.",
    "Opportunities": "Funds that look for special situations and opportunities across sectors.",
    OTHER: "Other themed funds that fit none of the groups above.",
}
DRIVERS = {
    "Banking and financial": "Interest rates, loan growth and bad loans.", "Opportunities": "The manager's picks; no single driver.",
    "Factor and quant": "Which style is in favour: momentum, quality or low volatility.",
    "Infrastructure": "Government spending on roads, power and railways, and interest rates.",
    "Business cycle": "Where the economy is in its cycle and the manager's timing.",
    "Consumption": "Household income, inflation, rural demand and the monsoon.",
    "IT and technology": "US and European tech spending, the rupee-dollar rate and AI-led shifts in demand.",
    "Pharma and healthcare": "US generic-drug approvals and prices, the rupee and hospital demand.",
    "Manufacturing": "Factory orders, production-linked incentives and exports.", "Innovation": "Listings of new-age companies and appetite for growth stocks.",
    "Energy and commodities": "Crude oil, metal prices and power demand.",
    "Auto and transport": "Vehicle sales, fuel and raw-material costs, EV adoption and freight volumes.",
    "Defence": "Government defence budgets, export orders and order books of a few large companies.",
    "MNC": "Steady parent-backed businesses; royalty and dividend policy.", "PSU": "Government policy, dividends and disinvestment.",
    "ESG and ethical": "What the screens exclude; often tilts to IT and consumer stocks.",
    "Global": "US and Asian markets and the rupee; limited by overseas investment caps.",
    "Services": "Domestic demand for finance, healthcare, retail and telecom.", "Housing and realty": "Home-loan rates, property sales and cement demand.",
    OTHER: "Depends on each fund's theme.",
}


def is_index(category: str) -> bool:
    return bool(_INDEX_CAT.match(category.strip()))


def sector_group(name: str, category: str) -> Optional[str]:
    """The pack's group for one fund, or None when it does not count (not sectoral, thematic or an equity index fund; a debt index fund; an index
    fund that fits no group)."""
    cat = category.strip()
    idx = is_index(cat)
    if not idx and not _SECT_CAT.match(cat):
        return None
    if _DEBT_NAME.search(name):
        return None
    bare = _HOUSE.sub("", name.strip(), count=1)
    for g, rx in _GROUP_RE:
        if rx.search(bare):
            return g
    return None if idx else OTHER


def _wavg(funds: Sequence[dict], key: str) -> Optional[float]:
    """Size-weighted average over the funds that have both the value and a size."""
    pairs = [(f[key], f["aum"]) for f in funds if f.get(key) is not None and f.get("aum")]
    tot = sum(w for _, w in pairs)
    return sum(v * w for v, w in pairs) / tot if tot else None


def quarter_label(d: Optional[date]) -> Optional[str]:
    """AMFI's quarterly average assets ending in month d, e.g. 'Jul–Sep 2026 average'."""
    if d is None:
        return None
    start = add_months(date(d.year, d.month, 1), -2)
    return f"{mon(start)}–{mon(d)} {d.year} average"


def aum_label(d: Optional[date], kind: Optional[str]) -> Optional[str]:
    """Task #656: the date of a fund-size figure in words: AMFI's month-end AUM ('Nov 2026 month-end') or its quarterly average ('Jul–Sep 2026 average')."""
    if d is None:
        return None
    return f"{mon(d)} {d.year} month-end" if kind == "month" else quarter_label(d)


def sector_groups(funds: Sequence[dict], this_year: int) -> List[dict]:
    """The pack's per-group figures (DATA_SPEC 4). Each fund: name, category, aum (rupees crore), r1y, r3y, r5y, sip3y, fall3y, ter, launch (date)."""
    by: Dict[str, List[dict]] = {}
    for f in funds:
        g = sector_group(f["name"], f["category"])
        if g is not None:
            by.setdefault(g, []).append({**f, "index": is_index(f["category"])})
    out = []
    for g, fs in by.items():
        if g == OTHER and len(fs) < OTHER_MIN:
            continue
        aum = sum(f["aum"] for f in fs if f.get("aum"))
        pas = [f for f in fs if f["index"]]
        r1s = [f["r1y"] for f in fs if f.get("r1y") is not None]
        ters = [f["ter"] for f in fs if f.get("ter") is not None]
        sized = sorted((f for f in fs if f.get("aum")), key=lambda f: -f["aum"])
        r3, f3 = _wavg(fs, "r3y"), _wavg(fs, "fall3y")
        row = {
            "s": g, "plain": PLAIN.get(g, ""), "drivers": DRIVERS.get(g, ""),
            "n": len(fs), "pas": len(pas), "aum": r(aum, 0) if aum else None, "aumPas": r(sum(f["aum"] for f in pas if f.get("aum")), 0),
            "r1": r(_wavg(fs, "r1y")), "r3": r(r3), "r5": r(_wavg(fs, "r5y")), "s3": r(_wavg(fs, "sip3y")), "f3": r(f3),
            "ter": r(statistics.median(ters)) if ters else None, "hi": r(max(r1s)) if r1s else None, "lo": r(min(r1s)) if r1s else None,
            "new26": sum(1 for f in fs if f.get("launch") and f["launch"].year == this_year),
            "new25": sum(1 for f in fs if f.get("launch") and f["launch"].year == this_year - 1),
            "top": [[f["name"], r(f["aum"], 0), r(f.get("r1y")), r(f.get("r3y")), r(f.get("ter")), r(f.get("fall3y")),
                     f["launch"].isoformat() if f.get("launch") else None, 1 if f["index"] else 0] for f in sized[:5]],
        }
        row["rpf"] = r(r3 / abs(f3)) if r3 is not None and f3 else None
        row["need"] = r((1 / (1 + f3 / 100) - 1) * 100, 1) if f3 is not None and f3 > -100 else None
        row["topSh"] = r(sized[0]["aum"] / aum * 100, 1) if sized and aum else None
        row["pasSh"] = r(row["aumPas"] / aum * 100, 1) if aum else None
        row["spread"] = r(row["hi"] - row["lo"]) if row["hi"] is not None and row["lo"] is not None else None
        out.append(row)
    out.sort(key=lambda x: -(x["aum"] or 0))
    return out


def sectors_view(funds: Sequence[dict], this_year: int) -> dict:
    if not funds:
        return {"status": "empty", "reason": NO_FUNDS}
    groups = sector_groups(funds, this_year)
    if not groups:
        return {"status": "empty", "reason": NO_FUNDS}
    ranked = sorted((g for g in groups if g["r1"] is not None), key=lambda g: -g["r1"])
    ret = max((f["retDate"] for f in funds if f.get("retDate")), default=None)
    # task #656: one date for the Size column, the one most funds share (AMFI's latest month-end); funds whose size is from another date are counted
    # and named in the label so no figure passes for a date it is not from
    aum_dates = [(f["aumAsOf"], f.get("aumKind") or "quarter") for f in funds if f.get("aumAsOf") and f.get("aum")]
    aum_asof, aum_kind = max(set(aum_dates), key=lambda k: (aum_dates.count(k), k[0])) if aum_dates else (None, None)
    others = sum(1 for k in aum_dates if k != (aum_asof, aum_kind))
    label = aum_label(aum_asof, aum_kind)
    if label and others:
        label += f"; {others} {'fund' if others == 1 else 'funds'} from an earlier figure"
    best, worst = (ranked[0], ranked[-1]) if ranked else (None, None)
    return {
        "status": "ok", "source": FUND_SOURCE, "groups": groups, "year": this_year,
        "retDate": ret.isoformat() if ret else None, "aumAsOf": aum_asof.isoformat() if aum_asof else None, "aumLabel": label,
        "aumKind": aum_kind, "aumOther": others,
        "totals": {"aum": r(sum(g["aum"] or 0 for g in groups), 0), "n": sum(g["n"] for g in groups), "groups": len(groups),
                   "new26": sum(g["new26"] for g in groups), "best": best["s"] if best else None, "worst": worst["s"] if worst else None,
                   "spread": r(best["r1"] - worst["r1"], 1) if best and worst else None},
        "rules": "FinLit's grouping by fund name: active sectoral and thematic funds, and equity index funds that fit a group (Direct plan, Growth option).",
    }


# ------------------------------------------------------------------------------------------------------------- reading the database

# task #656: the fund's size is AMFI's latest month-end AUM for the scheme (mf_aum_month, the "Daily AUM" on the month's last working day, all plans
# together, the same family total as mf_schemes.aum_lakh); the quarterly average in mf_schemes is the fallback for a fund with no month-end figure
FUND_SQL = ("SELECT s.code, s.name, s.category, s.aum_lakh, s.aum_asof, s.aum_kind, am.aum_crore AS m_crore, am.day AS m_day, "
            "s.r1y, s.r3y, s.r5y, s.sip3y, s.mdd3y_m, s.ter, s.metrics_date, x.x_launch "
            "FROM mf_schemes s LEFT JOIN mf_screen x ON x.x_code = s.code "
            "LEFT JOIN LATERAL (SELECT a.aum_crore, a.day FROM mf_aum_month a WHERE a.fkey = s.family ORDER BY a.month DESC LIMIT 1) am ON true "
            "WHERE s.active AND s.plan = 'Direct' AND s.option_class = 'Growth' "
            "AND (s.category ~* '^equity schemes? - (sectoral|thematic)' OR s.category IN ('Index Funds - Equity Funds', 'Other Scheme - Index Funds'))")


def fund_row(rec) -> dict:
    month_end = rec["m_crore"] is not None and rec["m_crore"] > 0 and (rec["aum_asof"] is None or rec["m_day"] >= rec["aum_asof"])
    aum = rec["m_crore"] if month_end else None if rec["aum_lakh"] is None else rec["aum_lakh"] / 100
    return {"name": rec["name"], "category": rec["category"], "aum": aum, "aumAsOf": rec["m_day"] if month_end else rec["aum_asof"],
            "aumKind": "month" if month_end or rec["aum_kind"] == "m" else "quarter",
            "r1y": rec["r1y"], "r3y": rec["r3y"], "r5y": rec["r5y"], "sip3y": rec["sip3y"], "fall3y": rec["mdd3y_m"], "ter": rec["ter"],
            "retDate": rec["metrics_date"], "launch": rec["x_launch"]}


async def build(pool, today: Optional[date] = None) -> dict:
    today = today or date.today()
    async with pool.acquire() as conn:
        months = [dict(m) for m in await conn.fetch(
            "SELECT month, aum, net_flow, folios, released, source_url FROM mf_industry_months WHERE status = 'ok' ORDER BY month")]
        rows: Dict[date, List[dict]] = {}
        equity_all: Dict[date, Optional[float]] = {}
        if months:
            first = months[-MONTHS_KEPT]["month"] if len(months) >= MONTHS_KEPT else months[0]["month"]
            for rec in await conn.fetch("SELECT month, grp, section, category, net_flow, aum, folios FROM mf_industry WHERE month >= $1 ORDER BY month, pos", first):
                rows.setdefault(rec["month"], []).append(dict(rec))
            equity_all = {rec["month"]: rec["v"] for rec in await conn.fetch(
                "SELECT month, sum(net_flow) AS v FROM mf_industry WHERE grp = 'equity' AND section = 'open' GROUP BY month")}
        funds = [fund_row(x) for x in await conn.fetch(FUND_SQL)]
    flows = flows_view(months, rows, equity_all) if months else {"status": "empty", "reason": NOT_LOADED}
    sectors = sectors_view(funds, today.year)
    return {"status": "ok" if flows.get("status") == "ok" or sectors.get("status") == "ok" else "empty",
            "flows": flows, "sectors": sectors, "disclaimer": DISCLAIMER,
            "links": {"sectorPulse": "/sectors", "rotation": "/sectors/rotation"}}


async def _ver(redis, key: str) -> str:
    try:
        v = await redis.get(key)
        return v.decode() if isinstance(v, bytes) else (v or "0")
    except Exception:
        return "0"


@router.get("/sip-pulse")
async def sip_pulse(request: Request) -> Response:
    """SIP Pulse: AMFI's category flows and FinLit's sector fund groups, built once per data version (AMFI report and fund data) and kept in Redis."""
    store = request.app.state.store
    rk = f"sipp:{await _ver(store.redis, 'mfi:ver')}:{await _ver(store.redis, 'mf:ver')}"
    try:
        hit = await store.redis.hmget(rk, ["body", "etag"])
    except Exception:
        hit = [None, None]
    if hit[0] is None:
        body = dumps(await build(store.pool))
        etag = etag_for(body)
        try:
            await store.redis.hset(rk, mapping={"body": body, "etag": etag})
            await store.redis.expire(rk, CACHE_TTL)
        except Exception:
            pass
    else:
        body, etag = hit[0], hit[1].decode() if isinstance(hit[1], bytes) else hit[1]
    headers = {"ETag": etag, "Cache-Control": CACHE_HEADER}
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)
