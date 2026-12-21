"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step a): the charts of a deep report, drawn from the figures FinLit already keeps for it.

Every chart is built here, by code, from three stores that exist already; nothing is estimated and nothing comes from another site:
  - `doc_facts` (learn/nightfacts.py, every night): the five quarters of the largest companies' results and the quarter's sums. Gives
    "Five quarters of revenue and profit" and, where the industry's operating margin is measured against revenue, "Five quarters of margins";
  - `doc_figures` (learn/figures.py, every night): each company's market value and its share of the group's value. Gives
    "Share of the industry's market value";
  - the saved daily valuation of the NSE index that covers the same companies (finlit/indices.py, NSE's published P/E via the data provider, kept
    six hours). Gives "Valuation against its own five years". Only a doc with an index of its own companies has it (INDEX below); a doc
    without one has no such chart, never a stand-in index;
  - the Industry KPI registry's per-company table (kpireg/service.industry_table, A13: every value the company's own, copied from its filing's
    page). Gives the KPI trend (a bank's gross NPA, five quarters, the largest companies), each line's newest point linked to its filing page.

A chart is a plain dict the page draws (frontend learn/ReportCharts.tsx, the FinLit AI chart component for bars and lines): its title, unit,
periods, series, the data table it is drawn from (the same numbers), its source and the date of its figures. A chart missing what it needs is
not drawn: `notes` says why, so a blank always has its reason. Charts go on the Full report's own sections (SECTION), only to a reader the
section is open to; a locked section never carries one (api.doc_payload). Describes, never advises.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from . import figures, measures, pack, sources

log = logging.getLogger(__name__)

# where each chart sits: the section of the Full report that discusses its figures (every deep report has these 17 keys)
SECTION = {"quarters": "quarter", "margins": "profit", "shares": "peer", "valuation": "val", "kpi": "bs"}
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


def margins_chart(facts: Optional[Dict[str, Any]], lender: str = "") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Five quarters of the group's operating and net margins (sums over the same companies, each quarter), where the operating margin is a share
    of revenue. A lender's operating margin is a share of total income, which the nightly results do not hold per quarter: no chart, said so."""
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
    if figs is None:
        figs = await figures.read(conn, doc_id)
    top = [s for s, _ in sorted(((s, _n(c.get("share_of_value_pct")) or -1) for s, c in ((figs or {}).get("companies") or {}).items()),
                                key=lambda t: -t[1])[:TOP_SHARES]]
    async def kpi() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        ktable, k, nse = await _kpi_table(conn, d, top[:2 * KPI_LINES])
        return kpi_chart(ktable, k, top, nse or industry)

    async def shares() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return shares_chart(figs, await _names(conn, top))

    async def valuation() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        return valuation_chart(doc_id, await _index(app, doc_id))

    async def now(fn, *a):
        return fn(*a)

    # each chart on its own: one whose store cannot be read, or whose builder fails, is left out without taking the others with it
    makers = {"quarters": lambda: now(quarters_chart, facts, lender), "margins": lambda: now(margins_chart, facts, lender),
              "shares": shares, "valuation": valuation, "kpi": kpi}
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
