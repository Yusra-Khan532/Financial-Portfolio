"""Task #887 (A14; the coordinator's depth-rule item of 21 Dec 2026): a company's operating figures from its own annual report, investor
presentation or results release, in ANY industry the KPI registry's readers do not cover, read by rules (no model; docs/finlit-ai/NO-API.md).

Four clearly labelled figures only: installed capacity, production, sales volume and capacity utilisation. Each value keeps its unit, document,
page, period and the line it was copied from; a figure whose unit is not clear is dropped. Shapes, as kpireg/deck_results.py (whose helpers it
uses): a row under a head of periods (exactly one figure per head), or a single unambiguous figure. Periods: quarters ("Q2 FY27", "Sep-26") and,
for annual reports, years ("FY26", "FY 2025-26", "2025-26": the year ending 31 March), period kind "year".

Units are kept in one family per value and never converted across families (a tonne is never a unit, a megawatt never a tonne): million tonnes
(mt; capacity in mtpa), megawatts (MW), million units of power (MU), units (vehicles, machines, nos), million square feet (msf), kilolitres (kl)
and % (utilisation). A line or its head naming two families, or a family the KPI does not take, drops the value. Ranges per family keep an
amount in rupees out.

No double count with the registry: the job reads only the companies none of the registry readers selects (kpireg/service.READERS, by symbol at
run time), with its own read log (`ops_reads`, keyed by link and reader, so another reader of the same annual report, such as the BRSR reader,
never re-reads it), and its own reader id and KPI ids in `kpi_rule_values` (ops_capacity, ops_production, ops_sales_volume, ops_utilisation).
Pure functions above the job; the job is database only, no network.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

from ..ask.kpis import period_of
from .bank_results import _label_of, tokens_pct
from .deck_results import MAX_LINE, _MY_HEAD, _Q_HEAD, _QUALIFIER, _blank, _end_of, _lines, _qend, _sentences, reports_on

READER = "ops-generic-1"
KINDS = ("Annual report", "Investor presentation", "Investor day", "Results filing")
HEAD_LOOKBACK = 30
HEAD_WORDS = 6


@dataclass(frozen=True)
class Spec:
    kpi: str
    name: str
    label: Pattern[str]
    families: Tuple[str, ...]               # the unit families it takes
    skip: Optional[Pattern[str]] = None


def _p(rx: str) -> Pattern[str]:
    return re.compile(rx, re.I)


_PLAN = r"expan|addition|add\b|planned|proposed|under\s+(?:construction|implementation)|upcoming|brownfield|greenfield|capex|target|guidance|by\s+fy"
SPECS: Tuple[Spec, ...] = (
    Spec("ops_utilisation", "Capacity utilisation", _p(r"capacity\s+utili[sz]ation|plant\s+utili[sz]ation|plant\s+load\s+factor|\bplf\b"), ("%",),
         skip=_p(_PLAN)),
    Spec("ops_capacity", "Installed capacity", _p(r"(?:installed|production|manufacturing|plant|rated|total|aggregate|annual|nameplate|operational)\s+"
                                                  r"capacity|capacity\s*\(\s*(?:mtpa|tpa|ktpa|mw|units|msf|kl)"),
         ("mtpa", "MW", "units", "msf", "kl"), skip=_p(_PLAN + r"|utili[sz]ation|share|market|storage\s+capacity\s+of\s+the")),
    Spec("ops_production", "Production", _p(r"\bproduction\b(?:\s+volumes?)?|\btotal\s+output\b|\bgeneration\b"), ("mt", "MU", "units", "msf", "kl"),
         skip=_p(_PLAN + r"|cost|linked|\bpli\b|growth|grew|capacity|share|incentive|value|expenses?|house|line")),
    Spec("ops_sales_volume", "Sales volume", _p(r"sales\s+volumes?|volumes?\s+sold|quantity\s+sold|despatch(?:es)?\b|dispatch(?:es)?\b"),
         ("mt", "MU", "units", "msf", "kl"), skip=_p(_PLAN + r"|growth|grew|capacity|value|realisation|price")),
)
LABELS = tuple((s.kpi, s.label, 0.0, 1e12) for s in SPECS)   # the rule readers' label shape, for /readers/sample
NAMES = {s.kpi: s.name for s in SPECS}

# unit families: printed unit -> (family, factor to the family's unit); the longest phrases first
UNIT_TABLE: Tuple[Tuple[Pattern[str], str, float], ...] = tuple((re.compile(rx, re.I), fam, f) for rx, fam, f in (
    (r"million\s+tonnes?\s+per\s+annum|mn\s*t(?:onnes?)?\s+per\s+annum|\bmtpa\b|\bmnt\s*pa\b", "mtpa", 1.0),
    (r"lakh\s+(?:tonnes?\s+per\s+annum|tpa)", "mtpa", 0.1),
    (r"(?:'|’)?000\s+tpa|thousand\s+tonnes?\s+per\s+annum|\bktpa\b", "mtpa", 1e-3),
    (r"tonnes?\s+per\s+annum|\btpa\b", "mtpa", 1e-6),
    (r"million\s+tonnes?|mn\s*tonnes?|\bmmt\b|\bmn\s*t\b|\bmnt\b", "mt", 1.0),
    (r"lakh\s+tonnes?|\blmt\b", "mt", 0.1),
    (r"(?:'|’)?000\s+tonnes?|thousand\s+tonnes?|\bkt\b", "mt", 1e-3),
    (r"\bmt\b(?!pa)", "mt", None),                   # "MT" alone is million tonnes in some reports and metric tonnes in others: unclear
    (r"\b(?:metric\s+)?tonnes?\b|\btons?\b", "mt", 1e-6),
    (r"\bgw\b|giga\s*watts?", "MW", 1000.0),
    (r"\bmw\b|mega\s*watts?", "MW", 1.0),
    (r"\bbu\b|billion\s+units\s+of\s+(?:power|electricity)", "MU", 1000.0),
    (r"\bmu\b|million\s+units\s+of\s+(?:power|electricity)", "MU", 1.0),
    (r"million\s+sq\.?\s*ft|mn\s+sq\.?\s*ft|\bmsf\b", "msf", 1.0),
    (r"lakh\s+sq\.?\s*ft", "msf", 0.1),
    (r"\bsq\.?\s*ft\b|square\s+feet", "msf", 1e-6),
    (r"million\s+litres|mn\s+litres", "kl", 1000.0),
    (r"lakh\s+litres", "kl", 100.0),
    (r"\bkl\b|kilo\s*litres?", "kl", 1.0),
    (r"\blitres\b", "kl", 1e-3),
    (r"lakh\s+units|lakh\s+nos", "units", 1e5),
    (r"(?:'|’)?000\s+units|thousand\s+units", "units", 1e3),
    (r"million\s+units(?!\s+of)", "units", None),     # "million units" alone: power or pieces, unclear
    (r"\bunits\b|\bnos\.?\b|\bvehicles\b|\bpieces\b|\bpcs\b", "units", 1.0),
    (r"%|per\s*cent", "%", 1.0),
))
RANGE = {"mtpa": (0.001, 600.0), "mt": (0.0005, 600.0), "MW": (0.1, 200_000.0), "MU": (0.1, 2_000_000.0), "units": (1.0, 5e8), "msf": (0.001, 2000.0),
         "kl": (0.1, 5e8), "%": (1.0, 130.0)}
_RUPEE = re.compile(r"₹|\brs\.?\b|\binr\b|crore|\bcr\b|lakh(?!\s+(?:tonnes?|tpa|units|nos|litres|sq))|\bmn\b(?!\s*(?:t|sq|litres))|\bbn\b", re.I)


def units_in(text: str) -> List[Tuple[str, Optional[float]]]:
    """The unit families written in a piece of text, figures taken out first, each phrase taken once (the longest first). Pure."""
    rest = re.sub(r"\(?-?\d[\d,]*(?:\.\d+)?\)?", " ", text or "")
    out: List[Tuple[str, Optional[float]]] = []
    for rx, fam, f in UNIT_TABLE:
        for m in list(rx.finditer(rest)):
            out.append((fam, f))
            rest = _blank(rest, m)
    return out


def _unit(spec: Spec, line_text: str, head_text: str, pct: bool) -> Tuple[Optional[str], Optional[float], str]:
    """(family, factor, "") or (None, None, why): the line's own units first, then its head's or the page top's. Exactly one family, one factor,
    one the KPI takes; never a rupee amount. Pure."""
    if pct:
        return ("%", 1.0, "") if "%" in spec.families else (None, None, "a % where an amount is wanted")
    for text in (line_text, head_text):
        got = {(f, x) for f, x in units_in(text) if f != "%"}
        if not got:
            continue
        if len(got) > 1 or None in {x for _, x in got}:
            return None, None, "unit not clear"
        fam, factor = next(iter(got))
        if fam not in spec.families:
            return None, None, f"a unit ({fam}) {spec.name.lower()} does not take"
        return fam, factor, ""
    if "%" in spec.families and ("%" in line_text or "%" in head_text):
        return "%", 1.0, ""
    return None, None, "unit not clear"


# ---------------------------------------------------------------------------------------------------- heads of periods: quarters and years
_FY_HEAD = re.compile(r"\bfy\s*['’-]?\s*(20\d{2}|\d{2})(?:\s*[-–/]\s*(20\d{2}|\d{2}))?\b|\b(20\d{2})\s*[-–/]\s*(20\d{2}|\d{2})\b", re.I)
_OTHER = re.compile(r"(?:h[12]|9m)\s*['’-]?\s*fy\s*['’-]?\s*\d{2,4}|(?:y\s*-?\s*o\s*-?\s*y|q\s*-?\s*o\s*-?\s*q|growth|change|chg|var(?:iance)?)"
                    r"(?:\s*\(?\s*%\s*\)?)?|(?<!\S)\(?%\)?(?!\S)", re.I)


def _fy_end(m: "re.Match[str]") -> Optional[date]:
    """'FY26', 'FY2026', 'FY 2025-26', '2025-26', '2025-2026' -> 31 Mar of the year the financial year ends; None when it is not a year. Pure."""
    if m.group(1):
        a, b = m.group(1), m.group(2)
        end = b or a
        y = int(end) if len(end) == 4 else 2000 + int(end)
    else:
        a, b = m.group(3), m.group(4)
        y = int(b) if len(b) == 4 else int(a[:2] + b)
        if y != int(a) + 1:
            return None
    return date(y, 3, 31) if 2000 < y < 2100 else None


Col = Optional[Tuple[date, str]]


def period_heads(line: str) -> Optional[List[Col]]:
    """A head of periods: the line's columns in order, each (period end, "quarter" | "year") or None (a head read past: YoY, H1, 9M, Growth, %).
    None when the line is not a head (a figure in it, or more than HEAD_WORDS other words). Linear: pieces after splitting. Pure: tested."""
    if not line or len(line) > MAX_LINE:
        return None
    cols: List[Tuple[int, Col]] = []
    rest = line
    for m in list(_OTHER.finditer(rest)):
        if re.match(r"(?:h[12]|9m)", m.group(0), re.I):
            cols.append((m.start(), None))
            rest = _blank(rest, m)
    for m in list(_Q_HEAD.finditer(rest)):
        cols.append((m.start(), (_qend(int(m.group(1) or m.group(2)), int(m.group(3)[-2:]) + 2000), "quarter")))
        rest = _blank(rest, m)
    for m in list(_FY_HEAD.finditer(rest)):
        end = _fy_end(m)
        if end:
            cols.append((m.start(), (end, "year")))
        rest = _blank(rest, m)
    for m in list(_MY_HEAD.finditer(rest)):
        y = int(m.group(2)) if len(m.group(2)) == 4 else 2000 + int(m.group(2))
        cols.append((m.start(), (_end_of({"mar": 3, "jun": 6, "sep": 9, "sept": 9, "dec": 12}[m.group(1).lower()], y), "quarter")))
        rest = _blank(rest, m)
    if not any(c for _, c in cols):
        return None
    for m in list(_OTHER.finditer(rest)):
        cols.append((m.start(), None))
        rest = _blank(rest, m)
    words = 0
    for piece in rest.split():
        if re.search(r"\d", piece):
            return None
        words += 1
    if words > HEAD_WORDS:
        return None
    return [c for _, c in sorted(cols, key=lambda t: t[0])]


def _label(end: date, kind: str) -> str:
    return f"FY{end.year % 100:02d}" if kind == "year" else _label_of(end)


_YEARS = re.compile(r"\b(?:19|20)\d{2}\b")
_PARTS = re.compile(r"\b(?:h[12]|9m)\s*['’-]?\s*fy\s*['’-]?\s*\d{2,4}\b", re.I)


def _no_periods(text: str) -> str:
    """The text with its period names taken out (H1 FY27, Q2 FY27, FY 2025-26, 2026), so a period is never counted as a figure. Pure."""
    return _YEARS.sub(" ", _Q_HEAD.sub(" ", _FY_HEAD.sub(" ", _PARTS.sub(" ", text))))


def doc_year(filed: date) -> date:
    """The financial year an annual report filed that day is about: the last 31 March before it (filed 28 Aug 2026 -> FY26). Pure."""
    return date(filed.year if filed >= date(filed.year, 4, 1) else filed.year - 1, 3, 31)


def read_ops(pages: Sequence[Any], filed: Optional[date], kind: str = "Investor presentation") -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The operating figures of one document: (values, checks). Each value: kpi, period, period_end, period_kind, value, unit, basis, page,
    quote. A single figure is for the document's own period: an annual report's year, else the quarter it reports on. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    annual = kind == "Annual report"
    own: Optional[Tuple[date, str]] = None
    if filed:
        own = (doc_year(filed), "year") if annual else (reports_on(filed), "quarter")
    got: Dict[Tuple[str, date, str, str], Dict[str, Any]] = {}   # (kpi, period end, period kind, unit family): two families are two products
    clash: set = set()

    def keep(spec: Spec, end: date, pkind: str, value: float, fam: str, n: int, line: str, basis: str) -> None:
        if filed and end > filed:
            drop(f"{spec.kpi}: a period after the document")
            return
        lo, hi = RANGE[fam]
        if not (lo <= value <= hi):
            drop(f"{spec.kpi}: outside the plausible range")
            return
        row = {"kpi": spec.kpi, "period": _label(end, pkind), "period_end": end, "period_kind": pkind, "value": round(value, 6), "unit": fam,
               "page": n, "quote": line[:300], "basis": basis}
        k = (spec.kpi, end, pkind, fam)
        cur = got.get(k)
        if cur is None:
            got[k] = row
        elif cur["basis"].startswith("consolidated") == basis.startswith("consolidated"):
            if abs(cur["value"] - row["value"]) > 1e-9:
                clash.add(k)
        elif basis.startswith("consolidated"):
            got[k] = row

    for n, page in enumerate((str(p or "") for p in pages), 1):
        lines = _lines(page)
        if not lines:
            continue
        top = page[:800].lower()
        basis = "consolidated" if "consolidated" in top else "standalone" if "standalone" in top else ""
        page_top = page[:400]
        for i, ln in enumerate(lines):
            if len(ln) > MAX_LINE:
                drop("line too long")
                continue
            for spec in SPECS:
                m = spec.label.search(ln)
                if not m or (spec.skip and spec.skip.search(ln)):
                    continue
                if _RUPEE.search(ln):
                    drop(f"{spec.kpi}: an amount in rupees on the line")
                    break
                head, head_line = None, ""
                for j in range(i - 1, max(-1, i - 1 - HEAD_LOOKBACK), -1):
                    head = period_heads(lines[j])
                    if head:
                        head_line = lines[j]
                        break
                after = ln[m.end():]
                clean = _no_periods(after)
                row_vals = tokens_pct(clean)
                plain = _QUALIFIER.sub(" ", clean)
                for rx, _, _ in UNIT_TABLE:
                    plain = rx.sub(" ", plain)
                names_period = any(rx.search(after) for rx in (_PARTS, _Q_HEAD, _FY_HEAD))       # a row never names its own period
                row_form = (bool(row_vals) and not names_period and not re.search(r"\d", ln[:m.start()])
                            and not re.search(r"[a-z]{3,}", plain, re.I))
                head_units = head_line + " " + page_top
                if head and row_form:
                    periods = [c for c in head if c is not None]
                    if len(row_vals) == len(periods) != len(head) and all(c is None for c in head[len(periods):]):
                        head = periods
                    if len(row_vals) != len(head):
                        drop(f"{spec.kpi}: {len(row_vals)} figures for {len(head)} columns")
                        break
                    for col, (v, pct) in zip(head, row_vals):
                        if col is None or v is None:
                            continue
                        fam, factor, why = _unit(spec, ln[:m.start()] + " " + after, head_units, pct)
                        if fam is None:
                            drop(f"{spec.kpi}: {why}")
                            continue
                        keep(spec, col[0], col[1], v * factor, fam, n, ln, basis)
                    break
                text = ln if row_form else next((s for s in _sentences(ln) if spec.label.search(s)), ln)
                vals = [x for x in (row_vals if row_form else tokens_pct(_no_periods(spec.label.sub(" ", text))))
                        if x[0] is not None]
                if len(vals) != 1:
                    drop(f"{spec.kpi}: {len(vals)} figures in the line")
                    break
                said = period_of(text)
                if said and not re.match(r"(?:Q[1-4] )?FY\d{2}$", said[0]):
                    drop(f"{spec.kpi}: not a quarter or a year")
                    break
                period = ((said[1], "quarter" if said[0].startswith("Q") else "year") if said else own)
                if period is None:
                    drop(f"{spec.kpi}: no period")
                    break
                v, pct = vals[0]
                fam, factor, why = _unit(spec, text, head_units, pct)
                if fam is None:
                    drop(f"{spec.kpi}: {why}")
                    break
                keep(spec, period[0], period[1], v * factor, fam, n, ln, basis)
                break
    for k in clash:
        got.pop(k, None)
        drop(f"{k[0]}: two different figures for one period")
    return sorted(got.values(), key=lambda r: (r["kpi"], r["period_end"], r["period_kind"], r["unit"])), checks


# ---------------------------------------------------------------------------------------------------- the job (database only)
async def covered(conn: Any) -> set:
    """Every company a KPI registry reader selects (service.READERS, by symbol at run time): this reader leaves them to those readers."""
    from . import service as S
    out: set = set()
    for entry in S.READERS:
        out |= set(await S._symbols(conn, entry[0]))
    return out


PENDING = ("FROM document_pages d LEFT JOIN ops_reads r ON r.link = d.link AND r.reader = $2 "
           "WHERE d.kind = ANY($1::text[]) AND r.link IS NULL AND NOT (d.symbol = ANY($3::text[]))")


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        skip = list(await covered(conn))
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", list(KINDS), READER, skip))   # nosec B608 - a constant fragment


async def run(store: Any, max_minutes: float = 10.0, limit: int = 200) -> Dict[str, Any]:
    """Read the kept annual reports, presentations and results releases of the companies no registry reader covers, newest first, once per
    reader version; their operating figures kept in kpi_rule_values (reader ops-generic-1), every read in ops_reads with what was dropped."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "reader": READER, "read": 0, "withValues": 0, "values": 0, "dropped": {}}
    async with store.pool.acquire() as conn:
        skip = list(await covered(conn))
        todo = await conn.fetch(f"SELECT d.link, d.symbol, d.filed, d.kind {PENDING} ORDER BY d.filed DESC NULLS LAST LIMIT $4",   # nosec B608
                                list(KINDS), READER, skip, limit)
    res["todo"] = len(todo)
    for t in todo:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", t["link"])
            if isinstance(pages, str):
                pages = json.loads(pages)
            try:
                vals, checks = read_ops(pages or [], t["filed"], t["kind"])
                status = "ok" if vals else "none"
            except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                vals, checks, status = [], {"error": type(exc).__name__}, "failed"
            async with conn.transaction():
                await conn.execute("DELETE FROM kpi_rule_values WHERE link = $1 AND reader = $2", t["link"], READER)
                for v in vals:
                    await conn.execute(
                        "INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)",
                        t["symbol"], v["kpi"], v["period"], v["period_end"], v["value"], v["unit"], v["basis"], t["link"], t["kind"], t["filed"],
                        v["page"], v["quote"], READER)
                await conn.execute(
                    "INSERT INTO ops_reads (link, reader, symbol, status, checks, made_at) VALUES ($1, $2, $3, $4, $5::jsonb, now()) "
                    "ON CONFLICT (link, reader) DO UPDATE SET status = $4, checks = $5::jsonb, made_at = now()",
                    t["link"], READER, t["symbol"], status, json.dumps(checks))
        res["read"] += 1
        res["withValues"] += 1 if vals else 0
        res["values"] += len(vals)
        for k, n in checks.items():
            if isinstance(n, int):
                res["dropped"][k] = res["dropped"].get(k, 0) + n
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- the table (route and fact file)
async def group_symbols(conn: Any, name: str) -> Tuple[Optional[str], Optional[str], List[str]]:
    """The NSE level, name and companies of a group asked by name or slug (an industry or a basic industry), or (None, None, [])."""
    from .registry import slug
    want = slug(name)
    for col, level in (("industry", "industry"), ("basic_industry", "basic_industry")):
        rows = await conn.fetch(f"SELECT DISTINCT {col} AS n FROM company_classification WHERE {col} IS NOT NULL", )   # nosec B608 - constant columns
        hit = next((r["n"] for r in rows if slug(r["n"]) == want), None)
        if hit:
            syms = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM company_classification WHERE {col} = $1 ORDER BY symbol", hit)]   # nosec B608
            return level, hit, syms
    return None, None, []


def _printed(v: Dict[str, Any]) -> str:
    unit = {"mtpa": " MTPA", "mt": " mn t", "MW": " MW", "MU": " MU", "units": " units", "msf": " mn sq ft", "kl": " kl", "%": "%"}.get(v["unit"], "")
    x = float(v["value"])
    s = f"{x:,.2f}".rstrip("0").rstrip(".") if x < 1000 else f"{x:,.0f}"
    return s + unit


def src_of(v: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    """The figure's source in A14's shape (learn/sources.check): "ABC Ltd, annual report for FY26" for a year, the registry's own wording
    (kpireg/service.src_of) for a quarter. None when it would mislead. Pure: tested."""
    from . import service as S
    if not str(v.get("period") or "").startswith("FY"):
        return S.src_of(v, name)
    if not v.get("link") or not v.get("filed"):
        return None
    kind = S.SRC_KIND.get(v.get("kind") or "", "annual_report" if v.get("kind") == "Annual report" else "filing")
    word = {"annual_report": "annual report", "presentation": "investor presentation", "results": "results", "call": "earnings call"}.get(kind, "filing")
    from ..learn import sources as SRC
    filed = v["filed"]
    return SRC.check({"doc": f"{name}, {word} for {v['period']}"[:160], "url": v["link"],
                      "page": v.get("page") if isinstance(v.get("page"), int) and v["page"] >= 1 else None,
                      "date": filed.isoformat() if hasattr(filed, "isoformat") else str(filed)[:10], "kind": kind})


async def table(conn: Any, symbols: Sequence[str], name_of: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The fact file's `kpis` block for companies no registry reader covers: per company, each operating figure's newest period, with its
    document, page, line and source (A14's figure-source shape); the same shape as kpireg/report.fact_block's `companies` rows."""
    from . import service as S
    rows = await conn.fetch("SELECT id, symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, made_at FROM kpi_rule_values "
                            "WHERE reader = $1 AND symbol = ANY($2::text[]) ORDER BY symbol, kpi, period_end DESC, filed DESC", READER, list(symbols))
    rows = S.shown([dict(r) for r in rows], READER)      # the one door (kpireg/service.shown): this reader is withheld until it is rebuilt
    names = name_of or {}
    out: Dict[str, Dict[str, Any]] = {}
    seen: set = set()
    for r in rows:
        v = dict(r)
        vals = out.setdefault(v["symbol"], {})
        if (v["symbol"], v["kpi"], v["unit"]) in seen:
            continue                                   # the newest period of each figure and unit family only
        key = v["kpi"] if v["kpi"] not in vals else f"{v['kpi']}_{v['unit'].lower()}"   # a second product (another unit family) keeps its own key
        seen.add((v["symbol"], v["kpi"], v["unit"]))
        nm = names.get(v["symbol"]) or v["symbol"]
        vals[key] = {"measure": v["kpi"], "label": NAMES.get(v["kpi"], v["kpi"]), "value": v["value"], "unit": v["unit"], "asPrinted": _printed(v),
                          "period": v["period"], "basis": v.get("basis"), "source": "filing", "reader": READER, "quote": v["quote"],
                          "document": {"kind": v["kind"], "filed": v["filed"].isoformat() if v.get("filed") else None, "page": v["page"],
                                       "link": v["link"]},
                          **({"src": src} if (src := src_of(v, nm)) else {})}
    companies = [{"symbol": s, "values": vals} for s, vals in sorted(out.items())]
    return {"status": "ok" if companies else "no values read yet", "reader": READER,
            "measures": [{"key": s.kpi, "label": s.name} for s in SPECS], "companies": companies,
            "rule": ("Each figure is the company's own, copied from the document, page and line given with it (never worked out by FinLit), in the "
                     "unit it was printed in; companies count capacity and volumes their own way, so read each against its own past.")}
