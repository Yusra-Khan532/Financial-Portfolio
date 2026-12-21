"""The unlisted companies' tables (migration 292): the register synced in, figures stored with their source or refused, documents flagged.

A figure is refused (never stored) when it has no value, unit, period or period end, no exact quote, no link, a link whose host is not one of its
source family's hosts (an annual report: only the company's own site), or a company that is not in the register or is listed now. A stored figure is
never changed: a new value for the same company, measure, period and source kind is a new row, the old row superseded (both kept), and the company's
sub-industry and industry documents are flagged ('changed'); a figure for a new period flags them too ('new'), as C1 flags a document whose figures
moved. Nothing is removed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

from .. import jsonx

HERE = Path(__file__).resolve().parent
REGISTER = HERE / "register.json"

OWNERSHIP = ("private", "foreign_owned", "government", "cooperative", "subsidiary_of_listed_group", "ipo_candidate", "not_checked")
OWNERSHIP_WORDS = {"private": "privately held", "foreign_owned": "foreign-owned", "government": "government-owned", "cooperative": "a cooperative",
                   "subsidiary_of_listed_group": "part of a listed group", "ipo_candidate": "has filed to list", "not_checked": "ownership not yet checked"}

# The hosts each source kind may come from (the plan's A12 list; free official sources only). A host matches itself and its subdomains.
# Rating agencies are SEBI-registered "regulated disclosure" hosts, allowed for an unlisted company's reported figures only.
HOSTS: Dict[str, Tuple[str, ...]] = {
    "listed_debt_results": ("bseindia.com", "nseindia.com"),
    "offer_document": ("sebi.gov.in", "bseindia.com", "nseindia.com"),
    "regulator_table": ("rbi.org.in", "irdai.gov.in", "trai.gov.in", "sebi.gov.in", "ppac.gov.in", "pngrb.gov.in", "cea.nic.in", "grid-india.in",
                        "gov.in", "nic.in"),
    "industry_body": ("amfiindia.com", "siam.in", "fada.in", "acma.in", "pharmexcil.com", "nasscom.in", "gicouncil.in", "lifeinscouncil.org"),
    "mca_master": ("mca.gov.in",),
    "rating_rationale": ("crisil.com", "crisilratings.com", "icra.in", "careratings.com", "careedge.in", "indiaratings.co.in", "acuite.in",
                         "infomerics.com", "brickworkratings.com"),
    "annual_report": (),            # only the company's own site (unlisted_company.website)
}
# Measures an unlisted company never gets: it has no share price, so no market value, P/E, P/B, yield or share return is ever stored for it.
PRICE_WORDS = {"pe", "pb", "mcap", "marketcap", "price", "ev", "evebitda"}
PRICE_PAIRS = (("market", "value"), ("market", "cap"), ("dividend", "yield"), ("share", "return"), ("stock", "return"), ("total", "return"),
               ("price", "return"))


def price_measure(measure: str) -> bool:
    w = re.split(r"[^a-z0-9]+", (measure or "").lower())
    return bool(PRICE_WORDS.intersection(w)) or any(a in w and b in w for a, b in PRICE_PAIRS)


@dataclass
class Figure:
    company: str                     # the register key
    measure: str
    label: str
    period: str
    period_end: date
    value: Any
    unit: str
    source_kind: str
    source_name: str
    link: str
    quote: str
    reader: str
    page: Optional[int] = None
    source_sha: Optional[str] = None
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def norm(name: Any) -> str:
    """A name for matching: lower case, '&' as 'and', punctuation dropped, and the legal-form words (Limited, Ltd, Private, Pvt, The) left out."""
    s = str(name or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(w for w in s.split() if w not in ("limited", "ltd", "private", "pvt", "the", "co", "company", "india"))


def site_url(site: Optional[str]) -> Optional[str]:
    """A company's own site as A12a's files give it ("site": a bare domain or a URL) or as "website": always a URL, or None."""
    s = (site or "").strip()
    if not s:
        return None
    return s if re.match(r"https?://", s, re.I) else "https://" + s.lstrip("/")


# Brickwork Ratings' rationales are served from bcrisp.in, not brickworkratings.com (A3-auto checked all 32 links on brickworkratings.com, 21 Dec
# 2026). That host is allowed for a rating rationale only, only over https, and only at the rationale page itself: nothing else on bcrisp.in.
BRICKWORK_RATIONALE = re.compile(r"^/BLRHTML/HTMLDocument/ViewRatingRationale(?:Initial|Review)$")


def brickwork_rationale(link: str) -> bool:
    """A Brickwork rationale page: https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationale{Initial,Review}?id=<id>, nothing else."""
    u = urlsplit(link or "")
    return (u.scheme == "https" and (u.hostname or "").lower() == "bcrisp.in" and bool(BRICKWORK_RATIONALE.match(u.path))
            and bool(re.fullmatch(r"id=[A-Za-z0-9_\-]+", u.query or "")))


def host_ok(link: str, kind: str, website: Optional[str] = None) -> bool:
    if kind == "rating_rationale" and brickwork_rationale(link):
        return True
    host = (urlsplit(link).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    allowed = HOSTS.get(kind, ())
    if kind == "annual_report":
        own = (urlsplit(website or "").hostname or "").lower()
        own = own[4:] if own.startswith("www.") else own
        allowed = (own,) if own else ()
    return bool(host) and any(host == h or host.endswith("." + h) for h in allowed)


def refusal(f: Figure, company: Optional[Dict[str, Any]]) -> Optional[str]:
    """Why this figure may not be stored, in words; None when it may."""
    if company is None:
        return f"{f.company}: not in the register"
    if company.get("status") == "listed":
        return f"{f.company}: listed now ({company.get('listed_symbol')}); its figures come from its own filings, not this table"
    if price_measure(f.measure):
        return f"{f.measure}: an unlisted company has no share price, so no price-based figure is stored"
    try:
        v = Decimal(str(f.value))
        if not v.is_finite():
            raise InvalidOperation
    except (InvalidOperation, ValueError, TypeError):
        return f"{f.company} {f.measure}: no value"
    for name in ("measure", "label", "period", "unit", "source_name", "reader"):
        if not str(getattr(f, name) or "").strip():
            return f"{f.company} {f.measure}: no {name}"
    if not isinstance(f.period_end, date):
        return f"{f.company} {f.measure}: no period end"
    if len((f.quote or "").strip()) < 3:
        return f"{f.company} {f.measure}: no quote from the source"
    if f.source_kind not in HOSTS:
        return f"{f.company} {f.measure}: unknown source kind {f.source_kind!r}"
    if not re.match(r"https?://", f.link or ""):
        return f"{f.company} {f.measure}: no link"
    if not host_ok(f.link, f.source_kind, company.get("website")):
        return f"{f.company} {f.measure}: {urlsplit(f.link).hostname} is not a {f.source_kind} host"
    return None


# ---------- the register ----------
@lru_cache(maxsize=1)
def _places() -> Dict[str, Tuple[str, str]]:
    """NSE basic industry name -> (its industry name, its sub-industry doc id), from the same file and rule as the Learn tree (learn/tree.py)."""
    from ..learn import tree
    rows, _ = tree.nse_rows()
    out: Dict[str, Tuple[str, str]] = {}
    for r in rows:
        s, i, b = r["sector"].strip(), r["industry"].strip(), r["basic_industry"].strip()
        out[b] = (i, f"A-B-{tree.slug(s)}--{tree.slug(i)}--{tree.slug(b)}")
    return out


def place(basic_industry: str) -> Tuple[str, str]:
    """(industry, sub-industry doc id) of an NSE basic industry; ValueError for a name FinLit's taxonomy does not hold."""
    p = _places().get((basic_industry or "").strip())
    if p is None:
        raise ValueError(f"{basic_industry!r} is not an NSE basic industry in finlit/data/nse_classification.json")
    return p


def industry_doc(sub_doc_id: str) -> str:
    """'A-B-s--i--b' -> 'A-I-s--i' (the sub-industry document's industry)."""
    parts = sub_doc_id[4:].split("--")
    return "A-I-" + "--".join(parts[:2]) if sub_doc_id.startswith("A-B-") and len(parts) == 3 else sub_doc_id


def load_register(path: Path = REGISTER) -> Dict[str, Any]:
    data = jsonx.loads(path.read_text(encoding="utf-8"))
    keys = set()
    for c in data["companies"]:
        if c["key"] in keys:
            raise ValueError(f"register: {c['key']} twice")
        keys.add(c["key"])
        bad = [o for o in c.get("ownership") or [] if o not in OWNERSHIP]
        if bad or not c.get("ownership"):
            raise ValueError(f"register: {c['key']} ownership {c.get('ownership')}")
        place(c["basic_industry"])
    return data


def source_names(register: Dict[str, Any], family: str) -> Dict[str, str]:
    """norm(name as the source writes it) -> register key, for one source family."""
    out: Dict[str, str] = {}
    for c in register["companies"]:
        for n in (c.get("source_names") or {}).get(family, []):
            out[norm(n)] = c["key"]
    return out


def listed_for(register: Dict[str, Any], family: str, listed: Dict[str, str]) -> Dict[str, str]:
    """FinLit's listed names (norm(name) -> symbol) plus the names this source family uses for listed companies (register "listed_names"), each
    counted only when its company is in the listed universe now: so a listed fund house's row is counted as listed, not as unmatched."""
    out = dict(listed)
    for source_name, legal in ((register.get("listed_names") or {}).get(family) or {}).items():
        sym = listed.get(norm(legal))
        if sym:
            out[norm(source_name)] = sym
    return out


async def sync_companies(pool, companies: Iterable[Dict[str, Any]], basis: str, overwrite_files: bool = False) -> int:
    """Upsert companies. A row a per-industry file wrote (basis 'file:...') is never overwritten by the editor's register (the file has sources)."""
    n = 0
    async with pool.acquire() as conn:
        for c in companies:
            industry, doc_id = place(c["basic_industry"])
            st = await conn.execute(
                "INSERT INTO unlisted_company (key, name, cin, basic_industry, industry, doc_id, ownership, parent, what, aliases, website, basis) "
                "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) "
                "ON CONFLICT (key) DO UPDATE SET name = EXCLUDED.name, cin = coalesce(EXCLUDED.cin, unlisted_company.cin), "
                "basic_industry = EXCLUDED.basic_industry, industry = EXCLUDED.industry, doc_id = EXCLUDED.doc_id, ownership = EXCLUDED.ownership, "
                "parent = EXCLUDED.parent, what = EXCLUDED.what, aliases = EXCLUDED.aliases, website = coalesce(EXCLUDED.website, unlisted_company.website), "
                "basis = EXCLUDED.basis, updated_at = now() "
                "WHERE $13 OR unlisted_company.basis NOT LIKE 'file:%' OR EXCLUDED.basis LIKE 'file:%'",
                c["key"], c["name"], c.get("cin"), c["basic_industry"], industry, doc_id, list(c["ownership"]), c.get("parent"),
                c.get("what") or "", list(c.get("aliases") or []), site_url(c.get("website") or c.get("site")), basis, overwrite_files)
            n += st.endswith(" 1")
    return n


async def set_cins(pool, cins: Dict[str, str]) -> int:
    """A CIN printed in an official source (an offer document's first page) for a company that has none yet; one already held is never
    changed here (a per-industry file can correct it)."""
    n = 0
    async with pool.acquire() as conn:
        for key, c in cins.items():
            if re.fullmatch(r"[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}", c or ""):
                st = await conn.execute("UPDATE unlisted_company SET cin = $2, updated_at = now() WHERE key = $1 AND cin IS NULL", key, c)
                n += st.endswith(" 1")
    return n


async def mark_listed(pool) -> Dict[str, List[str]]:
    """Compare every company's name with FinLit's listed universe (companies.name): one that is listed now is marked listed with its symbol and is
    never shown as unlisted; one marked listed that the universe no longer holds goes back to unlisted. Measured each run, never assumed."""
    async with pool.acquire() as conn:
        listed: Dict[str, str] = {}
        for r in await conn.fetch("SELECT symbol, name FROM companies"):
            listed.setdefault(norm(r["name"]), r["symbol"])
        rows = await conn.fetch("SELECT key, name, status, listed_symbol FROM unlisted_company WHERE status IN ('unlisted', 'listed')")
        now_listed, back = [], []
        for r in rows:
            sym = listed.get(norm(r["name"]))
            if sym and (r["status"] != "listed" or r["listed_symbol"] != sym):
                await conn.execute("UPDATE unlisted_company SET status = 'listed', listed_symbol = $2, updated_at = now() WHERE key = $1", r["key"], sym)
                now_listed.append(f"{r['key']}={sym}")
            elif not sym and r["status"] == "listed":
                await conn.execute("UPDATE unlisted_company SET status = 'unlisted', listed_symbol = NULL, updated_at = now() WHERE key = $1", r["key"])
                back.append(r["key"])
    return {"listed": now_listed, "unlisted_again": back}


# ---------- figures ----------
async def put_figures(pool, figures: Sequence[Figure]) -> Dict[str, Any]:
    """Store each figure or refuse it (with the reason). Returns {stored, same, changed, refused: [why]}; each figure in its own transaction."""
    out: Dict[str, Any] = {"stored": 0, "same": 0, "changed": 0, "refused": []}
    async with pool.acquire() as conn:
        companies = {r["key"]: dict(r) for r in await conn.fetch("SELECT key, status, listed_symbol, website, doc_id FROM unlisted_company")}
        for f in figures:
            co = companies.get(f.company)
            why = refusal(f, co)
            if why:
                out["refused"].append(why)
                continue
            value = Decimal(str(f.value))
            async with conn.transaction():
                cur = await conn.fetchrow(
                    "SELECT id, value FROM unlisted_figure WHERE company = $1 AND measure = $2 AND period_end = $3 AND source_kind = $4 "
                    "AND superseded_at IS NULL FOR UPDATE", f.company, f.measure, f.period_end, f.source_kind)
                if cur is not None and Decimal(cur["value"]) == value:
                    out["same"] += 1
                    continue
                newest = await conn.fetchval("SELECT max(period_end) FROM unlisted_figure WHERE company = $1 AND measure = $2 AND superseded_at IS NULL",
                                             f.company, f.measure)
                if cur is not None:
                    await conn.execute("UPDATE unlisted_figure SET superseded_at = now() WHERE id = $1", cur["id"])
                fid = await conn.fetchval(
                    "INSERT INTO unlisted_figure (company, measure, label, period, period_end, value, unit, source_kind, source_name, link, page, quote, "
                    "source_sha, reader, fetched_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15) RETURNING id",
                    f.company, f.measure, f.label, f.period, f.period_end, value, f.unit, f.source_kind, f.source_name, f.link, f.page,
                    f.quote.strip(), f.source_sha, f.reader, f.fetched_at)
                # The documents show each measure's newest period: a changed value, or a period at least as new as any held, moves them; an older
                # period read for history (AMFI's earlier quarters) does not.
                moves = cur is not None or newest is None or f.period_end >= newest
                sub = co["doc_id"]
                for doc in (dict.fromkeys((sub, industry_doc(sub))) if moves else ()):
                    await conn.execute(
                        "INSERT INTO unlisted_flag (doc_id, company, measure, period, kind, old_value, new_value, figure_id) "
                        "VALUES ($1,$2,$3,$4,$5,$6,$7,$8)", doc, f.company, f.measure, f.period, "changed" if cur is not None else "new",
                        cur["value"] if cur is not None else None, value, fid)
                out["changed" if cur is not None else "stored"] += 1
    return out


TOTAL_KINDS = ("listed_debt_results", "offer_document", "regulator_table", "industry_body", "mca_master")


async def put_totals(pool, doc_id: str, totals: Sequence[Figure]) -> Dict[str, Any]:
    """An industry's official counts and totals (a per-industry file's "totals"): the same refusals as a company figure (Figure.company is unused),
    official hosts only (no annual report, no rating agency). Never changed in place: a new value supersedes the row, both kept."""
    out: Dict[str, Any] = {"stored": 0, "same": 0, "changed": 0, "refused": []}
    async with pool.acquire() as conn:
        for t in totals:
            why = refusal(t, {"status": "unlisted"})
            if not why and t.source_kind not in TOTAL_KINDS:
                why = f"{t.measure}: an industry total comes from a regulator, an industry body, an exchange or MCA, not {t.source_kind}"
            if why:
                out["refused"].append(why.replace(f"{t.company}: ", "").replace(f"{t.company} ", ""))
                continue
            value = Decimal(str(t.value))
            async with conn.transaction():
                cur = await conn.fetchrow("SELECT id, value FROM unlisted_industry_total WHERE doc_id = $1 AND measure = $2 AND period_end = $3 "
                                          "AND source_kind = $4 AND superseded_at IS NULL FOR UPDATE", doc_id, t.measure, t.period_end, t.source_kind)
                if cur is not None and Decimal(cur["value"]) == value:
                    out["same"] += 1
                    continue
                if cur is not None:
                    await conn.execute("UPDATE unlisted_industry_total SET superseded_at = now() WHERE id = $1", cur["id"])
                await conn.execute(
                    "INSERT INTO unlisted_industry_total (doc_id, measure, label, period, period_end, value, unit, source_kind, source_name, link, page, "
                    "quote, source_sha, reader, fetched_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)",
                    doc_id, t.measure, t.label, t.period, t.period_end, value, t.unit, t.source_kind, t.source_name, t.link, t.page, t.quote.strip(),
                    t.source_sha, t.reader, t.fetched_at)
                out["changed" if cur is not None else "stored"] += 1
    return out


async def totals_for_doc(pool, doc_id: str) -> List[Dict[str, Any]]:
    """The document's official industry counts and totals, newest current per measure and source kind."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT DISTINCT ON (measure, source_kind) * FROM unlisted_industry_total WHERE doc_id = $1 AND superseded_at IS NULL "
                                "ORDER BY measure, source_kind, period_end DESC", doc_id)
    return [figure_json(r) for r in rows]


async def record_family(pool, family: str, rhythm: str, state: str, why: Optional[str] = None, *, ok: bool = False, period: Optional[str] = None,
                        link: Optional[str] = None, sha: Optional[str] = None, figures: Optional[int] = None, companies: Optional[int] = None,
                        unmatched: Optional[List[str]] = None) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO unlisted_source (family, rhythm, state, why, last_try, last_ok, last_period, last_link, last_sha, figures, companies, unmatched) "
            "VALUES ($1,$2,$3,$4, now(), CASE WHEN $5 THEN now() END, $6,$7,$8, coalesce($9, 0), coalesce($10, 0), coalesce($11, '{}'::text[])) "
            "ON CONFLICT (family) DO UPDATE SET rhythm = EXCLUDED.rhythm, state = EXCLUDED.state, why = EXCLUDED.why, last_try = now(), "
            "last_ok = CASE WHEN $5 THEN now() ELSE unlisted_source.last_ok END, "
            "last_period = coalesce($6, unlisted_source.last_period), last_link = coalesce($7, unlisted_source.last_link), "
            "last_sha = coalesce($8, unlisted_source.last_sha), figures = coalesce($9, unlisted_source.figures), "
            "companies = coalesce($10, unlisted_source.companies), unmatched = coalesce($11, unlisted_source.unmatched), updated_at = now()",
            family, rhythm, state, why, ok, period, link, sha, figures, companies, unmatched)


async def family_state(pool, family: str) -> Optional[Dict[str, Any]]:
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM unlisted_source WHERE family = $1", family)
    return dict(r) if r else None


# ---------- reading ----------
def figure_json(r: Any) -> Dict[str, Any]:
    return {"measure": r["measure"], "label": r["label"], "period": r["period"], "period_end": r["period_end"].isoformat(), "value": float(r["value"]),
            "unit": r["unit"], "source_kind": r["source_kind"], "source": r["source_name"], "link": r["link"], "page": r["page"], "quote": r["quote"],
            "fetched_at": r["fetched_at"].isoformat()}


async def figures_for_doc(pool, doc_id: str) -> List[Dict[str, Any]]:
    """The unlisted companies of a sub-industry or industry document, each with its newest current figure per measure and source kind (what the deep
    report fact builder reads; the per-industry file stays its fallback). Companies listed now are left out."""
    async with pool.acquire() as conn:
        cos = [c for c in await conn.fetch("SELECT * FROM unlisted_company WHERE status = 'unlisted' ORDER BY name")
               if doc_id in (c["doc_id"], industry_doc(c["doc_id"]))]
        figs = await conn.fetch("SELECT DISTINCT ON (company, measure, source_kind) * FROM unlisted_figure WHERE superseded_at IS NULL AND company = ANY($1) "
                                "ORDER BY company, measure, source_kind, period_end DESC", [c["key"] for c in cos])
    by: Dict[str, List[Dict[str, Any]]] = {}
    for f in figs:
        by.setdefault(f["company"], []).append(figure_json(f))
    return [{"key": c["key"], "name": c["name"], "cin": c["cin"], "industry": c["industry"], "basic_industry": c["basic_industry"], "doc_id": c["doc_id"],
             "ownership": list(c["ownership"]), "parent": c["parent"], "what": c["what"], "aliases": list(c["aliases"]), "listed": False,
             "basis": c["basis"], "figures": by.get(c["key"], [])} for c in cos]


async def coverage(pool) -> Dict[str, Any]:
    """Counts for the scorecard and A8's coverage table: companies, figures, families and their freshness."""
    async with pool.acquire() as conn:
        cos = await conn.fetchrow("SELECT count(*) FILTER (WHERE status = 'unlisted') AS unlisted, count(*) FILTER (WHERE status = 'listed') AS listed_now, "
                                  "count(DISTINCT doc_id) FILTER (WHERE status = 'unlisted') AS docs FROM unlisted_company")
        figs = await conn.fetchrow("SELECT count(*) FILTER (WHERE superseded_at IS NULL) AS current, count(*) AS all_rows, "
                                   "count(DISTINCT company) FILTER (WHERE superseded_at IS NULL) AS with_figures, max(period_end) AS newest "
                                   "FROM unlisted_figure")
        fams = await conn.fetch("SELECT family, rhythm, state, why, last_try, last_ok, last_period, figures, companies, cardinality(unmatched) AS unmatched "
                                "FROM unlisted_source ORDER BY family")
        flags = await conn.fetchval("SELECT count(*) FROM unlisted_flag WHERE cleared_at IS NULL")
        totals = await conn.fetchval("SELECT count(*) FROM unlisted_industry_total WHERE superseded_at IS NULL")
    return {"companies": cos["unlisted"], "listed_now": cos["listed_now"], "documents": cos["docs"], "figures": figs["current"],
            "figure_rows": figs["all_rows"], "companies_with_figures": figs["with_figures"],
            "newest_period_end": figs["newest"].isoformat() if figs["newest"] else None, "open_flags": flags, "industry_totals": totals,
            "families": [{**{k: v for k, v in dict(f).items() if k not in ("last_try", "last_ok")},
                          "last_try": f["last_try"].isoformat() if f["last_try"] else None,
                          "last_ok": f["last_ok"].isoformat() if f["last_ok"] else None} for f in fams]}


def coverage_lines(c: Dict[str, Any]) -> List[str]:
    """The scorecard's and A8's lines for the unlisted companies (from coverage()). Pure: tested."""
    fams = c.get("families") or []
    read = [f for f in fams if f.get("state") not in ("not_built",)]
    fresh = [f for f in read if f.get("state") in ("ok", "partial")]
    newest = c.get("newest_period_end")
    return [f"Unlisted companies: {c.get('companies', 0)} in {c.get('documents', 0)} industry documents, {c.get('companies_with_figures', 0)} with "
            f"reported figures ({c.get('figures', 0)} current figures" + (f", newest period ending {newest}" if newest else "") + ").",
            f"Unlisted sources: {len(fresh)} of {len(read)} read families answered at their last read; {len(fams) - len(read)} "
            f"{'family' if len(fams) - len(read) == 1 else 'families'} not built yet (each with its reason, docs/finlit-ai/UNLISTED.md)." if fams else "Unlisted sources: not read yet."]
