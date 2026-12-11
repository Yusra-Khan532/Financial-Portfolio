"""The company exposure data layer (Global Desk Part 13a, docs/WORLD.md D61-D64, task #589; migration 200).

What a listed company discloses about where its revenue, inputs, customers, debt and plants are, one figure per row of `company_exposure`, each with
the report it came from, the page and the quoted text. The rules (D61, D63):

  * A figure becomes a company fact (status `verified`) only when its quoted text is found, character for character (a run of spaces and line breaks
    counts as one space), on that page of the document FinLit stores (`document_pages`), and a named administrator accepts it in Console > Company
    exposure. A figure without a quote, or whose quote is not on the stored page, stays `pending` and is never shown as a fact.
  * Every change is kept in `company_exposure_changes` (who, when, the row before and after), which nothing can change or delete, and in the audit log.

The Stress Lab's industry table (`finlit_technicals/data/industry_exposure.json`) is seeded here as industry defaults (D62): basis "industry default",
status `default`, never tied to a company or a document, always labelled as the FinLit team's judgement for a kind of business. `sync_seed` writes them
on every start; a change to the file is a change to the defaults.

Who reads it (D64): the Stress Lab takes a company's verified figures before its industry's (`stress_company`, read by finlit/stress/service.py), and
`GET /api/world/exposure/{symbol}` (exposure_api.py) serves verified facts beside the labelled defaults for later Global Desk parts.

Part 13b (the extraction from stored annual reports through ai/router.py) adds rows with `propose`, which applies the same quote check.
Describes; never advises.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

from .. import jsonx
from .wording import check as _check
from .wording import problems as wording   # Part 0's advice words on the company's own quoted words (Part 13a)

log = logging.getLogger("finlit.world.exposure")

TABLE_FILE = Path(__file__).resolve().parents[2] / "finlit_technicals" / "data" / "industry_exposure.json"
SEED_META = "exposure_seed"
SEED_ACTOR = "FinLit team (Stress Lab industry table)"
DEFAULT_LABEL = "Industry default"
DEFAULT_LINE = ("An industry default is the FinLit team's judgement of how this kind of business is usually exposed, from the Stress Lab's industry "
                "table. It is not a figure the company disclosed.")
FACT_LINE = ("A company figure is shown only after its quoted text was found on that page of the company's own report and a FinLit reviewer "
             "accepted it.")
DISCLAIMER = "Describes what companies disclose; not a recommendation. Information only, not investment advice."
EXCLUDED_LINE = "The Stress Lab's industry table does not cover banks, NBFCs and insurers, so no industry default is given for this company."

STATUSES = ("pending", "verified", "rejected", "superseded", "default")
STATUS_LABEL = {"pending": "Waiting for review", "verified": "Accepted", "rejected": "Rejected", "superseded": "Replaced by a later figure",
                "default": DEFAULT_LABEL}
QUOTE_LABEL = {"found": "Quote found on the stored page", "not_found": "Quote not found on that page", "no_document": "Report not stored by FinLit",
               "no_page": "The stored report has no such page", "no_quote": "No quoted text", "not_checked": "Not checked yet"}
# ₹ million and ₹ lakh (Part 13b, D82; migration 205): many reports print their notes in them, and a figure is stored as the page prints it, never
# converted (a converted figure would no longer be written in its quote).
UNITS = ("pct", "inr_cr", "inr_mn", "inr_lakh", "usd_mn", "count", "text")
UNIT_LABEL = {"pct": "%", "inr_cr": "₹ crore", "inr_mn": "₹ million", "inr_lakh": "₹ lakh", "usd_mn": "US$ million", "count": "count", "text": "words"}
LEVELS = ("company", "basic_industry", "industry", "sector", "all")
LEVEL_LABEL = {"basic_industry": "basic industry", "industry": "industry", "sector": "sector", "all": "all companies"}
QUOTE_MAX = 2000
NOTE_MAX = 300
TEXT_MAX = 200
CONTEXT_CHARS = 220
_SYMBOL = re.compile(r"^[A-Z0-9&][A-Z0-9&_.-]{0,29}$")
_METRIC = re.compile(r"^[a-z0-9][a-z0-9_]{0,47}$")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")        # linear: one digit run, then commas and digits, then one optional decimal part

SHARE = ("pct",)
INR = ("inr_cr", "inr_mn", "inr_lakh")
MONEY = INR + ("usd_mn",)
AMOUNT = ("pct",) + MONEY

# The eight types (the plan's list), each with its metrics: label and the units it may be given in. revenue_geo's metric is the region, any slug
# (north_america, europe, outside_india ...): its label is the region's name.
TYPES: Dict[str, Dict[str, Any]] = {
    "revenue_geo": {"label": "Revenue by region", "line": "Revenue from external customers by where they are (Ind AS 108 entity-wide disclosure).",
                    "metrics": {"india": ("Revenue from India", ("pct",) + INR), "outside_india": ("Revenue from outside India", ("pct",) + INR)},
                    "open": ("pct",) + MONEY},
    "export_share": {"label": "Exports", "line": "Revenue earned from customers abroad, or in foreign currency.",
                     "metrics": {"export_revenue": ("Revenue from exports", AMOUNT), "forex_earnings": ("Earnings in foreign exchange", MONEY)}},
    "customer_concentration": {"label": "Customer concentration", "line": "How much of revenue comes from the largest customers.",
                               "metrics": {"largest_customer": ("Largest customer's share of revenue", SHARE),
                                           "top_5_customers": ("Five largest customers' share of revenue", SHARE),
                                           "top_10_customers": ("Ten largest customers' share of revenue", SHARE),
                                           # Ind AS 108 para 34 asks for the AMOUNT from each customer of 10% or more; most reports print only that
                                           "largest_customer_revenue": ("Revenue from the largest customer", MONEY)}},
    "input_import_share": {"label": "Imported inputs", "line": "How much of what the business uses is bought abroad or priced off imports.",
                           "metrics": {"imported_materials": ("Imported raw materials, share of raw materials", SHARE),
                                       "crude_linked_materials": ("Raw materials priced off crude oil, share of raw materials", SHARE),
                                       "imports_value": ("Imports, CIF value", MONEY)}},
    "fx_hedge": {"label": "Currency hedging", "line": "How much of the foreign-currency exposure is covered by forwards and options.",
                 "metrics": {"hedged_share": ("Share of foreign-currency exposure hedged", SHARE),
                             "forward_contracts": ("Forward contracts outstanding", MONEY),
                             "unhedged_exposure": ("Foreign-currency exposure not hedged", MONEY)}},
    "usfda_sites": {"label": "US FDA sites", "line": "Plants that supply the US market and their US FDA standing, as the company states it.",
                    "metrics": {"approved_sites": ("Sites approved by the US FDA", ("count",)),
                                "warning_letters": ("US FDA warning letters in force", ("count",)),
                                "import_alerts": ("US FDA import alerts in force", ("count",)),
                                "oai_sites": ("Sites under Official Action Indicated status", ("count",))}},
    "debt_fx": {"label": "Foreign-currency debt", "line": "Borrowings that must be repaid in dollars, euros or other currencies.",
                "metrics": {"fx_debt_share": ("Foreign-currency share of borrowings", SHARE), "fx_debt": ("Foreign-currency borrowings", MONEY)}},
    "pricing_regime": {"label": "How prices are set", "line": "Whether selling prices are regulated, contracted or follow a benchmark.",
                       "metrics": {"regime": ("How selling prices are set", ("text",)),
                                   "price_controlled_share": ("Revenue under price control", SHARE),
                                   "crude_linked_revenue": ("Revenue priced off crude oil", SHARE),
                                   "cost_pass_through": ("Cost rise recovered through prices within 12 months", SHARE)}},
}

# The Stress Lab's settings and the type and metric each is seeded as (D62). Shares in the file are 0-1; here they are % (0-100).
DEFAULT_FROM_STRESS: Dict[str, Tuple[str, str]] = {
    "export_rev": ("export_share", "export_revenue"),
    "import_rm": ("input_import_share", "imported_materials"),
    "crude_rm": ("input_import_share", "crude_linked_materials"),
    "crude_rev": ("pricing_regime", "crude_linked_revenue"),
    "pass_through": ("pricing_regime", "cost_pass_through"),
}
# The Stress Lab's mixes (finlit_technicals/stress.py _SHARE_GROUPS): a level of its table that sets any share of a mix sets the whole mix, so a
# share it leaves out is 0 there, not the wider level's. The seed writes such a 0 too, so "the most specific level with the metric" gives the Stress
# Lab's own value.
STRESS_GROUPS = (("crude_rm", "import_rm", "metal_rm", "agri_rm"), ("export_rev", "crude_rev"))
# What the Stress Lab takes from a company's verified figures (D64): a share in % of one of these, newest year first. Revenue from outside India
# (Ind AS 108) stands in for export revenue when the company gives no export figure: it is how most companies report where they sell.
STRESS_FROM_FACTS: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "export_rev": (("export_share", "export_revenue"), ("revenue_geo", "outside_india")),
    "import_rm": (("input_import_share", "imported_materials"),),
    "crude_rm": (("input_import_share", "crude_linked_materials"),),
    "crude_rev": (("pricing_regime", "crude_linked_revenue"),),
}
_FILE_LEVELS = (("sectors", "sector"), ("industries", "industry"), ("basic_industries", "basic_industry"))


# ------------------------------------------------------------------------------------------------ small helpers
def clean(s: Any) -> str:
    return " ".join(str(s or "").split())


def norm(name: Any) -> str:
    """Names compared as the Stress Lab compares them: letters and digits only, lower case."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def fy_label(fy: Optional[int]) -> str:
    return f"FY{int(fy) % 100:02d}" if fy else ""


def _iso(v: Any) -> Optional[str]:
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).isoformat()
    return str(v) if v else None


def _num(v: Any) -> Optional[float]:
    return None if v is None else float(v)


def region_label(slug: str) -> str:
    return " ".join(w.upper() if w in ("us", "uk", "uae", "eu") else w.capitalize() for w in slug.split("_"))


def metric_label(type_: str, metric: str) -> str:
    t = TYPES.get(type_) or {}
    m = (t.get("metrics") or {}).get(metric)
    if m:
        return m[0]
    if type_ == "revenue_geo":
        return "Revenue from " + region_label(metric)
    return metric.replace("_", " ").capitalize()


def units_for(type_: str, metric: str) -> Tuple[str, ...]:
    t = TYPES.get(type_) or {}
    m = (t.get("metrics") or {}).get(metric)
    if m:
        return m[1]
    return tuple(t.get("open") or ())


def _plain(v: float) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}"


def value_text(value: Optional[float], unit: str, text: Optional[str] = None) -> str:
    if unit == "text":
        return clean(text)
    if value is None:
        return "–"
    v = float(value)
    if unit == "pct":
        return _plain(round(v, 2)) + "%"
    if unit == "inr_cr":
        return "₹" + _plain(round(v, 2)) + " crore"
    if unit == "inr_mn":
        return "₹" + _plain(round(v, 2)) + " million"
    if unit == "inr_lakh":
        return "₹" + _plain(round(v, 2)) + " lakh"
    if unit == "usd_mn":
        return "US$" + _plain(round(v, 2)) + " million"
    return _plain(v)


def flat(text: Any) -> str:
    return " ".join(str(text or "").split())


def find_quote(pages: Sequence[Any], page: Optional[int], quote: Optional[str]) -> Tuple[str, Optional[Dict[str, str]]]:
    """The quote check (D63): (state, context). state is found, not_found, no_page or no_quote. The quote must appear on that page exactly, every
    character the same (case and punctuation included); only a run of spaces, tabs and line breaks counts as one space on both sides, because a PDF's
    text breaks lines where the page did. context: up to CONTEXT_CHARS of the page before and after the quote, for the reviewer."""
    if not flat(quote):
        return "no_quote", None
    if not page or page < 1 or page > len(pages):
        return "no_page", None
    return match_quote(pages[page - 1], quote)


def match_quote(page_text: Any, quote: Optional[str]) -> Tuple[str, Optional[Dict[str, str]]]:
    """find_quote on one page's text."""
    q = flat(quote)
    if not q:
        return "no_quote", None
    text = flat(page_text)
    at = text.find(q)
    if at < 0:
        return "not_found", None
    return "found", {"before": text[max(0, at - CONTEXT_CHARS):at], "quote": text[at:at + len(q)], "after": text[at + len(q):at + len(q) + CONTEXT_CHARS]}


def figure_in_quote(value: Optional[float], unit: str, quote: Optional[str]) -> Optional[bool]:
    """Whether the figure itself is written in the quote (58 in "58% of revenue"). A share worked out from two amounts is not; the reviewer then
    writes the working in the note. None for words."""
    if unit == "text" or value is None:
        return None
    target = round(float(value), 2)
    for tok in _NUMBER.findall(flat(quote)):
        try:
            if round(float(tok.replace(",", "")), 2) == target:
                return True
        except ValueError:
            continue
    return False


def fact_line(row: Dict[str, Any]) -> str:
    """'Revenue from North America: 58% (FY26)'. A default reads 'Revenue from exports: 5% (industry default for Paints)'."""
    v = value_text(_num(row.get("value")), row["unit"], row.get("value_text"))
    label = metric_label(row["type"], row["metric"])
    if row.get("status") == "default":
        lvl = row.get("level")
        where = "all companies" if lvl == "all" else f"{row.get('level_name')}"
        return f"{label}: {v} (industry default for {where})"
    return f"{label}: {v} ({fy_label(row.get('fy'))})"


def cite_label(row: Dict[str, Any]) -> str:
    """Where a verified figure came from, as the Stress Lab shows it: 'This company (annual report FY26, page 212)'."""
    kind = clean(row.get("source_title") or "") or "its report"
    return f"This company ({kind}, {fy_label(row.get('fy'))}, page {row.get('page')})"


# ------------------------------------------------------------------------------------------------ the checks
def problems(row: Dict[str, Any], *, now: Optional[datetime] = None) -> List[str]:
    """What stops a company figure from being stored (a pending row may lack its quote; accepting needs the quote found, see review)."""
    out: List[str] = []
    sym = str(row.get("symbol") or "")
    if not _SYMBOL.match(sym):
        out.append("Give the company's NSE symbol.")
    t, m = row.get("type"), str(row.get("metric") or "")
    if t not in TYPES:
        out.append("Choose one of the eight exposure types.")
    elif not _METRIC.match(m) or (m not in TYPES[t]["metrics"] and not TYPES[t].get("open")):
        out.append("Choose one of the metrics of " + TYPES[t]["label"].lower() + ".")
    unit = row.get("unit")
    if t in TYPES and _METRIC.match(m) and unit not in units_for(t, m):
        out.append(f"{metric_label(t, m)} is given in " + " or ".join(UNIT_LABEL[u] for u in units_for(t, m)) + ".")
    fy = row.get("fy")
    year = (now or datetime.now(timezone.utc)).year
    if not isinstance(fy, int) or not 2000 <= fy <= year + 1:
        out.append("Give the financial year the figure is for (2026 for FY26).")
    v, vt = row.get("value"), row.get("value_text")
    if unit == "text":
        if not clean(vt) or len(clean(vt)) > TEXT_MAX:
            out.append(f"Write the words the company uses, at most {TEXT_MAX} characters.")
        elif wording(clean(vt)):
            out.append("The words read as advice: " + "; ".join(wording(clean(vt))))
    elif unit in UNITS:
        if not isinstance(v, (int, float)) or v != v:
            out.append("Give the figure as a number.")
        elif unit == "pct" and not 0 <= v <= 100:
            out.append("A share is between 0% and 100%.")
        elif unit == "count" and (v < 0 or v != int(v)):
            out.append("A count is a whole number, 0 or more.")
        elif v < 0:
            out.append("An amount is 0 or more.")
    url = str(row.get("source_doc_url") or "")
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        out.append("The report's address must be an https link.")
    page = row.get("page")
    if row.get("cited_text") and (not isinstance(page, int) or page < 1):
        out.append("Give the page of the report the quote is on.")
    if len(str(row.get("cited_text") or "")) > QUOTE_MAX:
        out.append(f"The quote is at most {QUOTE_MAX} characters: quote only the line with the figure.")
    note = clean(row.get("note"))
    if len(note) > NOTE_MAX:
        out.append(f"The note is at most {NOTE_MAX} characters.")
    elif note and _check(note, "desk"):   # FinLit's own note: the desk's full rules (Part 16)
        out.append("The note reads as advice: " + "; ".join(_check(note, "desk")))
    c = row.get("confidence")
    if c is not None and not (isinstance(c, (int, float)) and 0 <= c <= 1):
        out.append("Confidence is between 0 and 1.")
    return out


# ------------------------------------------------------------------------------------------------ industry defaults (D62)
def load_table(path: Optional[Path] = None) -> dict:
    return json.loads(Path(path or TABLE_FILE).read_text(encoding="utf-8"))


def excluded_names(table: Optional[dict] = None) -> Dict[str, set]:
    """{level: {norm(name)}} of the levels the Stress Lab does not cover (banks, NBFCs, insurers)."""
    t = table if table is not None else load_table()
    out: Dict[str, set] = {lvl: set() for _, lvl in _FILE_LEVELS}
    for key, lvl in _FILE_LEVELS:
        for name, vals in (t.get(key) or {}).items():
            if vals.get("excluded"):
                out[lvl].add(norm(name))
    return out


def default_rows(table: Optional[dict] = None) -> List[Dict[str, Any]]:
    """The industry defaults to seed: one row per level of the Stress Lab's table and setting it gives (all companies, each NSE sector, industry and
    basic industry it names), as a share in %. A level that sets one share of a mix sets the rest of that mix to 0, as the Stress Lab reads it."""
    t = table if table is not None else load_table()
    out: List[Dict[str, Any]] = []

    def add(level: str, name: str, vals: dict, keys: Sequence[str]) -> None:
        for k in keys:
            type_, metric = DEFAULT_FROM_STRESS[k]
            out.append({"level": level, "level_name": name, "type": type_, "metric": metric, "unit": "pct",
                        "value": round(float(vals.get(k, 0.0)) * 100, 4), "note": clean(vals.get("note") or ""), "setting": k})

    add("all", "", t.get("defaults") or {}, list(DEFAULT_FROM_STRESS))
    for key, lvl in _FILE_LEVELS:
        for name, vals in (t.get(key) or {}).items():
            if vals.get("excluded"):
                continue
            keys: List[str] = []
            for group in STRESS_GROUPS:
                if any(k in vals for k in group):
                    keys += [k for k in group if k in DEFAULT_FROM_STRESS]
            keys += [k for k in DEFAULT_FROM_STRESS if k in vals and k not in keys]
            add(lvl, name, vals, keys)
    return out


def resolve_defaults(rows: Sequence[Dict[str, Any]], *, sector: str = "", industry: str = "", basic: str = "",
                     excluded: Optional[Dict[str, set]] = None) -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], bool]:
    """A company's defaults: for each type and metric, the row of the most specific level that has it (basic industry, then industry, then
    sector, then all companies), as the Stress Lab reads its table. (rows, excluded): excluded when the company's sector or industry is one the
    Stress Lab does not cover; no default applies then."""
    ex = excluded or {}
    chain = (("sector", sector), ("industry", industry), ("basic_industry", basic))
    if any(name and norm(name) in ex.get(lvl, set()) for lvl, name in chain):
        return {}, True
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for lvl, name in (("all", ""),) + chain:
        if lvl != "all" and not name:
            continue
        for r in rows:
            if r["level"] == lvl and (lvl == "all" or norm(r["level_name"]) == norm(name)):
                out[(r["type"], r["metric"])] = r
    return out, False


def _stamp(rows: List[Dict[str, Any]]) -> str:
    body = jsonx.dumps(rows, option=jsonx.OPT_SORT_KEYS)
    return "1:" + hashlib.sha1(body, usedforsecurity=False).hexdigest()[:16]     # a change stamp, not security


def _snap(r: Any) -> Dict[str, Any]:
    d = dict(r)
    keep = ("id", "symbol", "level", "level_name", "fy", "type", "metric", "value", "value_text", "unit", "basis", "source_doc_url", "source_title", "page",
            "cited_text", "quote_check", "note", "extracted_by", "extracted_at", "verified_by", "verified_at", "confidence", "status", "reason", "version")
    return {k: (float(d[k]) if k in ("value", "confidence") and d.get(k) is not None else _iso(d[k]) if isinstance(d.get(k), datetime) else d.get(k))
            for k in keep if k in d}


async def write_change(conn, exposure_id: int, action: str, old: Any, new: Any, actor: str, reason: str = "") -> None:
    await conn.execute("INSERT INTO company_exposure_changes (exposure_id, action, old, new, reason, actor) VALUES ($1, $2, $3::jsonb, $4::jsonb, $5, $6)",
                       exposure_id, action, jsonx.dumps(_snap(old)).decode() if old is not None else None,
                       jsonx.dumps(_snap(new)).decode() if new is not None else None, reason[:300], actor[:200])


async def sync_seed(pool, table: Optional[dict] = None) -> int:
    """On every start: the industry defaults from the Stress Lab's table. Returns the rows written (0 when the file has not changed). Never raises."""
    try:
        rows = default_rows(table)
        stamp = _stamp(rows)
        async with pool.acquire() as conn:
            same = await conn.fetchval("SELECT value FROM world_meta WHERE key = $1", SEED_META) == stamp
            if same and await conn.fetchval("SELECT count(*) FROM company_exposure WHERE status = 'default'"):
                return 0
            n = 0
            async with conn.transaction():
                old = {(r["level"], r["level_name"], r["type"], r["metric"]): r
                       for r in await conn.fetch("SELECT * FROM company_exposure WHERE status = 'default' FOR UPDATE")}
                want = set()
                for r in rows:
                    k = (r["level"], r["level_name"], r["type"], r["metric"])
                    want.add(k)
                    o = old.get(k)
                    if o is not None and float(o["value"]) == r["value"] and o["note"] == r["note"]:
                        continue
                    if o is None:
                        new = await conn.fetchrow(
                            """INSERT INTO company_exposure (level, level_name, type, metric, value, unit, basis, status, note, extracted_by, updated_by)
                               VALUES ($1, $2, $3, $4, $5, 'pct', 'industry default', 'default', $6, $7, 'seed') RETURNING *""",
                            r["level"], r["level_name"], r["type"], r["metric"], r["value"], r["note"], SEED_ACTOR)
                        await write_change(conn, new["id"], "seed", None, new, "seed")
                    else:
                        new = await conn.fetchrow("UPDATE company_exposure SET value = $2, note = $3, version = version + 1, updated_by = 'seed', "
                                                  "updated_at = now() WHERE id = $1 RETURNING *", o["id"], r["value"], r["note"])
                        await write_change(conn, new["id"], "seed_update", o, new, "seed")
                    n += 1
                for k, o in old.items():
                    if k not in want:
                        await write_change(conn, o["id"], "seed_remove", o, None, "seed", "No longer in the Stress Lab's industry table.")
                        await conn.execute("DELETE FROM company_exposure WHERE id = $1", o["id"])
                        n += 1
                await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) "
                                   "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()", SEED_META, stamp)
        return n
    except Exception:
        log.exception("company exposure: industry defaults not synced; the table keeps its last rows")
        return 0


# ------------------------------------------------------------------------------------------------ company figures (D61, D63)
async def company_known(conn, symbol: str) -> Optional[str]:
    """The company's name when FinLit knows the symbol, else None."""
    name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", symbol)
    if name:
        return name
    if await conn.fetchval("SELECT 1 FROM company_classification WHERE symbol = $1", symbol):
        return symbol
    return None


async def stored_page(conn, url: str, page: Optional[int]) -> Optional[Dict[str, Any]]:
    """The stored document at `url` with the text of one page only (an annual report holds hundreds): {symbol, kind, title, filed, pages, text}."""
    n = page if isinstance(page, int) and page >= 1 else 1
    row = await conn.fetchrow("SELECT link, symbol, kind, title, filed, jsonb_array_length(pages) AS pages, pages ->> ($2::int - 1) AS text "
                              "FROM document_pages WHERE link = $1", url, n)
    if row is None:
        return None
    return {"link": row["link"], "symbol": row["symbol"], "kind": row["kind"], "title": row["title"], "filed": row["filed"], "pages": row["pages"],
            "text": row["text"] if isinstance(page, int) and page >= 1 else None}


async def check_quote(conn, url: Optional[str], page: Optional[int], quote: Optional[str]) -> Tuple[str, Optional[Dict[str, str]], Optional[Dict[str, Any]]]:
    """(quote_check, context, document) against the stored text of the document at `url`."""
    doc = await stored_page(conn, url, page) if url else None
    if not flat(quote):
        return "no_quote", None, doc
    if doc is None:
        return "no_document", None, None
    if doc["text"] is None:
        return "no_page", None, doc
    state, ctx = match_quote(doc["text"], quote)
    return state, ctx, doc


def _source_title(doc: Optional[Dict[str, Any]], given: Any = None) -> Optional[str]:
    if clean(given):
        return clean(given)[:200]
    if not doc:
        return None
    return clean(doc.get("kind") or "report").lower()[:200]


async def propose(pool, row: Dict[str, Any], actor: str, *, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Store one company figure as pending (from the Console's form, or Part 13b's extraction). The quote is checked against the stored page at once,
    so the reviewer sees the result; a figure without a quote is kept pending and can be accepted only once a quote on the stored page is given.
    Raises ValueError(problems) when the figure cannot be stored."""
    r = {**row, "symbol": str(row.get("symbol") or "").strip().upper(), "metric": str(row.get("metric") or "").strip().lower(),
         "note": clean(row.get("note")), "cited_text": flat(row.get("cited_text")) or None}
    if r.get("unit") == "text":
        r["value"], r["value_text"] = None, clean(r.get("value_text"))
    else:
        r["value_text"] = None
    probs = problems(r, now=now)
    async with pool.acquire() as conn:
        if not probs and await company_known(conn, r["symbol"]) is None:
            probs.append(f"{r['symbol']} is not a company FinLit lists.")
        if probs:
            raise ValueError(probs)
        state, _, doc = await check_quote(conn, r["source_doc_url"], r.get("page"), r["cited_text"])
        if doc is not None and doc["symbol"] != r["symbol"]:
            raise ValueError([f"The stored report at that address is {doc['symbol']}'s, not {r['symbol']}'s."])
        async with conn.transaction():
            new = await conn.fetchrow(
                """INSERT INTO company_exposure (symbol, level, level_name, fy, type, metric, value, value_text, unit, basis, source_doc_url, source_title,
                                                 page, cited_text, quote_check, note, extracted_by, confidence, status, updated_by)
                   VALUES ($1, 'company', '', $2, $3, $4, $5, $6, $7, 'disclosed', $8, $9, $10, $11, $12, $13, $14, $15, 'pending', $14) RETURNING *""",
                r["symbol"], r["fy"], r["type"], r["metric"], r.get("value"), r["value_text"], r["unit"], r["source_doc_url"],
                _source_title(doc, r.get("source_title")), r.get("page"), r["cited_text"], state, r["note"], actor[:200], r.get("confidence"))
            await write_change(conn, new["id"], "propose", None, new, actor, clean(row.get("reason")))
    return dict(new)


class ReviewError(Exception):
    def __init__(self, status: int, code: str, detail: str, problems: Optional[List[str]] = None):
        super().__init__(detail)
        self.status, self.code, self.detail, self.problems = status, code, detail, problems or []


EDITABLE = ("fy", "type", "metric", "value", "value_text", "unit", "source_doc_url", "page", "cited_text", "note")


async def review(pool, rid: int, action: str, actor: str, *, reason: str = "", changes: Optional[Dict[str, Any]] = None,
                 now: Optional[datetime] = None) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """accept, correct (change, then accept) or reject one company figure. -> (the row after, the row it replaced as the fact, if any).
    accept and correct need the quote found on the stored page; correct and reject need a reason. A verified figure can be rejected too (a mistake
    found later); a new fact for the same company, year, type and metric replaces the old one, which is kept as superseded."""
    reason = clean(reason)[:300]
    if action not in ("accept", "correct", "reject"):
        raise ReviewError(400, "bad_action", "accept, correct or reject.")
    if action in ("correct", "reject") and len(reason) < 4:
        raise ReviewError(422, "reason_needed", "Write the reason: it is kept with the figure and in the audit log.")
    async with pool.acquire() as conn:
        async with conn.transaction():
            old = await conn.fetchrow("SELECT * FROM company_exposure WHERE id = $1 FOR UPDATE", rid)
            if old is None or old["status"] == "default":
                raise ReviewError(404, "not_found", "No such company figure.")
            if action == "reject":
                if old["status"] not in ("pending", "verified"):
                    raise ReviewError(409, "not_open", "This figure was already " + STATUS_LABEL[old["status"]].lower() + ".")
                new = await conn.fetchrow("UPDATE company_exposure SET status = 'rejected', reason = $2, version = version + 1, updated_by = $3, "
                                          "updated_at = now() WHERE id = $1 RETURNING *", rid, reason, actor[:200])
                await write_change(conn, rid, "reject", old, new, actor, reason)
                return dict(new), None
            if old["status"] != "pending":
                raise ReviewError(409, "not_open", "Only a figure waiting for review can be accepted; this one is " + STATUS_LABEL[old["status"]].lower() + ".")
            vals = {k: old[k] for k in EDITABLE}
            vals["value"] = _num(vals["value"])
            if action == "correct":
                for k, v in (changes or {}).items():
                    if k in EDITABLE:
                        vals[k] = v
                vals["metric"] = str(vals["metric"] or "").strip().lower()
                vals["note"] = clean(vals["note"])
                vals["cited_text"] = flat(vals["cited_text"]) or None
                if vals["unit"] == "text":
                    vals["value"], vals["value_text"] = None, clean(vals["value_text"])
                else:
                    vals["value_text"] = None
                probs = problems({**vals, "symbol": old["symbol"]}, now=now)
                if probs:
                    raise ReviewError(422, "bad_figure", "Not saved: " + " ".join(probs), probs)
            state, _, doc = await check_quote(conn, vals["source_doc_url"], vals["page"], vals["cited_text"])
            if doc is not None and doc["symbol"] != old["symbol"]:
                raise ReviewError(422, "wrong_report", f"The stored report at that address is {doc['symbol']}'s, not {old['symbol']}'s.")
            if state != "found":
                raise ReviewError(422, "quote_not_found", "Not accepted: " + QUOTE_LABEL[state].lower() + ". A figure becomes a fact only when its quoted "
                                  "text is on that page of the stored report.", [QUOTE_LABEL[state]])
            prior = await conn.fetchrow("SELECT * FROM company_exposure WHERE status = 'verified' AND symbol = $1 AND fy = $2 AND type = $3 AND metric = $4 "
                                        "AND id <> $5 FOR UPDATE", old["symbol"], vals["fy"], vals["type"], vals["metric"], rid)
            if prior is not None:
                why = f"Replaced by figure #{rid}, accepted by {actor}."
                sup = await conn.fetchrow("UPDATE company_exposure SET status = 'superseded', reason = $2, version = version + 1, updated_by = $3, "
                                          "updated_at = now() WHERE id = $1 RETURNING *", prior["id"], why, actor[:200])
                await write_change(conn, prior["id"], "supersede", prior, sup, actor, why)
            new = await conn.fetchrow(
                """UPDATE company_exposure SET fy = $2, type = $3, metric = $4, value = $5, value_text = $6, unit = $7, source_doc_url = $8, page = $9,
                       cited_text = $10, note = $11, quote_check = 'found', source_title = coalesce(source_title, $12), status = 'verified', reason = $13,
                       verified_by = $14, verified_at = now(), version = version + 1, updated_by = $14, updated_at = now()
                   WHERE id = $1 RETURNING *""",
                rid, vals["fy"], vals["type"], vals["metric"], vals["value"], vals["value_text"], vals["unit"], vals["source_doc_url"], vals["page"],
                vals["cited_text"], vals["note"], _source_title(doc), reason, actor[:200])
            await write_change(conn, rid, action, old, new, actor, reason)
            return dict(new), (dict(prior) if prior is not None else None)


# ------------------------------------------------------------------------------------------------ what readers get (D64)
def public_fact(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": r["type"], "typeLabel": TYPES[r["type"]]["label"], "metric": r["metric"], "label": metric_label(r["type"], r["metric"]),
            "value": _num(r["value"]), "valueText": r["value_text"], "unit": r["unit"], "shown": value_text(_num(r["value"]), r["unit"], r["value_text"]),
            "fy": r["fy"], "fyLabel": fy_label(r["fy"]), "line": fact_line(r), "basis": "disclosed", "basisLabel": "Disclosed by the company",
            "source": {"url": r["source_doc_url"], "title": r["source_title"], "page": r["page"], "quote": r["cited_text"]},
            "reviewedAt": _iso(r["verified_at"]), "reviewedBy": "FinLit team"}


def public_default(r: Dict[str, Any]) -> Dict[str, Any]:
    lvl = r["level"]
    return {"type": r["type"], "typeLabel": TYPES[r["type"]]["label"], "metric": r["metric"], "label": metric_label(r["type"], r["metric"]),
            "value": _num(r["value"]), "unit": r["unit"], "shown": value_text(_num(r["value"]), r["unit"]), "line": fact_line({**r, "status": "default"}),
            "basis": "industry default", "basisLabel": DEFAULT_LABEL, "level": lvl, "levelLabel": LEVEL_LABEL.get(lvl, lvl),
            "levelName": r["level_name"] or "All companies", "note": r.get("note") or ""}


async def classification(conn, symbol: str) -> Dict[str, str]:
    row = await conn.fetchrow("SELECT sector, industry, basic_industry FROM company_classification WHERE symbol = $1", symbol)
    return {"sector": (row or {}).get("sector") or "", "industry": (row or {}).get("industry") or "", "basic_industry": (row or {}).get("basic_industry") or ""}


async def company_view(pool, symbol: str) -> Optional[Dict[str, Any]]:
    """GET /api/world/exposure/{symbol}: the company's verified facts (every year, newest first) and, for each type and metric the Stress Lab's
    table gives, its industry default with its label. Never a pending, rejected or replaced figure. None when FinLit does not list the company."""
    sym = symbol.strip().upper()
    if not _SYMBOL.match(sym):
        return None
    async with pool.acquire() as conn:
        name = await company_known(conn, sym)
        if name is None:
            return None
        cls = await classification(conn, sym)
        facts = [dict(r) for r in await conn.fetch(
            "SELECT * FROM company_exposure WHERE symbol = $1 AND status = 'verified' ORDER BY type, metric, fy DESC", sym)]
        defaults = [dict(r) for r in await conn.fetch("SELECT * FROM company_exposure WHERE status = 'default'")]
    chosen, excluded = resolve_defaults(defaults, sector=cls["sector"], industry=cls["industry"], basic=cls["basic_industry"],
                                        excluded=excluded_names())
    have = {(f["type"], f["metric"]) for f in facts}
    return {"symbol": sym, "name": name, "classification": cls,
            "facts": [public_fact(f) for f in facts],
            "defaults": [public_default(d) | {"companyFigure": (k in have)} for k, d in sorted(chosen.items())],
            "excluded": excluded, "excludedLine": EXCLUDED_LINE if excluded else None,
            "types": {k: {"label": v["label"], "line": v["line"]} for k, v in TYPES.items()},
            "labels": {"fact": FACT_LINE, "default": DEFAULT_LINE}, "disclaimer": DISCLAIMER}


async def stress_company(pool, symbol: str) -> Optional[Dict[str, Any]]:
    """The Stress Lab's company figures (D64): {"values": {setting: share 0-1}, "labels": {setting: where}} from the newest verified % figure of
    each setting's metrics, or None when the company has none. Never raises (a database problem leaves the industry values in place)."""
    if pool is None:
        return None
    try:
        async with pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch(
                "SELECT * FROM company_exposure WHERE symbol = $1 AND status = 'verified' AND unit = 'pct' ORDER BY fy DESC, verified_at DESC",
                symbol.strip().upper())]
    except Exception:
        log.warning("company exposure: %s figures not read for the Stress Lab", symbol, exc_info=True)
        return None
    values: Dict[str, float] = {}
    labels: Dict[str, str] = {}
    for setting, keys in STRESS_FROM_FACTS.items():
        for key in keys:
            hit = next((r for r in rows if (r["type"], r["metric"]) == key and r["value"] is not None), None)
            if hit is not None:
                values[setting] = round(float(hit["value"]) / 100, 6)
                labels[setting] = cite_label(hit) + ("" if key == keys[0] else ": revenue from outside India")
                break
    return {"values": values, "labels": labels} if values else None


async def mark_stress_page(pool, symbol: str) -> None:
    """A company's Stress Lab page built before its figures changed is rebuilt on its next visit (served meanwhile, as any page past its age)."""
    try:
        async with pool.acquire() as conn:
            await conn.execute("UPDATE stress_pages SET built_at = least(built_at, now() - make_interval(hours => 48)) WHERE symbol = $1", symbol)
    except Exception:   # nosec B110 - before the Stress Lab's migration: there is no page to rebuild
        pass
