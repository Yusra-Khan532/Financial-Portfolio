"""Task #769 (FinLit AI plan, step D1): your portfolio inside the knowledge. Exposure answers that join what FinLit knows about companies with the
member's own Equity portfolio: "which of my holdings depend on US sales", "how much of my money is in companies whose profit fell".

One tool, `get_my_exposure`, with a lens:
    profit_change, sales_change   each holding's latest quarter (net profit, or revenue) against the same quarter a year earlier, from the
                                  company's quarterly profit and loss FinLit stores (the company page's Financials), else the results page's light
                                  row (`quarter_light`); one source per company, never mixed. Grouped: fell, rose, unchanged, no figure.
    abroad (+ region)             revenue by region and exports as the company disclosed them (`company_exposure`, status verified: the quote was
                                  found on that page of its own report and a reviewer accepted it), then the industry KPIs read from filings
                                  (`company_kpis`, task #763, when that table is there), then the Stress Lab's industry default (labelled as the
                                  FinLit team's judgement for a kind of business, never as the company's figure); else "no figure".
    imported_inputs, foreign_debt, customer_concentration, us_fda, pricing, currency_hedging
                                  the same, for the other disclosed exposure types (Global Desk Part 13a, world/exposure.py).
    mentions (+ query)            which holdings' own filings (results, presentations, call transcripts, annual reports FinLit keeps) mention the
                                  words, with the newest page that does; and FinLit Learn's pieces that name the holdings. A mention is not a figure.

What it is made of, always said: which holdings (open quantity, first in, first out, the Equity portfolio page's own rule via mine._lots and
etfportfolio.book.open_units), the price each is valued at (FinLit's latest stored close and its day), and for each holding the figure, its period
and its source (document, page, date), or plainly that FinLit has no figure for it.

Privacy (CLAUDE.md "Shared caches never mix people"): the member's list is read through the website's own routes AS THE MEMBER (/api/me/state, and
/api/portfolio/overview, which also applies the plan: a plan without the Equity portfolio gets the plan's message); company facts are read from the
store for those symbols only. Nothing here is written to Redis or any shared cache, and the answer is never kept (a get_my_* tool marks the answer
personal: ask/api.py). Describes, never advises: it says where the money is and what the companies reported, never what to do about it.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..normalize.sanity import total_only_of, total_only_text, with_no_sales

log = logging.getLogger("finlit.ask")

SOURCE = "The member's own Equity portfolio on FinLit, joined with what FinLit stores about each company (its results, its disclosed exposures, its filings)"
MAX_HOLDINGS = 500                       # the overview route's own limit
EXCERPT_WORDS = 45
LEARN_SYMBOLS = 5                         # /api/learn/pieces takes up to 5 symbols

# lens -> company_exposure type (world/exposure.py TYPES)
TYPE_OF = {"imported_inputs": "input_import_share", "foreign_debt": "debt_fx", "customer_concentration": "customer_concentration",
           "us_fda": "usfda_sites", "pricing": "pricing_regime", "currency_hedging": "fx_hedge"}
LENSES = {
    "profit_change": "Latest quarter net profit against the same quarter a year earlier",
    "sales_change": "Latest quarter revenue against the same quarter a year earlier",
    "abroad": "Revenue earned abroad (by region, or exports), as each company disclosed it",
    "imported_inputs": "Imported raw materials and inputs priced off imports or crude",
    "foreign_debt": "Borrowings in foreign currency",
    "customer_concentration": "How much revenue comes from the largest customers",
    "us_fda": "Plants that supply the US and their US FDA standing",
    "pricing": "How selling prices are set (regulated, contracted, benchmark-linked)",
    "currency_hedging": "How much of the foreign-currency exposure is hedged",
    "mentions": "Which holdings' own filings mention the words asked",
}
# The regions of the abroad lens: the company_exposure revenue_geo metrics (any slug a report prints), the KPI measures of task #763, in order of
# preference. "us" accepts North America and the Americas too, and each figure says which of them the company printed.
REGIONS: Dict[str, Dict[str, Any]] = {
    "us": {"label": "the US", "geo": ("us", "usa", "united_states", "north_america", "americas"), "kpis": ("geo_north_america",), "exports": False},
    "north_america": {"label": "North America", "geo": ("north_america", "us", "usa", "united_states", "americas"), "kpis": ("geo_north_america",),
                      "exports": False},
    "europe": {"label": "Europe", "geo": ("europe", "europe_incl_uk", "uk", "united_kingdom", "european_union", "eu"), "kpis": ("geo_europe",),
               "exports": False},
    "outside_india": {"label": "outside India", "geo": ("outside_india",), "kpis": (), "exports": True},
    "exports": {"label": "exports", "geo": ("outside_india",), "kpis": (), "exports": True},
}
US_WORDS = ["United States", "USA", "North America", "US market", "US FDA"]
_US = re.compile(r"(?<![A-Za-z])(?:U\.S\.A?\.?|US|USA)(?![A-Za-z])")
MINUS = "−"

STATUS_LABEL = {
    "fell": "lower than a year earlier", "rose": "higher than a year earlier", "unchanged": "the same as a year earlier",
    "disclosed": "the company disclosed a figure", "kpi": "a figure read from the company's filing (industry KPIs)",
    "default": "no company figure; the industry default applies", "mentioned": "its own filings mention it", "not_mentioned": "no kept filing mentions it",
    "no_data": "FinLit has no figure for it",
}


# ------------------------------------------------------------------------------------------------------------------ words and numbers

def quarter_words(end: Optional[dt.date]) -> str:
    """2026-09-30 -> 'Jul–Sep 2026 (Q2 FY27)'."""
    if end is None:
        return ""
    names = {3: "Jan–Mar", 6: "Apr–Jun", 9: "Jul–Sep", 12: "Oct–Dec"}
    m = end.month if end.month in names else (end.month + 2) // 3 * 3
    fy = end.year + (1 if m >= 4 else 0)
    q = {6: 1, 9: 2, 12: 3, 3: 4}[m]
    return f"{names[m]} {end.year} (Q{q} FY{fy % 100:02d})"


def change_text(now: Optional[float], ago: Optional[float], yoy: Optional[float]) -> str:
    """'up 12.4%', 'down 8.0%', 'turned to a loss', 'loss narrowed' ... worked out only from the two stored figures (or the stored growth)."""
    if now is not None and ago is not None:
        if ago > 0 and now >= 0:
            p = (now / ago - 1) * 100
            return "unchanged" if abs(p) < 0.05 else f"{'up' if p > 0 else 'down'} {abs(p):.1f}%"
        if ago > 0 > now:
            return "turned to a loss"
        if ago < 0 <= now:
            return "turned to a profit"
        if ago < 0 and now < 0:
            return "loss narrowed" if now > ago else "loss widened" if now < ago else "unchanged"
        if ago == 0:
            return "from zero a year earlier"
    if yoy is not None:
        return "unchanged" if abs(yoy) < 0.05 else f"{'up' if yoy > 0 else 'down'} {abs(yoy):.1f}%"
    return ""


def direction(now: Optional[float], ago: Optional[float], yoy: Optional[float]) -> str:
    if now is not None and ago is not None:
        return "rose" if now > ago else "fell" if now < ago else "unchanged"
    if yoy is not None:
        return "rose" if yoy >= 0.05 else "fell" if yoy <= -0.05 else "unchanged"
    return "no_data"


def crore(v: Optional[float]) -> str:
    if v is None:
        return ""
    from .mine import _group
    a = abs(v)
    s = (_group(int(round(a))) if a >= 100 else f"{a:,.2f}".rstrip("0").rstrip("."))
    return f"{MINUS if v < 0 else ''}₹{s} crore"


def _d(v: Any) -> Optional[dt.date]:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v or "")
    if re.match(r"^\d{8}(\.0)?$", s):
        s = f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    try:
        return dt.date.fromisoformat(s[:10]) if s else None
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------------------------ the member's book

def book(holdings: Sequence[Dict[str, Any]], closes: Dict[str, Tuple[float, dt.date]]) -> Dict[str, Any]:
    """The Equity portfolio as the exposure answer reads it. Pure: tested.
    held     shares with an open quantity (owned rows, sales matched first in, first out: the page's rule), each with its value at its close
    listOnly names on the list with no quantity saved (never counted as money)
    sold     names whose every share entered was sold
    unvalued held shares with no stored close (counted in the holdings, not in the money)."""
    from .mine import _lots
    from ..etfportfolio.book import open_units
    rows = [h for h in holdings if isinstance(h, dict) and str(h.get("symbol") or "").strip()]
    names = list(dict.fromkeys(str(h["symbol"]).strip().upper() for h in rows))
    units = {s: float(q) for s, q in open_units(_lots(rows, False)).items()}
    owned = {str(h["symbol"]).strip().upper() for h in rows if h.get("owned")}
    held, list_only, sold, unvalued = [], [], [], []
    for s in names:
        q = units.get(s, 0.0)
        if q <= 0:
            (sold if s in owned else list_only).append(s)
            continue
        item: Dict[str, Any] = {"symbol": s, "qty": q}
        if s in closes:
            item.update({"close": closes[s][0], "closeOn": closes[s][1].isoformat(), "value": q * closes[s][0]})
        else:
            unvalued.append(s)
        held.append(item)
    total = sum(x.get("value", 0.0) for x in held)
    for x in held:
        if x.get("value") is not None and total > 0:
            x["pct"] = x["value"] / total * 100
    held.sort(key=lambda x: -(x.get("value") or 0))
    days = sorted({x["closeOn"] for x in held if x.get("closeOn")})
    return {"held": held, "listOnly": list_only, "sold": sold, "unvalued": unvalued, "total": total, "closeDays": days}


def group(bk: Dict[str, Any], facts: Dict[str, Dict[str, Any]], order: Sequence[str]) -> List[Dict[str, Any]]:
    """Holdings grouped by their fact's status, each group with its money and its share of the valued portfolio. Pure: tested."""
    out: Dict[str, Dict[str, Any]] = {}
    for x in bk["held"]:
        f = facts.get(x["symbol"]) or {"status": "no_data"}
        g = out.setdefault(f["status"], {"status": f["status"], "label": STATUS_LABEL.get(f["status"], f["status"]), "count": 0, "value": 0.0,
                                         "notValued": 0, "holdings": []})
        g["count"] += 1
        if x.get("value") is not None:
            g["value"] += x["value"]
        else:
            g["notValued"] += 1
        g["holdings"].append({**{k: x[k] for k in ("symbol", "qty", "close", "closeOn", "value", "pct") if k in x}, **{k: v for k, v in f.items() if k != "status"}})
    for g in out.values():
        g["pctOfValued"] = round(g["value"] / bk["total"] * 100, 1) if bk["total"] > 0 else None
        g["value"] = round(g["value"], 2)
        for h in g["holdings"]:
            if h.get("pct") is not None:
                h["pct"] = round(h["pct"], 1)
            if h.get("value") is not None:
                h["value"] = round(h["value"], 2)
    rank = {k: i for i, k in enumerate(order)}
    return sorted(out.values(), key=lambda g: (rank.get(g["status"], 99), -g["value"]))


def headline(g: Dict[str, Any], bk: Dict[str, Any], what: str) -> str:
    """One describe-only sentence per group, every figure from the group: '₹4,20,000 (38.2% of your valued Equity portfolio) is in 3 of your 10
    holdings whose latest quarter net profit was lower than a year earlier.'"""
    from .mine import inr
    n = len(bk["held"])
    who = f"{g['count']} of your {n} holding{'s' if n != 1 else ''}"
    tail = f" ({g['notValued']} of them with no stored price, so not in the amount)" if g.get("notValued") else ""
    if bk["total"] > 0 and g["value"] > 0:
        return f"{inr(g['value'])} ({g['pctOfValued']:.1f}% of your valued Equity portfolio) is in {who}: {what}, {g['label']}{tail}."
    return f"{who.capitalize()}: {what}, {g['label']}{tail}."


# ------------------------------------------------------------------------------------------------------------------ the company facts

async def closes_of(conn: Any, symbols: Sequence[str]) -> Dict[str, Tuple[float, dt.date]]:
    """FinLit's latest stored close of each share and its day (price_daily), as ask/mine.py values a holding."""
    rows = await conn.fetch(
        "SELECT s.symbol, p.day, p.close FROM unnest($1::text[]) s(symbol) "
        "JOIN LATERAL (SELECT day, close FROM price_daily WHERE symbol = s.symbol AND close > 0 ORDER BY day DESC LIMIT 1) p ON true", list(symbols))
    return {r["symbol"]: (float(r["close"]), r["day"]) for r in rows}


def from_quarterly(qpl: Dict[str, Any], row: str) -> Optional[Dict[str, Any]]:
    """The newest quarter of a stored quarterly profit and loss and the same quarter a year earlier (four columns back, and its end a year before
    within 20 days, else no comparison). Pure: tested."""
    ends = [_d(e) for e in (qpl or {}).get("periodEnds") or []]
    vals = ((qpl or {}).get("rows") or {}).get(row)
    if not ends or not isinstance(vals, list):
        return None
    i = len(ends) - 1
    while i >= 0 and (i >= len(vals) or not isinstance(vals[i], (int, float)) or ends[i] is None):
        i -= 1
    if i < 0:
        return None
    periods = qpl.get("periods") or []
    out: Dict[str, Any] = {"end": ends[i], "now": float(vals[i]), "period": periods[i] if i < len(periods) else None}
    j = i - 4
    if j >= 0 and j < len(vals) and isinstance(vals[j], (int, float)) and ends[j] is not None and abs((ends[i] - ends[j]).days - 365) <= 20:
        out.update({"ago": float(vals[j]), "agoEnd": ends[j]})
    return out


async def quarter_facts(conn: Any, symbols: Sequence[str], row: str) -> Dict[str, Dict[str, Any]]:
    """{symbol: fact} for profit_change (row net_profit) or sales_change (row revenue). The stored report's quarterly P&L (consolidated first, as
    the company page), else the newest filled light row of the results page; the newer quarter wins, and one company's figures are never mixed."""
    syms = list(symbols)
    rep = await conn.fetch(
        "SELECT DISTINCT ON (symbol) symbol, statement, generated_at, body::jsonb #> '{quarterly,pl}' AS qpl, body::jsonb ->> 'unit' AS unit "
        "FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC", syms)
    col, yoy_col = ("net_profit", "profit_yoy") if row == "net_profit" else ("revenue", "sales_yoy")
    light = await conn.fetch(
        f"SELECT DISTINCT ON (symbol) symbol, statement, period_end, {col} AS now, {yoy_col} AS yoy, checked_at FROM quarter_light "   # nosec B608 - two fixed column names
        "WHERE filled AND period_end IS NOT NULL AND symbol = ANY($1::text[]) ORDER BY symbol, period_end DESC", syms)
    from .. import jsonx
    what = "net profit" if row == "net_profit" else "revenue"
    out: Dict[str, Dict[str, Any]] = {}
    unknown: Dict[str, Dict[str, Any]] = {}
    for r in rep:
        qpl = r["qpl"]
        if isinstance(qpl, str):
            try:
                qpl = jsonx.loads(qpl)
            except ValueError:
                qpl = None
        qpl = with_no_sales(qpl or {})
        only = total_only_of(qpl).get(str((qpl.get("periods") or [None])[-1])) if row == "revenue" else None
        if only:     # task #944: the newest quarter has a total income and no known revenue: said so, never an older quarter in its place
            unknown[r["symbol"]] = only
            continue
        got = from_quarterly(qpl, row)
        if not got:
            continue
        unit = (r["unit"] or "Cr").strip()
        out[r["symbol"]] = {"end": got["end"], "now": got["now"], "ago": got.get("ago"), "agoEnd": got.get("agoEnd"), "yoy": None,
                            "basis": r["statement"], "unitOk": unit.lower() in ("cr", "crore", "₹ cr", "rs cr"),
                            "source": f"FinLit's stored quarterly results (the company page's Financials, {r['statement']})",
                            "updated": r["generated_at"].date().isoformat() if r["generated_at"] else None}
    for r in light:
        s, end = r["symbol"], r["period_end"]
        have = out.get(s) or ({"end": _d(unknown[s].get("periodEnd")) or end} if s in unknown else None)
        if r["now"] is None or (have is not None and have["end"] >= end):
            continue
        out[s] = {"end": end, "now": float(r["now"]), "ago": None, "agoEnd": None, "yoy": None if r["yoy"] is None else float(r["yoy"]),
                  "basis": r["statement"], "unitOk": True, "source": f"FinLit's results page (the quarter's results, {r['statement']})",
                  "updated": r["checked_at"].date().isoformat() if r["checked_at"] else None}
    facts: Dict[str, Dict[str, Any]] = {}
    for s in syms:
        f = out.get(s)
        if f is None and s in unknown:
            facts[s] = {"status": "no_data", "why": f"{unknown[s].get('period')}: {total_only_text(unknown[s])}."}
            continue
        if f is None:
            facts[s] = {"status": "no_data", "why": f"FinLit stores no quarterly {what} for this company yet."}
            continue
        st = direction(f["now"], f["ago"], f["yoy"])
        q = quarter_words(f["end"])
        fact = {"status": st, "quarter": q, "quarterEnd": f["end"].isoformat(), "basis": f["basis"], "source": f["source"], "updated": f["updated"]}
        if f["unitOk"]:
            fact["latest"] = crore(f["now"])
            if f["ago"] is not None:
                fact["yearEarlier"] = crore(f["ago"])
        if f["agoEnd"] is not None:
            fact["yearEarlierQuarter"] = quarter_words(f["agoEnd"])
        change = change_text(f["now"], f["ago"], f["yoy"])
        if change:
            fact["change"] = change
        if st == "no_data":
            fact["why"] = f"FinLit holds {q} but not the same quarter a year earlier, so no comparison is made."
        facts[s] = fact
    return facts


async def _kpis(conn: Any, symbols: Sequence[str], measures: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    """The newest filing KPI of each company among the measures (task #763's company_kpis), when that table is there; else {}."""
    if not measures or not await conn.fetchval("SELECT to_regclass('company_kpis') IS NOT NULL"):
        return {}
    rows = await conn.fetch(
        "SELECT DISTINCT ON (k.symbol) k.symbol, k.measure, k.period, k.value_std, k.unit_std, k.link, k.kind, k.filed, k.page, k.quote, d.title "
        "FROM company_kpis k LEFT JOIN document_pages d ON d.link = k.link "
        "WHERE k.symbol = ANY($1::text[]) AND k.measure = ANY($2::text[]) AND k.source = 'filing' AND k.unit_std = '%' "
        "ORDER BY k.symbol, k.period_end DESC, array_position($2::text[], k.measure)", list(symbols), list(measures))
    return {r["symbol"]: dict(r) for r in rows}


async def exposure_facts(conn: Any, symbols: Sequence[str], lens: str, region: str = "outside_india") -> Dict[str, Dict[str, Any]]:
    """{symbol: fact} for the disclosed-exposure lenses: the company's verified figure, else a filing KPI (abroad only), else the industry default
    (labelled), else no figure. Every figure with its year, report, page and quote, or its default level."""
    from ..world import exposure as X
    syms = list(symbols)
    if lens == "abroad":
        reg = REGIONS.get(region) or REGIONS["outside_india"]
        keys = [("revenue_geo", m) for m in reg["geo"]] + ([("export_share", "export_revenue")] if reg["exports"] else [])
        default_keys = [("export_share", "export_revenue")]
    else:
        t = TYPE_OF[lens]
        keys = [(t, m) for m in X.TYPES[t]["metrics"]]
        default_keys = keys
    types = sorted({k[0] for k in keys})
    rows = [dict(r) for r in await conn.fetch(
        "SELECT * FROM company_exposure WHERE symbol = ANY($1::text[]) AND status = 'verified' AND type = ANY($2::text[]) "
        "ORDER BY symbol, fy DESC, verified_at DESC", syms, types)]
    rank = {k: i for i, k in enumerate(keys)}
    kpis = await _kpis(conn, syms, (REGIONS.get(region) or {}).get("kpis", ()) if lens == "abroad" else ())
    defaults = [dict(r) for r in await conn.fetch("SELECT * FROM company_exposure WHERE status = 'default'")]
    cls = {r["symbol"]: dict(r) for r in await conn.fetch(
        "SELECT symbol, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", syms)}
    excluded = X.excluded_names()
    facts: Dict[str, Dict[str, Any]] = {}
    for s in syms:
        mine = [r for r in rows if r["symbol"] == s and (r["type"], r["metric"]) in rank]
        if mine:
            newest = max(r["fy"] for r in mine)
            year = sorted((r for r in mine if r["fy"] == newest), key=lambda r: rank[(r["type"], r["metric"])])
            facts[s] = {"status": "disclosed", "figures": [{"what": X.metric_label(r["type"], r["metric"]),
                                                            "value": X.value_text(X._num(r["value"]), r["unit"], r["value_text"]),
                                                            "year": X.fy_label(r["fy"]),
                                                            "source": {"document": r["source_title"] or "the company's report", "page": r["page"],
                                                                       "link": r["source_doc_url"], "quote": (r["cited_text"] or "")[:300]}}
                                                           for r in year[:3]],
                        "basis": "Disclosed by the company; the quoted text was found on that page of its report and a FinLit reviewer accepted it."}
            continue
        k = kpis.get(s)
        if k is not None:
            facts[s] = {"status": "kpi", "figures": [{"what": "Revenue share: North America" if k["measure"] == "geo_north_america" else "Revenue share: Europe",
                                                      "value": f"{k['value_std']:.1f}%".replace(".0%", "%"), "period": k["period"],
                                                      "source": {"document": k["title"] or k["kind"], "page": k["page"], "link": k["link"],
                                                                 "filed": k["filed"].isoformat() if k["filed"] else None, "quote": (k["quote"] or "")[:300]}}],
                        "basis": "Read from the company's filing by FinLit's industry KPI reader and checked on its page (task #763)."}
            continue
        c = cls.get(s) or {}
        chosen, ex = X.resolve_defaults(defaults, sector=c.get("sector") or "", industry=c.get("industry") or "", basic=c.get("basic_industry") or "",
                                        excluded=excluded)
        ds = [chosen[k] for k in default_keys if k in chosen]
        if ds and not ex:
            facts[s] = {"status": "default", "figures": [{"what": X.metric_label(d["type"], d["metric"]),
                                                          "value": X.value_text(X._num(d["value"]), d["unit"]),
                                                          "level": X.LEVEL_LABEL.get(d["level"], d["level"]), "levelName": d["level_name"] or "all companies"}
                                                         for d in ds[:2]],
                        "basis": X.DEFAULT_LINE}
            continue
        facts[s] = {"status": "no_data", "why": (X.EXCLUDED_LINE if ex else "FinLit holds no disclosed figure for this company on this, and no industry default applies.")}
    return facts


def mention_query(text: str) -> List[str]:
    """The alternatives searched: 'US sales OR exports' -> ['US sales', 'exports']; a standalone US (a stop word to the search) becomes its
    spelled-out forms. Pure: tested."""
    parts = [p.strip() for p in re.split(r"\s+(?:OR|or)\s+|\|", text or "") if p.strip()]
    out: List[str] = []
    for p in parts[:6]:
        if _US.search(p):
            rest = _US.sub(" ", p).strip()
            for w in US_WORDS:
                out.append(f"{w} {rest}".strip() if rest and len(rest.split()) <= 2 and not re.fullmatch(r"(?i)sales?|revenues?|market", rest) else w)
        else:
            out.append(p)
    return list(dict.fromkeys(out))[:10]


async def mention_facts(conn: Any, symbols: Sequence[str], query: str) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """{symbol: fact}: whether the company's own kept filings mention the words (any of the alternatives, each as a phrase), how many pages in
    how many documents, and the newest such page with a short excerpt."""
    alts = mention_query(query)
    parts = [r["q"] for r in await conn.fetch(
        "SELECT phraseto_tsquery('english', x)::text AS q FROM unnest($1::text[]) x", alts) if r["q"]]
    if not parts:
        return {s: {"status": "no_data", "why": "The words asked are too common to search for."} for s in symbols}, alts
    tsq = " | ".join(f"({p})" for p in parts)
    rows = await conn.fetch(
        "WITH q AS (SELECT to_tsquery('english', $2) AS q), hit AS ("
        "  SELECT p.symbol, p.link, p.kind, p.filed, p.page, p.text FROM doc_passages p, q WHERE p.symbol = ANY($1::text[]) AND p.tsv @@ q.q) "
        "SELECT h.symbol, count(DISTINCT (h.link, h.page)) AS pages, count(DISTINCT h.link) AS docs, "
        "  (SELECT row_to_json(n) FROM (SELECT x.link, x.kind, x.filed, x.page, d.title, "
        "     ts_headline('english', x.text, (SELECT q FROM q), 'MaxWords=" + str(EXCERPT_WORDS) + ", MinWords=15, StartSel=\"\", StopSel=\"\"') AS excerpt "   # nosec B608 - a constant
        "     FROM hit x LEFT JOIN document_pages d ON d.link = x.link WHERE x.symbol = h.symbol ORDER BY x.filed DESC NULLS LAST, x.page LIMIT 1) n) AS newest "
        "FROM hit h GROUP BY h.symbol", list(symbols), tsq)
    from .. import jsonx
    facts: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        n = r["newest"]
        n = jsonx.loads(n) if isinstance(n, str) else (n or {})
        facts[r["symbol"]] = {"status": "mentioned", "pages": r["pages"], "documents": r["docs"],
                              "newest": {"document": n.get("title") or n.get("kind"), "kind": n.get("kind"), "filed": n.get("filed"), "page": n.get("page"),
                                         "link": n.get("link"), "excerpt": " ".join(str(n.get("excerpt") or "").split())}}
    kept = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM doc_passages WHERE symbol = ANY($1::text[])", list(symbols))}
    for s in symbols:
        if s not in facts:
            facts[s] = ({"status": "not_mentioned", "why": "None of the company's filings FinLit keeps mentions these words."} if s in kept else
                        {"status": "no_data", "why": "FinLit keeps no searchable filing of this company yet."})
    return facts, alts


# ------------------------------------------------------------------------------------------------------------------ the tool

ORDERS = {"profit_change": ("fell", "rose", "unchanged", "no_data"), "sales_change": ("fell", "rose", "unchanged", "no_data"),
          "mentions": ("mentioned", "not_mentioned", "no_data")}
DEFAULT_ORDER = ("disclosed", "kpi", "default", "no_data")


async def get_my_exposure(gw: Any, a: Dict[str, Any]) -> Any:
    from ..mcp.tools import Out
    from . import docstore
    from .mine import _json, inr
    lens = a.get("lens") or "profit_change"
    region = a.get("region") or ("us" if lens == "abroad" else "")
    query = str(a.get("query") or "").strip()
    routes = ["/api/me/state", "/api/portfolio/overview"]
    state = await gw.json("/api/me/state", subject="Your saved lists")
    portfolio = _json((state or {}).get("portfolio"), {}) or {}
    rows = portfolio.get("holdings") if isinstance(portfolio, dict) and isinstance(portfolio.get("holdings"), list) else []
    names = list(dict.fromkeys(str(h.get("symbol") or "").strip().upper() for h in rows if isinstance(h, dict) and h.get("symbol")))[:MAX_HOLDINGS]
    if not names:
        return Out({"lens": lens, "holdings": 0}, source=SOURCE, routes=routes[:1],
                   notes=["The member has no shares in their Equity portfolio on FinLit yet (Workspace > Equity portfolio), so there is nothing to join."])
    ov = await gw.json("/api/portfolio/overview", method="POST", body={"symbols": names}, subject="Your Equity portfolio")   # the plan's gate, and the names
    info = {r.get("symbol"): r for r in (ov or {}).get("holdings") or [] if isinstance(r, dict)}
    store = docstore.store_of(gw)
    if store is None:
        return Out({"lens": lens}, source=SOURCE, routes=routes, notes=["FinLit's company data could not be read just now."])
    if lens == "mentions" and len(query) < 2:
        return Out({"lens": lens}, source=SOURCE, routes=routes,
                   notes=["Say what to look for in the query (the words a filing would use, for example 'United States', 'tariff', 'crude oil')."])
    async with store.pool.acquire() as conn:
        closes = await closes_of(conn, names)
        bk = book(rows, closes)
        held = [x["symbol"] for x in bk["held"]]
        alts: List[str] = []
        if not held:
            facts: Dict[str, Dict[str, Any]] = {}
        elif lens in ("profit_change", "sales_change"):
            facts = await quarter_facts(conn, held, "net_profit" if lens == "profit_change" else "revenue")
        elif lens == "mentions":
            facts, alts = await mention_facts(conn, held, query)
        else:
            facts = await exposure_facts(conn, held, lens, region or "outside_india")
    for x in bk["held"]:
        nm = (info.get(x["symbol"]) or {}).get("name")
        if nm:
            facts.setdefault(x["symbol"], {"status": "no_data"})["name"] = nm
    if not held:
        why = ("every share entered has been sold" if bk["sold"] and not bk["listOnly"] else "no quantity is saved for any share")
        return Out({"lens": lens, "holdings": 0, "listOnly": bk["listOnly"], "sold": bk["sold"]}, source=SOURCE, routes=routes,
                   notes=[f"The Equity portfolio lists {len(names)} name(s) but {why}, so no money is counted and nothing is joined."])
    order = ORDERS.get(lens, DEFAULT_ORDER)
    groups = group(bk, facts, order)
    what = {"profit_change": "latest quarter net profit", "sales_change": "latest quarter revenue",
            "abroad": f"revenue from {(REGIONS.get(region) or REGIONS['outside_india'])['label']}", "mentions": f"'{query}' in their filings"}.get(
        lens, LENSES[lens].lower())
    for g in groups:
        g["headline"] = headline(g, bk, what)
    learn: List[Dict[str, Any]] = []
    if lens == "mentions":
        try:
            lr = await gw.json("/api/learn/pieces", {"q": query, "symbols": ",".join(held[:LEARN_SYMBOLS]), "limit": 6}, subject="FinLit Learn")
            hs = set(held)
            learn = [{"cite": p.get("cite"), "link": p.get("link"), "names": sorted(set(p.get("symbols") or []) & hs), "text": p.get("text")}
                     for p in (lr or {}).get("pieces") or [] if set(p.get("symbols") or []) & hs][:4]
            if learn:
                routes.append("/api/learn/pieces")
        except Exception:     # Learn is context; the filings answer stands without it
            log.info("myexposure: the Learn pieces could not be read", exc_info=True)
    days = bk["closeDays"]
    valued_at = (f"each share at FinLit's latest stored close ({_day_words(days[-1])})" if len(days) == 1 else
                 f"each share at FinLit's latest stored close (between {_day_words(days[0])} and {_day_words(days[-1])})" if days else "no stored price")
    portfolio_out = {"holdings": len(bk["held"]), "valued": len(bk["held"]) - len(bk["unvalued"]), "value": inr(bk["total"]) if bk["total"] else None,
                     "valuedAt": valued_at, "noPrice": bk["unvalued"], "listOnlyNoQuantity": bk["listOnly"], "allSold": bk["sold"]}
    data = {"lens": lens, "lensLabel": LENSES[lens], **({"region": (REGIONS.get(region) or {}).get("label", region)} if lens == "abroad" else {}),
            **({"query": query, "searchedFor": alts} if lens == "mentions" else {}),
            "portfolio": portfolio_out, "lines": [g["headline"] for g in groups], "groups": groups, **({"learn": learn} if learn else {})}
    notes = ["Every figure here is the member's own (their Equity portfolio) or the company's (with its period and source). Quote the lines as "
             "given; for each holding say what the figure is made of (the quarter, or the report and page, or that it is an industry default), and "
             "say plainly which holdings FinLit has no figure for. Describe only: never say to buy, sell, add, trim, reduce, rebalance, keep, or "
             "that a share of the portfolio is too much or too little.",
             "Only the shares in the Equity portfolio with a quantity are counted, each at FinLit's latest stored close; mutual funds and ETFs are "
             "not looked through here (get_my_funds reads them), and names with no quantity saved are listed apart, never counted as money."]
    if lens in ("profit_change", "sales_change"):
        qs = sorted({h.get("quarter") for g in groups for h in g["holdings"] if h.get("quarter")})
        if len(qs) > 1:
            notes.append("The holdings' latest quarters differ (" + ", ".join(qs) + "): each company is compared on its own latest quarter; say so.")
    elif lens == "mentions":
        notes.append("A mention in a filing is not a figure: it says the company wrote about it, not how much of its business depends on it. For "
                     "figures use lens 'abroad' (or another exposure lens). Cite each page as [<document>, <filed date>, p.<page>].")
    else:
        notes.append("'disclosed' figures are the company's own, from its report and page; 'kpi' figures were read from its filing and checked "
                     "on the page; 'default' is the FinLit team's judgement for a kind of business, never the company's figure: always say which.")
    if lens == "abroad" and region in ("us", ""):
        notes.append("Companies print regions differently: a figure for North America or the Americas is not the US alone; say the region "
                     "each figure is for, as its 'what' gives it.")
    return Out(data, source=SOURCE, routes=routes, notes=notes)


def _day_words(iso: str) -> str:
    from .mine import day
    return day(iso)


def tool() -> Any:
    from ..mcp.tools import Tool
    return Tool("get_my_exposure", "My portfolio exposure",
                "Joins this member's own Equity portfolio with what FinLit knows about each company, and says how much of their money sits where: "
                "lens profit_change ('how much of my money is in companies whose profit fell': each holding's latest quarter net profit against "
                "the same quarter a year earlier), sales_change (revenue), abroad with region us, north_america, europe, outside_india or exports "
                "('which of my holdings depend on US sales': revenue by region as each company disclosed it, with report and page), "
                "imported_inputs, foreign_debt, customer_concentration, us_fda, pricing, currency_hedging (the other disclosed exposures), and "
                "mentions with a query (which holdings' own filings mention the words, with the newest page). Each group comes with its rupee "
                "amount and share of the valued portfolio, and each holding with its figure, period and source, or that FinLit has no figure. "
                "Use it for any question that joins 'my holdings' or 'my money' with results, regions, exports, imports, debt, customers or a theme.",
                {"lens": {"type": "string", "enum": list(LENSES), "description": "What to join the holdings with"},
                 "region": {"type": "string", "enum": list(REGIONS), "description": "For lens abroad: which region (us also takes North America "
                            "and the Americas, each figure saying which)"},
                 "query": {"type": "string", "maxLength": 120, "description": "For lens mentions: the words a filing would use; alternatives "
                           "separated by OR (for example 'tariff OR anti-dumping')"}},
                get_my_exposure, ["lens"])
