"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step a): the charts of a deep report, drawn from the figures FinLit already keeps for it.

Every chart is built here, by code, from three stores that exist already; nothing is estimated and nothing comes from another site:
  - `doc_facts` (learn/nightfacts.py, every night): the five quarters of the largest companies' results and the quarter's sums. Gives
    "Five quarters of revenue and profit" and, where the industry's operating margin is measured against revenue, "Five quarters of margins";
  - `doc_figures` (learn/figures.py, every night): each company's market value and its share of the group's value. Gives
    "Share of the industry's market value";
  - the saved daily valuation of the NSE index that covers the same companies (finlit/indices.py, NSE's published P/E via the data provider, kept
    six hours). Gives "Valuation against its own five years". Only a doc with an index of its own companies has it (INDEX below); a doc
    without one has no such chart, never a stand-in index;
  - the same two stores, company by company (task #890 follow-up, the plan's "5 or more charts" row): revenue growth on the same quarter a year
    earlier and the operating margin of the newest quarter (doc_facts), and the P/E and one-year return of the largest companies against the
    group's median (doc_figures), each a ranked list of labelled bars (kind "rank") with the group's figure beside it;
  - the Industry KPI registry's per-company table (kpireg/service.industry_table, A13: every value the company's own, copied from its filing's
    page). Gives the KPI trend (a bank's gross NPA, five quarters, the largest companies), each line's newest point linked to its filing page.

A chart is a plain dict the page draws (frontend learn/ReportCharts.tsx, the FinLit AI chart component for bars and lines): its title, unit,
periods, series, the data table it is drawn from (the same numbers), its source and the date of its figures. A chart missing what it needs is
not drawn: `notes` says why, so a blank always has its reason. Charts go on the Full report's own sections (SECTION), only to a reader the
section is open to; a locked section never carries one (api.doc_payload). Describes, never advises.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from . import figures, measures, pack, sources

log = logging.getLogger(__name__)

# where each chart sits: the section of the Full report that discusses its figures (every deep report has these 17 keys)
SECTION = {"quarters": "quarter", "growth": "quarter", "margins": "profit", "company_margins": "profit", "shares": "peer", "returns": "peer",
           "valuation": "val", "pe": "val", "kpi": "bs"}
TOP_RANK = 8                        # companies in a ranked chart (growth, margin, P/E, return): the largest by market value
KPI_LINES = 3                       # companies drawn in the KPI trend (the chart's colour-checked series)
KPI_MIN_QUARTERS = 3                # a company is drawn with three filed quarters or more
TOP_SHARES = 10                     # companies named in the share chart; the rest are one "Other companies" row
SRC_RESULTS = "FinLit data: each company's quarterly results as filed with the exchanges (consolidated where filed)"
SRC_VALUE = figures.SOURCE

# The NSE index whose companies are the doc's own, and how the page names it. A doc not listed has no valuation chart: an index of other
# companies would not be this group's history (the NBFC, auto components, petroleum products, cement, power, telecom and industrials docs
# have no NSE index of their own companies).
INDEX: Dict[str, Tuple[str, str]] = {
    "A-I-financial-services--banks": ("NIFBAN", "Nifty Bank"),
    "A-B-financial-services--banks--public-sector-bank": ("NIFPSUBAN", "Nifty PSU Bank"),
    "A-M-financial-services": ("NIFFINSER", "Nifty Financial Services"),
    "A-I-information-technology--it-software": ("NIFIT", "Nifty IT"),
    "A-M-information-technology": ("NIFIT", "Nifty IT"),
    "A-I-healthcare--pharmaceuticals-biotechnology": ("NIFPHA", "Nifty Pharma"),
    "A-S-healthcare": ("NIFHEAIND", "Nifty Healthcare"),
    "A-S-automobile-and-auto-components": ("NIFAUT", "Nifty Auto"),
    "A-I-automobile-and-auto-components--automobiles": ("NIFAUT", "Nifty Auto"),
    "A-S-fast-moving-consumer-goods": ("NIFFMC", "Nifty FMCG"),
    "A-S-consumer-durables": ("NIFCONDUR", "Nifty Consumer Durables"),
    "A-M-energy": ("NIFENE", "Nifty Energy"),
    "A-M-commodities": ("NIFCOM", "Nifty Commodities"),
    # launch check, 21 Dec 2026: the deep reports added since (A3 batches 3 to 8) whose NSE index holds the group's own companies; a mixed index
    # (Nifty Auto for 2/3 wheelers alone, Nifty Financial Services ex-Bank for NBFCs) is not this group's history and stays out
    "A-B-financial-services--banks--private-sector-bank": ("NIFPRIBAN", "Nifty Private Bank"),
    "A-B-healthcare--pharmaceuticals-biotechnology--pharmaceuticals": ("NIFPHA", "Nifty Pharma"),
    "A-I-consumer-durables--consumer-durables": ("NIFCONDUR", "Nifty Consumer Durables"),
    "A-I-financial-services--capital-markets": ("NIFCAPMAR", "Nifty Capital Markets"),
    "A-M-healthcare": ("NIFHEAIND", "Nifty Healthcare"),
    "A-S-financial-services": ("NIFFINSER", "Nifty Financial Services"),
    "A-S-media-entertainment-publication": ("NIFMED", "Nifty Media"),
    "A-S-realty": ("NIFREA", "Nifty Realty"),
}


def _n(v: Any) -> Optional[float]:
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def _r(v: Optional[float], d: int = 1) -> Optional[float]:
    return None if v is None else round(v, d)


def _day(iso: str) -> str:
    """'18 Dec 2026' from an ISO day; 'Dec 2021' from a month."""
    from datetime import date
    try:
        d = date.fromisoformat(iso if len(iso) == 10 else iso + "-01")
    except ValueError:
        return iso
    return d.strftime("%b %Y") if len(iso) == 7 else f"{d.day} {d.strftime('%b %Y')}"


def _table(head: List[str], x: List[str], series: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The data table of a chart: one row per period, one column per series, the same numbers the chart draws."""
    return {"head": head, "rows": [[p] + [s["values"][i] for s in series] for i, p in enumerate(x)]}


def chart(cid: str, kind: str, title: str, unit: str, x: List[str], series: List[Dict[str, Any]], source: str, as_of: Optional[str],
          note: str = "", x_head: str = "Quarter ended") -> Dict[str, Any]:
    return {"id": cid, "kind": kind, "title": title, "unit": unit, "x": x, "series": series, "source": source, "asOf": as_of, "note": note,
            "table": _table([x_head] + [s["name"] for s in series], x, series)}


# ------------------------------------------------------------------------------------------------------------------------- the four charts
def quarters_chart(facts: Optional[Dict[str, Any]], lender: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Five quarters of the summed revenue and profit of the largest companies with results for all five (nightfacts.quarter_sums)."""
    qs = (facts or {}).get("quarter_sums") or {}
    x = list(qs.get("quarters") or [])
    rev, npf = qs.get("revenue") or [], qs.get("net_profit") or []
    if len(x) != 5 or len(rev) != 5 or len(npf) != 5:
        return None, "Five quarters of revenue and profit: no five quarters of results are held for this group's largest companies yet."
    n = qs.get("companies")
    first = {"all": "Interest earned", "some": "Revenue (a bank's: interest earned)"}.get(lender, "Revenue")
    series = [{"name": first, "values": [_r(_n(v)) for v in rev]}, {"name": "Net profit", "values": [_r(_n(v)) for v in npf]}]
    note = (f"The sum of the {n} largest companies with results for all five quarters; companies another listed company already includes "
            "are left out. Net profit is attributable to shareholders.")
    if lender:
        note += " A bank's first results line is its interest earned; fees and treasury income are in its other income."
    if qs.get("exceptional"):
        names = sorted({e["symbol"] for e in qs["exceptional"]})
        note += f" Quarters with exceptional items a tenth or more of profit: {', '.join(names[:6])}{' and others' if len(names) > 6 else ''}."
    return chart("quarters", "bar", f"Five quarters of {'interest earned' if lender == 'all' else 'revenue'} and net profit", "₹ Cr", x, series, SRC_RESULTS, facts.get("as_of"), note), None


# NSE industries whose companies are lenders other than banks (NBFCs, housing finance, microfinance, financial institutions): their operating
# profit is struck after interest, the cost of their business (#1845), over total income. FinLit's nightly quarters for these companies hold
# operating profit on the old basis (before interest) until each report is rebuilt (normalize/lender_basis.py restates a report only when it
# is served), so a chart would show 70-99% "margins" (the coordinator, 22 Dec 2026): no margin chart, with this reason, until the stored
# quarters are all on the after-interest basis.
FINANCE_INDUSTRIES = ("Finance",)
FINANCE_MARGINS = ("Margins: a lender's operating margin is after interest (the cost of its business) and over its total income. FinLit's "
                   "stored quarters for these lenders are being restated on that basis, so no margin chart is drawn yet; the margins in this "
                   "section's text and tables are on the after-interest basis, and a company whose margin is withheld says why.")


def margins_chart(facts: Optional[Dict[str, Any]], lender: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Five quarters of the group's operating and net margins (sums over the same companies, each quarter), where the operating margin is a share
    of revenue. A lender's operating margin is a share of total income, which the nightly results do not hold per quarter: no chart, said so."""
    if lender == "finance":
        return None, FINANCE_MARGINS
    if lender:
        return None, ("Five quarters of margins: a bank's operating margin is measured against its total income, which FinLit's nightly results "
                      "do not hold quarter by quarter yet, so it is not drawn; the margins are in the text and tables of this section.")
    res = [r for r in (facts or {}).get("results_top") or [] if r.get("quarters")]
    if not res:
        return None, "Five quarters of margins: no five quarters of results are held for this group's largest companies yet."
    qp = max((r["quarters"] for r in res), key=lambda p: p[-1])
    left = set((facts or {}).get("left_out") or [])

    def full(r, k):
        v = r.get(k) or []
        return len(v) == 5 and all(_n(a) is not None for a in v)
    same = [r for r in res if r["quarters"] == qp and r["symbol"] not in left and full(r, "revenue") and full(r, "operating_profit") and full(r, "net_profit")]
    if len(same) < 3:
        return None, "Five quarters of margins: fewer than three of the largest companies have every figure for all five quarters."
    op, net = [], []
    for i in range(5):
        rev = sum(_n(r["revenue"][i]) for r in same)
        op.append(_r(100 * sum(_n(r["operating_profit"][i]) for r in same) / rev) if rev > 0 else None)
        net.append(_r(100 * sum(_n(r["net_profit"][i]) for r in same) / rev) if rev > 0 else None)
    series = [{"name": "Operating margin", "values": op}, {"name": "Net margin", "values": net}]
    note = (f"Over the {len(same)} largest companies with every figure for all five quarters: their operating profit (EBITDA) and net profit as a "
            "share of their revenue, each quarter.")
    return chart("margins", "line", "Five quarters of margins", "%", list(qp), series, SRC_RESULTS, facts.get("as_of"), note), None


def shares_chart(figs: Optional[Dict[str, Any]], names: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Each large company's share of the group's market value (figures.companies_of), the rest as one row, adding up to 100."""
    cos = (figs or {}).get("companies") or {}
    rows = sorted(((s, _n(c.get("share_of_value_pct")), _n(c.get("market_cap"))) for s, c in cos.items()), key=lambda t: -(t[1] or -1))
    rows = [t for t in rows if t[1] is not None]
    if len(rows) < 2:
        return None, "Share of the industry's market value: the night's market values of this group's companies are not held yet."
    top = rows[:TOP_SHARES]
    rest = rows[TOP_SHARES:]
    x = [names.get(s) or s for s, _, _ in top]
    share = [_r(p) for _, p, _ in top]
    value = [_r(v, 0) for _, _, v in top]
    if rest:
        x.append(f"Other companies ({len(rest)})")
        share.append(_r(max(0.0, 100 - sum(p for _, p, _ in top))))
        value.append(_r(sum(v or 0 for _, _, v in rest), 0))
    series = [{"name": "Share of market value", "values": share}, {"name": "Market value (₹ Cr)", "values": value}]
    g = (figs or {}).get("group") or {}
    note = (f"{len(rows)} companies, ₹{figures.inr(g.get('total_value_cr')) if g.get('total_value_cr') else '—'} Cr in all. "
            "A company another listed company already includes is left out of the sum.")
    c = chart("shares", "share", "Share of the industry's market value", "%", x, series, SRC_VALUE, (figs or {}).get("as_of"), note, x_head="Company")
    return c, None


# ------------------------------------------------------------------------------------------------------------- the ranked company charts
_MONTH = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def _ym(label: Any) -> Optional[Tuple[int, int]]:
    m = re.match(r"\s*([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{4})\s*$", str(label or ""))
    return (int(m.group(2)), _MONTH[m.group(1).lower()]) if m and m.group(1).lower() in _MONTH else None


def _qwords(label: Any) -> str:
    """A quarter as the reports write it: 'Sep 2026' (the quarter's last month) -> 'Jul–Sep 2026'; anything else as given."""
    ym = _ym(label)
    if not ym:
        return str(label)
    names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{names[(ym[1] - 3) % 12]}–{names[ym[1] - 1]} {ym[0]}"


def _year_apart(a: Any, b: Any) -> bool:
    x, y = _ym(a), _ym(b)
    return bool(x and y and y == (x[0] + 1, x[1]))


def rank(cid: str, title: str, unit: str, x: List[str], name: str, values: List[Optional[float]], source: str, as_of: Optional[str], note: str,
         ref: Optional[Tuple[str, Optional[float]]] = None) -> Dict[str, Any]:
    """A ranked list of labelled bars, one per company (values may be negative), with the group's figure beside it (`ref`)."""
    c = chart(cid, "rank", title, unit, x, [{"name": name, "values": values}], source, as_of, note, x_head="Company")
    if ref and ref[1] is not None:
        c["ref"] = {"label": ref[0], "value": ref[1]}
    return c


def _results(facts: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The largest companies' five quarters (market value order), without a company another listed company already includes."""
    left = set((facts or {}).get("left_out") or [])
    return [r for r in (facts or {}).get("results_top") or [] if r.get("symbol") not in left and len(r.get("quarters") or []) == 5]


BLANK = ("not filed, or blanked by FinLit because the data provider repeated another quarter's figures (task #907); never filled in or "
         "estimated")


def _newest(rows: List[Dict[str, Any]]) -> Optional[List[str]]:
    """The five quarters most of the largest companies share, among those ending with the newest quarter held."""
    qs = [tuple(r["quarters"]) for r in rows if _ym(r["quarters"][4])]
    if not qs:
        return None
    last = max(_ym(q[4]) for q in qs)
    common = Counter(q for q in qs if _ym(q[4]) == last).most_common()
    return list(max(common, key=lambda kv: (kv[1], _year_apart(kv[0][0], kv[0][4])))[0])


def _pick(facts: Optional[Dict[str, Any]], need) -> Tuple[Optional[List[str]], List[Tuple[str, Any]], List[str]]:
    """The newest quarter, the companies drawn for it (market value order, at most TOP_RANK: `need(r)` gives the bar's value or None), and the
    companies passed over on the way because a figure of theirs is blank for the quarters needed (named in the chart's note)."""
    rows = _results(facts)
    newest = _newest(rows)
    drawn: List[Tuple[str, Any]] = []
    blank: List[str] = []
    for r in rows:
        if len(drawn) >= TOP_RANK:
            break
        if newest is None or list(r["quarters"]) != newest:
            continue                    # its results are not for the newest quarter yet: another quarter's figures are not compared
        v = need(r)
        if v is None:
            blank.append(r["symbol"])
        else:
            drawn.append((r["symbol"], v))
    return newest, drawn, blank


def _blank_note(blank: List[str], names: Dict[str, str], what: str) -> str:
    if not blank:
        return ""
    return f" Left out, with no {what} held: {', '.join(names.get(s) or s for s in blank)} ({BLANK})."


def growth_chart(facts: Optional[Dict[str, Any]], names: Dict[str, str], lender: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Each large company's revenue (a bank's interest earned) in the newest quarter against the same quarter a year earlier, the five-quarter
    sum's growth beside it. A blank quarter (not filed, or a provider copy the store blanked, #907) leaves the company out, named in the note."""
    what = {"all": "Interest earned", "some": "Revenue (a bank's: interest earned)"}.get(lender, "Revenue")

    def need(r):
        rev = r.get("revenue") or []
        if len(rev) != 5 or not _year_apart(r["quarters"][0], r["quarters"][4]):
            return None
        a, b = _n(rev[0]), _n(rev[4])
        return _r(100 * (b / a - 1)) if a and a > 0 and b is not None else None
    newest, rows, blank = _pick(facts, need)
    if newest is None or not _year_apart(newest[0], newest[4]) or len(rows) < 3:
        return None, (f"{what} growth by company: fewer than three of the largest companies have both quarters held."
                      + _blank_note(blank, names, "figure for one of the two quarters"))
    qs = (facts or {}).get("quarter_sums") or {}
    rv = qs.get("revenue") or []
    group = (_r(100 * (_n(rv[4]) / _n(rv[0]) - 1)) if len(rv) == 5 and _n(rv[0]) and _n(rv[4]) is not None
             and list(qs.get("quarters") or []) == list(newest) else None)
    note = f"Each company's {what.lower()} in {_qwords(newest[4])} against {_qwords(newest[0])}, as filed."
    if group is not None:
        note += f" The group's figure is the sum of the {qs.get('companies')} largest companies with results for all five quarters."
    note += _blank_note(blank, names, "figure for one of the two quarters")
    return rank("growth", f"{what} growth by company, {_qwords(newest[4])} on {_qwords(newest[0])}", "%", [names.get(s) or s for s, _ in rows],
                f"{what} growth", [g for _, g in rows], SRC_RESULTS, (facts or {}).get("as_of"), note,
                ("The largest companies together", group)), None


def company_margins_chart(facts: Optional[Dict[str, Any]], names: Dict[str, str], lender: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Each large company's operating margin (operating profit, EBITDA, over revenue) in the newest quarter, the group's beside it. Never for a
    lender or a group with lenders: their operating margin is on another basis (C2's lender basis), and the five-quarter margins chart's note
    already says why, so nothing is drawn and nothing repeated. A blank quarter leaves the company out, named in the note."""
    if lender:
        return None, None
    got: Dict[str, Tuple[float, float]] = {}

    def need(r):
        rev, op = r.get("revenue") or [], r.get("operating_profit") or []
        if len(rev) == 5 and len(op) == 5 and _n(rev[4]) and _n(rev[4]) > 0 and _n(op[4]) is not None:
            got[r["symbol"]] = (_n(rev[4]), _n(op[4]))
            return _r(100 * _n(op[4]) / _n(rev[4]))
        return None
    newest, rows, blank = _pick(facts, need)
    if newest is None or len(rows) < 3:
        return None, ("Operating margin by company: fewer than three of the largest companies have revenue and operating profit for the newest "
                      "quarter." + _blank_note(blank, names, "revenue or operating profit for the quarter"))
    tot_rev, tot_op = sum(got[s][0] for s, _ in rows), sum(got[s][1] for s, _ in rows)
    note = (f"Operating profit (EBITDA) as a share of revenue in {_qwords(newest[4])}, as each company filed it. The group's figure is over the "
            "companies drawn." + _blank_note(blank, names, "revenue or operating profit for the quarter"))
    return rank("company_margins", f"Operating margin by company, {_qwords(newest[4])}", "%", [names.get(s) or s for s, _ in rows],
                "Operating margin", [v for _, v in rows], SRC_RESULTS, (facts or {}).get("as_of"), note,
                ("These companies together", _r(100 * tot_op / tot_rev) if tot_rev > 0 else None)), None


def _by_value(figs: Optional[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    cos = (figs or {}).get("companies") or {}
    return sorted(cos.items(), key=lambda kv: -(_n(kv[1].get("market_cap")) or -1))


PE_MIN_EARNINGS_CR = 1.0             # a P/E on four quarters' profit under ₹1 Cr is not meaningful (n.m.), never a bar


def pe_chart(figs: Optional[Dict[str, Any]], names: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The P/E of the largest companies on the report's live basis (figures.pe_ttm: market value ÷ the last four quarters' profit attributable to
    shareholders) against the group's median. A loss, a profit under ₹1 Cr, or four quarters not held is "n.m." with its reason in the note,
    never a bar."""
    drawn, nm = [], []
    for s, c in _by_value(figs)[:TOP_RANK]:
        pe, mc = _n(c.get("pe_ttm")), _n(c.get("market_cap"))
        if pe and pe > 0 and mc and mc / pe >= PE_MIN_EARNINGS_CR:
            drawn.append((s, _r(pe)))
        else:
            nm.append(names.get(s) or s)
    if len(drawn) < 3:
        return None, "P/E of the largest companies: fewer than three of them have a meaningful P/E on the night's figures."
    g = (figs or {}).get("group") or {}
    note = ("Market value over the last four quarters' profit attributable to shareholders (continuing operations where material), the basis of "
            f"the P/E in this report. The median covers the companies worth ₹{figures.BIG_CR} Cr or more.")
    if nm:
        note += (f" n.m. (not meaningful, so not drawn): {', '.join(nm)}, with a loss or a profit under ₹{PE_MIN_EARNINGS_CR:.0f} Cr over the "
                 "last four quarters, or four quarters not held.")
    return rank("pe", "P/E of the largest companies", "×", [names.get(s) or s for s, _ in drawn], "P/E", [v for _, v in drawn], SRC_VALUE,
                (figs or {}).get("as_of"), note, ("The group's median", _r(_n(g.get("median_pe_ttm"))))), None


def returns_chart(figs: Optional[Dict[str, Any]], names: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The one-year share price return of the largest companies (the screener's own figure) against the group's median."""
    top = [(s, _r(_n(c.get("return_1y")))) for s, c in _by_value(figs)[:TOP_RANK] if _n(c.get("return_1y")) is not None]
    if len(top) < 3:
        return None, "One-year return of the largest companies: fewer than three of them have a one-year return on the night's figures."
    g = (figs or {}).get("group") or {}
    note = (f"The change in each company's share price over one year to the date shown, as FinLit's screener measures it. The median covers the "
            f"companies worth ₹{figures.BIG_CR} Cr or more.")
    return rank("returns", "One-year return of the largest companies", "%", [names.get(s) or s for s, _ in top], "One-year return",
                [v for _, v in top], SRC_VALUE, (figs or {}).get("as_of"), note, ("The group's median", _r(_n(g.get("median_return_1y"))))), None


def valuation_chart(doc_id: str, saved: Optional[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The NSE index's daily P/E over five years, as month-end points (the last day of each month held), with its median and today's place."""
    if doc_id not in INDEX:
        return None, None               # no index of this group's own companies: no chart and nothing to explain beside the text
    code, name = INDEX[doc_id]
    rows = [r for r in (saved or {}).get("rows") or [] if _n(r.get("pe"))]
    if len(rows) < 250:
        return None, f"Valuation against its own five years: {name}'s daily P/E history is being fetched; it appears here once it has been read."
    month: Dict[str, Dict[str, Any]] = {}
    for r in rows:                      # rows are oldest first: the last day of each month wins
        month[r["d"][:7]] = r
    pts = [month[k] for k in sorted(month)]
    vals = sorted(_n(r["pe"]) for r in rows)
    med = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
    now = _n(rows[-1]["pe"])
    below = sum(1 for v in vals if v <= now)
    pct = round(100 * below / len(vals))
    x = [r["d"] for r in pts]
    series = [{"name": f"{name} P/E", "values": [_r(_n(r["pe"]), 2) for r in pts]},
              {"name": "Five-year median", "values": [_r(med, 2)] * len(pts)}]
    note = (f"NSE's published P/E of the {name} index, the last trading day of each month from {_day(rows[0]['d'][:7])}; latest {now:.2f} on "
            f"{_day(rows[-1]['d'])}, against a five-year median of {med:.2f} (at or above its level on {pct}% of the {len(vals)} trading days). The index holds "
            "the exchange's selection of this group's companies and its P/E is on NSE's own basis, so it differs from the median P/E in the text.")
    c = chart("valuation", "line", f"Valuation against its own five years: {name}", "×", x, series,
              f"NSE index valuation ({name}), via FinLit's data provider", rows[-1]["d"], note, x_head="Month end")
    return c, None


def kpi_pick(ind: Any) -> Optional[Any]:
    """The KPI the trend draws: the first every company must file and that can be compared across companies (a regulator's format, one base for
    all: a bank's gross NPA), else the first comparable one. A KPI each company prints on its own base (NIM, PCR, credit cost) is never put side
    by side (kpireg/registry.Kpi.comparable)."""
    comparable = [k for k in getattr(ind, "kpis", ()) if getattr(k, "comparable", True)]
    return next((k for k in comparable if getattr(k, "required", False)), comparable[0] if comparable else None)


def kpi_chart(table: Optional[Dict[str, Any]], kpi: Any, order: List[str], industry: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Five quarters of one registry KPI for the largest companies (by market value, `order`) with three filed quarters or more, from the KPI
    registry's per-company table (kpireg/service.industry_table: every value the company's own, copied from its filing's page). Each line's newest
    point links to its filing page (`links`, learn/sources)."""
    if not table or kpi is None:
        return None, None
    qs = list(reversed(table.get("quarters") or []))                       # the table is newest first; the chart reads left to right
    if len(qs) < KPI_MIN_QUARTERS:
        return None, None
    rows = {r["symbol"]: r for r in table.get("companies") or []}
    series, links = [], []
    for sym in order:
        r = rows.get(sym)
        if not r:
            continue
        cells = {c["periodEnd"]: c for c in (r.get("kpis") or {}).get(kpi.id, [])}
        vals = [_n((cells.get(q["periodEnd"]) or {}).get("value")) for q in qs]
        if sum(v is not None for v in vals) < KPI_MIN_QUARTERS:
            continue
        series.append({"name": r.get("name") or sym, "values": [_r(v, 2) for v in vals]})
        newest = next((cells[q["periodEnd"]] for q in reversed(qs) if (cells.get(q["periodEnd"]) or {}).get("value") is not None), None)
        src = sources.matched((newest or {}).get("src"), ((newest or {}).get("document") or {}).get("link"))      # the same rule as the reports
        if src:
            links.append({"label": sources.label(src), "href": sources.href(src)})
        if len(series) == KPI_LINES:
            break
    if not series:
        return None, (f"{kpi.name}, five quarters: the largest companies' filings with this figure are not read yet for three quarters or more; "
                      "the KPI table of this report shows each one with its reason.")
    x = [q["quarter"] for q in qs]
    note = (f"{kpi.definition} Each value is the company's own, copied from its filing (never worked out by FinLit); the {len(series)} largest "
            f"{industry} companies by market value with three filed quarters or more. A blank quarter is one whose filing is not read yet.")
    c = chart("kpi", "line", f"{kpi.name}, five quarters", {"cr": "₹ Cr", "%": "%"}.get(kpi.unit, kpi.unit), x, series,
              "Each company's own filings (results, presentations), as FinLit's KPI registry reads them", table.get("asOf"), note)
    c["links"] = links
    return c, None


# ------------------------------------------------------------------------------------------------------------------------- reading the stores
async def _facts(conn, doc_id: str) -> Optional[Dict[str, Any]]:
    from .. import jsonx
    try:
        v = await conn.fetchval("SELECT facts FROM doc_facts WHERE doc_id = $1", doc_id)
    except Exception:
        log.exception("report charts: facts of %s not read", doc_id)
        return None
    return (jsonx.loads(v) if isinstance(v, (str, bytes)) else v) if v is not None else None


async def _names(conn, symbols: List[str]) -> Dict[str, str]:
    if not symbols:
        return {}
    try:
        return {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", symbols)}
    except Exception:
        log.exception("report charts: names not read")
        return {}


async def _index(app, doc_id: str) -> Optional[Dict[str, Any]]:
    """The saved five years of the doc's index valuation, never waiting on the provider (a missing copy is asked for behind the scenes)."""
    if doc_id not in INDEX or app is None:
        return None
    from .. import indices
    code = INDEX[doc_id][0]
    try:
        raw = await indices._cached(app, f"idx:val:{code}", 6 * 3600, lambda: indices._fetch_history(app, code), wait=False)
    except Exception:
        log.exception("report charts: %s valuation not read", code)
        return None
    return indices.shape_history(raw, indices.HISTORY_YEARS) if raw is not None else None


async def _kpi_table(conn, d: Dict[str, Any], order: List[str]) -> Tuple[Optional[Dict[str, Any]], Any, str]:
    """The registry industry of the doc (an industry or basic-industry doc the KPI registry covers), its KPI to draw, and the per-company table
    of the largest companies only (a few rows, never the whole industry). (None, None, "") when the registry does not cover the doc."""
    try:
        from ..kpireg import registry as KR, service as KS
    except Exception:
        return None, None, ""
    found = KR.find(d.get("name") or d.get("industry") or "")
    if not found:
        return None, None, ""
    ind, level, nse = found
    kpi = kpi_pick(ind)
    if kpi is None or not order:
        return None, None, ""
    try:
        table = await KS.industry_table(conn, ind, level, nse, symbols=order)
    except Exception:
        log.exception("report charts: the KPI table of %s not read", d.get("doc_id"))
        return None, kpi, nse
    return table, kpi, nse


async def for_doc(conn, app, d: Dict[str, Any], figs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{"by_section": {section key: [chart, ...]}, "notes": {section key: [why a chart is not drawn, ...]}} for a deep report's Full report;
    empty for any other doc. Never raises: a store that cannot be read leaves its chart out, with its reason."""
    doc_id = d.get("doc_id") or ""
    out: Dict[str, Any] = {"by_section": {}, "notes": {}}
    if doc_id not in pack.deep_ids():
        return out
    industry = d.get("industry") or d.get("name") or ""
    facts = await _facts(conn, doc_id)
    m = (facts or {}).get("measures") or {}
    # "all": every company reports as a lender (first line: interest earned); "some": a mixed group (Financial Services), each company's own
    # first line added; "": revenue from operations
    lender = "all" if (measures.is_lender(industry) or str(m.get("revenue", "")).startswith("interest earned")) else "some" if "lender" in m else ""
    # the margin charts' own basis: a bank or a mixed group as above; a non-bank lender group (Finance and its basic industries) has none drawn
    margin_basis = lender or ("finance" if (d.get("industry") or d.get("name") or "") in FINANCE_INDUSTRIES else "")
    if figs is None:
        figs = await figures.read(conn, doc_id)
    top = [s for s, _ in sorted(((s, _n(c.get("share_of_value_pct")) or -1) for s, c in ((figs or {}).get("companies") or {}).items()),
                                key=lambda t: -t[1])[:TOP_SHARES]]
    async def kpi() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        ktable, k, nse = await _kpi_table(conn, d, top[:2 * KPI_LINES])
        return kpi_chart(ktable, k, top, nse or industry)

    ranked = [s for s, _ in _by_value(figs)[:TOP_RANK]]
    named: Dict[str, str] = {}

    async def names() -> Dict[str, str]:
        if not named:
            syms = sorted(set(top) | set(ranked) | {r["symbol"] for r in _results(facts)[:3 * TOP_RANK]})
            named.update(await _names(conn, syms))
        return named

    async def shares() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return shares_chart(figs, await names())

    async def growth() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return growth_chart(facts, await names(), lender)

    async def company_margins() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return company_margins_chart(facts, await names(), margin_basis)

    async def pe() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return pe_chart(figs, await names())

    async def returns() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return returns_chart(figs, await names())

    async def valuation() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return valuation_chart(doc_id, await _index(app, doc_id))

    async def now(fn, *a):
        return fn(*a)

    # each chart on its own: one whose store cannot be read, or whose builder fails, is left out without taking the others with it
    makers = {"quarters": lambda: now(quarters_chart, facts, lender), "growth": growth, "margins": lambda: now(margins_chart, facts, margin_basis),
              "company_margins": company_margins, "shares": shares, "returns": returns, "valuation": valuation, "pe": pe, "kpi": kpi}
    built: Dict[str, Tuple[Optional[Dict[str, Any]], Optional[str]]] = {}
    for cid, make in makers.items():
        try:
            built[cid] = await make()
        except Exception:       # noqa: BLE001 - the report keeps its other charts
            log.exception("report charts: the %s chart of %s not built", cid, doc_id)
            built[cid] = (None, None)
    for cid, (c, why) in built.items():
        key = SECTION[cid]
        if c:
            out["by_section"].setdefault(key, []).append(c)
        elif why:
            out["notes"].setdefault(key, []).append(why)
    return out


def attach(sections: List[Dict[str, Any]], got: Dict[str, Any]) -> int:
    """Each open section takes its charts and notes; a locked, held-back, unwritten or held section takes none. Returns the charts attached."""
    n = 0
    for s in sections:
        if s.get("locked") or s.get("writing") or s.get("held"):
            continue
        cs = got.get("by_section", {}).get(s.get("key"))
        if cs:
            s["charts"] = cs
            n += len(cs)
        ns = got.get("notes", {}).get(s.get("key"))
        if ns:
            s["chart_notes"] = ns
    return n
