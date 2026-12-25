"""Task #764 (FinLit AI plan, step A5): the market figures of a deep report (prices, P/E, returns and values) come from FinLit's nightly data,
so its text changes only when results or official data change.

A deep report (data/deep/<doc_id>.json, task #754) is written from a fact file. The figures that move with the share price (a company's market
value and its share of the group, P/E, P/B, dividend yield, its 1-year, 3-month and 6-month returns and how far it is below its 52-week high,
and the group's sums, medians and counts of those) are marked in its HTML as live figures:

    <span class="lv" data-lv="c:HDFCBANK:pe:1">16.8</span>       a company's figure: symbol, field, format
    <span class="lv" data-lv="a:median_pe:1">9.2</span>          the group's figure (the fact file's aggregate)
    <span class="lv" data-lv="w:c:HDFCBANK:return_1y:rose/fell">fell</span>   a word that follows a figure's sign
    <span class="lv" data-lv="d">17 Dec 2026</span>              the date the figures are of

The text inside each mark is the figure as written (the fact file's value, on the day the report was written). Format: the decimals, then `g` for
Indian grouping (13,48,510) and `s` for a written sign (+9.4 / −10.8); a figure without `s` is written without its sign (the words around it say
which way).

How it flows (one data date for the page, the crawler HTML and FinLit AI, as the Quick view's live blocks):
  - the nightly `learn-docs` run (loader.sync) works out each deep report's figures from the stored scores (`compute`, the same formulas as
    scripts/deep_report_facts.py: the screener's own row per company) and keeps them in `doc_figures`, one row per doc;
  - the stored sections (doc_section) keep the marks with the written figures, so a price move never makes a new section version;
  - every reader fills the marks from that one row (`fill`): the page and the crawler HTML (api.stored_doc) and FinLit AI's chunks and pieces
    (written by the same nightly run with the same row). A figure the row does not hold (a company no longer listed, no figure that night) keeps
    its written value and says so in its title ("As written on 17 Dec 2026"); with no row at all every mark keeps its written value and the date
    mark its written date, so the text is always one consistent day.
"""
from __future__ import annotations

import html
import logging
import re
import statistics
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import jsonx
from ..normalize.common import consecutive_quarters
from ..normalize.duplicates import guard_quarterly_pl
from . import groups, measures
from ..screener import trading

log = logging.getLogger(__name__)

# a company's figures that move with its share price (the fact file's names)
COMPANY = ("market_cap", "share_of_value_pct", "pe", "pe_ttm", "pb", "dividend_yield", "return_1y", "ret_3m", "ret_6m", "pct_from_high")
# the group's figures that move with prices (the fact file's aggregate names, plus two counts about book value)
GROUP = ("companies", "companies_100cr_plus", "total_value_cr", "top5_share_pct", "top10_share_pct", "median_pe", "median_pb", "median_dividend_yield",
         "median_return_1y", "rose_1y", "fell_1y", "with_return_1y", "with_pe", "with_pb", "below_book", "median_pe_ttm", "with_pe_ttm",
         "total_value_cr_gross")
BIG_CR = 100            # the medians and rose/fell counts cover companies worth ₹100 Cr or more (deep_report_facts.py)
SOURCE = "FinLit data (the screener's figures, from NSE closing prices and filings)"

MARK = re.compile(r'<span class="lv" data-lv="([^"]+)">([^<]*)</span>')
KEY_OK = re.compile(r"^[A-Za-z0-9_.:&/\-]+$")


# ------------------------------------------------------------------------------------------------------------------------------ the figures
def _num(v: Any) -> Optional[float]:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _med(xs: Iterable[Optional[float]]) -> Optional[float]:
    v = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(v), 1) if v else None


def pe_ttm(r: Dict[str, Any]) -> Optional[float]:
    """Task #766 (point 4): the P/E a deep report quotes, one basis for every company: market value ÷ the last four quarters' profit attributable to
    shareholders (`ttm_net_profit`, ₹ Cr). None for a loss or without four quarters (the stored P/E, `pe`, may be the data provider's own, on its
    own date: task #770)."""
    mc, np_ = _num(r.get("market_cap")), _num(r.get("ttm_net_profit"))
    return round(mc / np_, 2) if mc and np_ and np_ > 0 else None


def group_of(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The group's figures from its companies' rows (market_cap in ₹ crore), the formulas of scripts/deep_report_facts.py.

    Task #766 (point 6): the sums (total value, top-5 and top-10 shares) leave out a company whose value is already inside another's
    (learn/measures.OVERLAP: Grasim Industries holds UltraTech Cement); `total_value_cr_gross` is the plain sum, named so. Counts and medians keep
    every company."""
    rows = sorted(measures.once(rows), key=lambda r: -(_num(r.get("market_cap")) or 0))      # task #776: a company listed twice counts once
    summed = measures.counted(rows)
    total = sum(_num(r.get("market_cap")) or 0 for r in summed)
    big = [r for r in rows if (_num(r.get("market_cap")) or 0) >= BIG_CR]
    out: Dict[str, Any] = {
        "companies": len(rows), "companies_100cr_plus": len(big), "total_value_cr": round(total),
        "total_value_cr_gross": round(sum(_num(r.get("market_cap")) or 0 for r in rows)),
        "left_out": [e["leave_out"] for e in measures.left_out(r.get("symbol") for r in rows)],
        "top5_share_pct": round(100 * sum(_num(r.get("market_cap")) or 0 for r in summed[:5]) / total, 1) if total else None,
        "top10_share_pct": round(100 * sum(_num(r.get("market_cap")) or 0 for r in summed[:10]) / total, 1) if total else None}
    for k in ("pe", "pb", "return_1y", "dividend_yield"):
        out[f"median_{k}"] = _med(_num(r.get(k)) for r in big)
    r1 = [_num(r.get("return_1y")) for r in big if _num(r.get("return_1y")) is not None]
    out["rose_1y"], out["fell_1y"], out["with_return_1y"] = sum(1 for x in r1 if x > 0), sum(1 for x in r1 if x <= 0), len(r1)
    out["with_pe"] = sum(1 for r in big if _num(r.get("pe")) is not None)
    ttm = [pe_ttm(r) for r in big]
    out["median_pe_ttm"], out["with_pe_ttm"] = _med(ttm), sum(1 for x in ttm if x is not None)
    pbs = [_num(r.get("pb")) for r in rows if _num(r.get("pb")) is not None]
    out["with_pb"], out["below_book"] = len(pbs), sum(1 for x in pbs if x < 1)
    return out


def companies_of(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Each company's price-moved figures by symbol, with its share of the group's value (None for a company an overlap leaves out of the sums)."""
    summed = measures.counted(measures.once(rows))
    inside = {r.get("symbol") for r in summed}
    total = sum(_num(r.get("market_cap")) or 0 for r in summed)
    out = {}
    for r in rows:
        c = {k: _num(r.get(k)) for k in COMPANY if k not in ("share_of_value_pct", "pe_ttm")}
        c["pe_ttm"] = pe_ttm(r)
        c["share_of_value_pct"] = (round(100 * (c["market_cap"] or 0) / total, 1)
                                   if total and c["market_cap"] is not None and r.get("symbol") in inside else None)
        out[r["symbol"]] = c
    return out


# the screener's own row per company (store.screener_rows: consolidated first, the newest score; a missing market value takes the nightly
# listing's), for every scored company NSE classifies in the doc's group (task #776: macro sector, sector, industry or basic industry,
# learn/groups.py): the rows /api/screener/universe gives deep_report_facts.py
ROWS_SQL = """
SELECT k.symbol, k.isin, COALESCE(NULLIF(s.market_cap, 0), NULLIF(l.market_cap, 0))::float8 AS market_cap, s.pe::float8 AS pe, s.pb::float8 AS pb,
       s.dividend_yield::float8 AS dividend_yield, s.return_1y::float8 AS return_1y,
       NULLIF(s.metrics ->> 'ret_3m', '')::float8 AS ret_3m, NULLIF(s.metrics ->> 'ret_6m', '')::float8 AS ret_6m,
       NULLIF(s.metrics ->> 'pct_from_high', '')::float8 AS pct_from_high, s.updated_at,
       COALESCE(NULLIF(s.metrics ->> 'ttm_net_profit_continuing', ''), NULLIF(s.metrics ->> 'ttm_net_profit', ''))::float8 AS ttm_scored
FROM company_classification k
JOIN LATERAL (SELECT market_cap, pe, pb, dividend_yield, return_1y, metrics, updated_at FROM scores
              WHERE symbol = k.symbol AND model = 'v1' ORDER BY (statement = 'consolidated') DESC, updated_at DESC LIMIT 1) s ON true
LEFT JOIN listing_quotes l ON l.symbol = k.symbol AND l.market_cap > 0
WHERE {where}
  AND NOT EXISTS (SELECT 1 FROM listing_seen n WHERE n.symbol = k.symbol AND n.missing_since <= current_date - $1::int)
"""     # task #789: a listing that no longer trades is not a company of the group; $1 is trading.GRACE_DAYS (screener/trading.py)


# Task #766 (point 4): the last four quarters' profit attributable to shareholders, from the stored financials (task #770: from continuing
# operations when a quarter's discontinued profit is material, the site's rule for every ratio that judges the business, normalize/statements
# with_continuing; Hindustan Unilever's Oct-Dec 2025 gain of Rs 4,485 Cr made its P/E 33.5 instead of 47.7) (the section
# /api/stocks/<symbol>/financials serves, consolidated first: the one deep_report_facts.py reads)
# task #907: the whole quarterly table is read, so a quarter copying an earlier one's figures is blanked first (normalize/duplicates.py) and no
# four-quarter profit is added up across it
TTM_SQL = """
SELECT DISTINCT ON (symbol) symbol,
       COALESCE(body::jsonb #> '{quarterly,pl,rows,net_profit_continuing}', body::jsonb #> '{quarterly,pl,rows,net_profit}') AS net_profit,
       (body::jsonb #> '{quarterly,pl,periodEnds}') AS ends, (body::jsonb #> '{quarterly,pl}') AS q
FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[])
ORDER BY symbol, (statement = 'consolidated') DESC
"""


def ttm_stored(q: Any, net_profit: Any = None, ends: Any = None) -> Optional[float]:
    """The last four quarters' profit of a stored quarterly table (TTM_SQL's q), with copied quarters blanked first (task #907); without the table,
    from the profit row and the ends alone, as before."""
    table = jsonx.loads(q) if isinstance(q, (str, bytes)) else q
    if not isinstance(table, dict):
        return ttm_of(net_profit, ends) if net_profit is not None else None
    table = guard_quarterly_pl(table)
    return ttm_rows(table.get("rows") or {}, table.get("periodEnds"))


def ttm_rows(rows: Dict[str, Any], ends: Any = None) -> Optional[float]:
    """The last four quarters' profit of a results table's rows: continuing operations where the table carries them (task #770), and only
    when the four quarters follow one another (task #789)."""
    return ttm_of((rows or {}).get("net_profit_continuing") or (rows or {}).get("net_profit"), ends)


def ttm_of(net_profit: Any, ends: Any = None) -> Optional[float]:
    """The sum of the last four quarters' net profit, or None without four figures or when the four do not follow one another (task #789)."""
    q = jsonx.loads(net_profit) if isinstance(net_profit, (str, bytes)) else net_profit
    e = jsonx.loads(ends) if isinstance(ends, (str, bytes)) else ends
    if not isinstance(q, list) or len(q) < 4 or not consecutive_quarters(e):
        return None
    last = [_num(x) for x in q[-4:]]
    return round(sum(last), 2) if all(x is not None for x in last) else None


async def compute(conn, industry: str, group: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """One group's figures from the stored scores, or None when FinLit holds no company of it. `group` is learn/groups.of(doc) (task #776);
    without it, the industry named."""
    g = group or groups.of({"level": "industry", "industry": industry})
    cond, args = groups.where(g, first=2)      # $1 is the not-trading grace (task #789)
    rows = [dict(r) for r in await conn.fetch(ROWS_SQL.format(where=cond), trading.GRACE_DAYS, *args)]
    if not rows:
        return None
    try:
        async with conn.transaction():      # a savepoint: a failed read leaves the rest of the night's work untouched
            missing = [r["symbol"] for r in rows if r.get("ttm_scored") is None]       # only those the scores do not hold (task #770)
            ttm = {r["symbol"]: ttm_stored(r["q"], r["net_profit"], r["ends"]) for r in await conn.fetch(TTM_SQL, missing)} if missing else {}
    except Exception:       # the P/E on its own basis is left out; every other figure stays
        log.exception("learn figures: %s last four quarters' profit not read", groups.key(g))
        ttm = {}
    for r in rows:
        # task #770: the scored four quarters (every scored company; continuing operations where material), else the stored financials'
        scored = _num(r.pop("ttm_scored", None))
        r["ttm_net_profit"] = scored if scored is not None else ttm.get(r["symbol"])
    stamps = [r["updated_at"] for r in rows if r.get("updated_at")]
    as_of = figures_day(max(stamps) if stamps else None, await _last_trade(conn, [r["symbol"] for r in rows]))
    return {"as_of": as_of, "source": SOURCE, "group": group_of(rows), "companies": companies_of(rows)}


IST = timezone(timedelta(hours=5, minutes=30))


async def _last_trade(conn, symbols: List[str]) -> Optional[datetime]:
    """When the newest price of the group's own companies traded (listing_quotes.traded_at), or None when the list holds none of them. The
    group's companies only: one stale row of another listing must not date every group's figures (it dated Banks 30 Oct in a test run)."""
    if not symbols:
        return None
    try:
        async with conn.transaction():          # a savepoint: a failed read leaves the rest of the night's work untouched
            return await conn.fetchval("SELECT max(traded_at) FROM listing_quotes WHERE symbol = ANY($1::text[])", symbols)
    except Exception:       # noqa: BLE001
        log.warning("learn figures: the last trade time was not read; the figures' date is the scores' date", exc_info=True)
        return None


def figures_day(updated: Optional[datetime], traded: Optional[datetime]) -> Optional[str]:
    """Task #869 (the owner's run of 20 Dec 2026: the Quick view said 18 Dec, the Full report 20 Dec, for the same prices): the date of the
    figures is the day their prices traded (India time), not the day the scores were last worked out (a weekend run re-stamps Friday's prices
    with Sunday). The scores' own date when no trade time is stored; never a later day than the scores were worked out. Pure: tested."""
    def ist(t: datetime) -> date:
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(IST).date()
    if updated is None:
        return None
    day = ist(updated)
    if traded is not None:
        day = min(day, ist(traded))
    return day.isoformat()


# ------------------------------------------------------------------------------------------------------------------------------ writing a figure
def inr(v: float, dec: int = 0) -> str:
    """Indian grouping: 13,48,510 (deep_report_facts.inr, without the sign)."""
    s = f"{abs(v):.{dec}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = head + "," + tail
    return whole + ("." + frac if frac else "")


def spec_of(fmt: str) -> Tuple[int, bool, bool, bool]:
    """'1' -> (1 decimal, no grouping, no sign, crore); '0g' -> grouping; '1s' -> a written sign; '2l' -> in lakh crore (₹62.60 lakh Cr)."""
    m = re.match(r"^(\d)([gsl]*)$", fmt or "")
    if not m:
        raise ValueError(f"bad figure format {fmt!r}")
    return int(m.group(1)), "g" in m.group(2), "s" in m.group(2), "l" in m.group(2)


def written(v: float, fmt: str) -> str:
    dec, grouped, signed, lakh = spec_of(fmt)
    v = v / 1e5 if lakh else v
    body = inr(v, dec) if grouped else f"{abs(v):.{dec}f}"
    if signed:
        return ("−" if v < 0 else "+") + body if round(abs(v), dec) else body
    return body


def day(d: Any) -> str:
    """'2026-12-17' -> '17 Dec 2026'."""
    try:
        x = d if isinstance(d, (date, datetime)) else date.fromisoformat(str(d)[:10])
        return f"{x.day} {x.strftime('%b')} {x.year}"
    except (TypeError, ValueError):
        return str(d or "")


def key_parts(key: str) -> List[str]:
    return key.split(":")


def value_of(key: str, figs: Dict[str, Any]) -> Tuple[Optional[str], str]:
    """(the field, its value) a mark reads: ('c', 'HDFCBANK', 'pe', '1') -> the company's P/E."""
    p = key_parts(key)
    if p[0] == "c" and len(p) == 4:
        return (figs.get("companies") or {}).get(p[1], {}).get(p[2]), p[3]
    if p[0] == "a" and len(p) == 3:
        return (figs.get("group") or {}).get(p[1]), p[2]
    raise ValueError(f"bad figure mark {key!r}")


def text_for(key: str, figs: Optional[Dict[str, Any]]) -> Optional[str]:
    """A mark's text from the night's figures, or None when they do not hold it (the written text stays)."""
    if not figs:
        return None
    p = key_parts(key)
    if p == ["d"]:
        return day(figs["as_of"]) if figs.get("as_of") else None
    if p[0] == "w":
        v, _ = value_of(":".join(p[1:-1]) + ":0", figs)
        words = p[-1].split("/")
        if v is None or len(words) != 2:
            return None
        return words[0] if v > 0 else words[1]
    v, fmt = value_of(key, figs)
    return None if v is None else written(v, fmt)


def check_key(key: str) -> bool:
    """A mark the fill can read (the audit and the tests check every mark of every deep report)."""
    if not KEY_OK.match(key or ""):
        return False
    p = key_parts(key)
    try:
        if p == ["d"]:
            return True
        if p[0] == "w":         # w:c:SYMBOL:field:rose/fell or w:a:field:rose/fell
            return len(p[-1].split("/")) == 2 and ((len(p) == 5 and p[1] == "c" and p[3] in COMPANY) or (len(p) == 4 and p[1] == "a" and p[2] in GROUP))
        if p[0] == "c":
            return len(p) == 4 and p[2] in COMPANY and bool(spec_of(p[3]))
        if p[0] == "a":
            return len(p) == 3 and p[1] in GROUP and bool(spec_of(p[2]))
    except ValueError:
        return False
    return False


def fill(h: str, figs: Optional[Dict[str, Any]], written_on: Optional[str] = None) -> str:
    """The HTML with every live figure from the night's figures; a figure they do not hold keeps its written text and says when it was written."""
    if not h or 'class="lv"' not in h:
        return h

    def one(m: re.Match) -> str:
        key, was = m.group(1), m.group(2)
        try:
            now = text_for(html.unescape(key), figs)
        except (ValueError, TypeError, KeyError):
            now = None
        if now is None:
            note = f"As written on {day(written_on)}" if written_on else "As written"
            return f'<span class="lv lv-old" title="{html.escape(note, quote=True)}">{was}</span>'
        note = f"{SOURCE}, {day(figs['as_of'])}" if figs and figs.get("as_of") else SOURCE
        # data-w: the written text, for onedate.align alone (a sentence that keeps a written price date shows it); align always removes it
        return (f'<span class="lv" data-w="{html.escape(was, quote=True)}" title="{html.escape(note, quote=True)}">'
                f'{html.escape(now, quote=False)}</span>')
    from . import onedate               # task #890 step e: one day per sentence under "(prices of <date>)" (learn/onedate.py)
    return onedate.align(MARK.sub(one, h), (figs or {}).get("as_of"))


def marks(h: str) -> List[Tuple[str, str]]:
    """Every (key, written text) mark of an HTML fragment."""
    return [(html.unescape(k), t) for k, t in MARK.findall(h or "")]


def fill_doc(doc: Dict[str, Any], figs: Optional[Dict[str, Any]], written_on: Optional[str] = None) -> Dict[str, Any]:
    """A stored doc (api.stored_doc's or content.stored's shape) with its leads, sections and blocks filled; the dict is changed in place."""
    for s in doc.get("sections") or []:
        for k in ("lead", "body_html"):
            if s.get(k):
                s[k] = fill(s[k], figs, written_on)
        for b in s.get("blocks") or []:
            if b.get("html"):
                b["html"] = fill(b["html"], figs, written_on)
    return doc


def has_marks(doc: Dict[str, Any]) -> bool:
    return any('class="lv"' in (s.get("body_html") or "") + (s.get("lead") or "") + "".join((b.get("html") or "") for b in s.get("blocks") or [])
               for s in doc.get("sections") or [])


# ------------------------------------------------------------------------------------------------------------------------------ storage
async def store(conn, doc_id: str, industry: str, figs: Dict[str, Any]) -> None:
    await conn.execute(
        """INSERT INTO doc_figures (doc_id, industry, as_of, figures, made_at) VALUES ($1, $2, $3, $4::jsonb, now())
           ON CONFLICT (doc_id) DO UPDATE SET industry = EXCLUDED.industry, as_of = EXCLUDED.as_of, figures = EXCLUDED.figures, made_at = now()""",
        doc_id, industry, date.fromisoformat(figs["as_of"]) if figs.get("as_of") else None, jsonx.dumps(figs).decode())


async def read(conn, doc_id: str) -> Optional[Dict[str, Any]]:
    """The night's figures of one doc, or None (no row yet: the written figures stay). Never raises."""
    try:
        v = await conn.fetchval("SELECT figures FROM doc_figures WHERE doc_id = $1", doc_id)
    except Exception:
        log.exception("learn figures: %s not read", doc_id)
        return None
    if v is None:
        return None
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else v
