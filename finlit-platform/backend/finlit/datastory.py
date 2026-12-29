"""FinLit's monthly data stories (task #787, search plan Phase 6 and M7): one dated page a month built from FinLit's own stored figures, with the method,
the sources and a downloadable table. They describe and never advise.

Story 1 (December 2026): debt-free listed companies in India by sector.

How the figures are made (one light, read-only query, no job):
  * One row per company from `scores` (model v1), the same row the screener uses: the consolidated statement first, then the latest. Its `metrics`
    hold the latest annual balance sheet's borrowings and equity (screener/compute.py), so the story and the screener's "Total borrowings" agree.
  * The sector is the NSE macro sector of FinLit's classification (`company_classification`, else the one stored with the score).
  * Banks and other lenders are left out and counted: borrowing is their raw material, so "debt-free" means nothing for them (snapshot.NOT_FOR_LENDERS).
  * A company with no stored balance sheet (no equity figure) is left out and counted.
  * Debt-free: the latest annual balance sheet lists no borrowings (0). screener/compute.py reads a balance sheet that lists none as 0.
The figures are worked out once, on the first read in the month, and kept in table `data_stories` (migration 280), so the page, its CSV, its
Markdown copy and anything a journalist quotes stay the same all month. Nothing is deleted: a later story is a new address and a new row.

Public, read-only, the same for everyone (Cache-Control public):
    GET /api/data-stories                 the stories, newest first (title, address, month, the day the figures were read once they exist)
    GET /api/data-stories/{slug}          one story: its texts and figures (503 "preparing" while no company has stored figures)
    GET /api/data-stories/{slug}.csv      the sector table as CSV (with the size table and the method underneath)
Crawler page: /research/data/<slug> (seo.render_data_story), in the sitemap and with its Markdown copy (/research/data/<slug>.md).
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from fastapi import APIRouter, Request, Response

from . import sizes

log = logging.getLogger("finlit.datastory")
router = APIRouter()

BASE_PATH = "research/data"
NOT_CLASSIFIED = "Not classified"
SMALL_GROUP = 20          # a sector with fewer companies than this is shown, but not named as the highest or lowest share (a few companies swing it)
AUTHOR = "FinLit Ventures"
DISCLAIMER = ("Describes listed companies from their filed balance sheets; not a recommendation. Information only, not investment advice. "
              "FinLit Ventures is not registered with SEBI or AMFI.")
HEADERS = {"Cache-Control": "public, max-age=3600, stale-while-revalidate=600"}
CLASSIFICATION = ("NSE Indices, Industry Classification Structure (July 2023)",
                  "https://www.niftyindices.com/docs/default-source/default-document-library/industry-classification/nse-indices_industry-classification-structure-2023-07.pdf")
SOURCES = (("Annual balance sheets filed by each company with the stock exchanges", "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"),
           ("BSE Limited, corporate filings", "https://www.bseindia.com/corporates/Comp_Resultsnew.aspx"),
           CLASSIFICATION)


@dataclass(frozen=True)
class Story:
    slug: str
    month: str               # "2026-12": the month the figures belong to
    month_text: str          # "December 2026"
    title: str               # the page's H1
    seo_title: str           # the <title>, before " | FinLit"
    description: str         # meta description, 160 characters or fewer
    dek: str                 # one line under the title

    @property
    def path(self) -> str:
        return f"{BASE_PATH}/{self.slug}"


STORIES: Tuple[Story, ...] = (
    Story(slug="debt-free-listed-companies-india-december-2026", month="2026-12", month_text="December 2026",
          title="Debt-free listed companies in India by sector, December 2026",
          seo_title="Debt-Free Listed Companies in India by Sector, Dec 2026",
          description="How many listed Indian companies report no borrowings on their latest annual balance sheet, by sector and size. FinLit's own data, December 2026.",
          dek="How many listed Indian companies outside banking and lending report no borrowings on their latest annual balance sheet, sector by sector."),
)
# Task #913: what the list page says about every story, on the page (frontend/src/datastory/api.ts, the same words) and to crawlers.
OPENING = ("FinLit's data stories are dated pages of original figures on listed Indian companies, made once a month. "
           "Each one answers a question from the company filings FinLit stores, and gives "
           "its method, its sources and its tables as a CSV file. They describe; they never advise.")
HOW_HEADING = "How a story is made"
HOW = (
    "The figures come from what listed companies file with the stock exchanges, as FinLit stores it. "
    "The method on each story says which figures it uses and which companies it leaves out.",
    "The figures are read once and stay fixed for the story's month, so a quoted figure still matches the page. "
    "Each story shows the day they were read.",
    "The tables can be downloaded as a CSV file. "
    "A story is free to quote with a link to it, citing FinLit Ventures and the date the figures were read.",
)

BY_SLUG: Dict[str, Story] = {s.slug: s for s in STORIES}

# The one query: a company's latest score row (the screener's choice of row) with four figures and its sector. Read-only.
ROWS_SQL = """
SELECT DISTINCT ON (s.symbol) s.symbol,
       COALESCE(NULLIF(cc.macro_sector, ''), NULLIF(s.macro_sector, '')) AS sector,
       s.metrics ->> 'is_bank' AS is_bank, s.metrics ->> 'borrowings' AS borrowings, s.metrics ->> 'equity' AS equity,
       s.metrics ->> 'market_cap' AS market_cap, s.metrics ->> 'ax_fy' AS fy
FROM scores s LEFT JOIN company_classification cc ON cc.symbol = s.symbol
WHERE s.model = 'v1' AND s.metrics IS NOT NULL
ORDER BY s.symbol, (s.statement = 'consolidated') DESC, s.updated_at DESC
"""


def _f(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def share(part: int, whole: int) -> Optional[float]:
    """Percent with one decimal; None for an empty group."""
    return round(part * 100.0 / whole, 1) if whole else None


def tabulate(rows: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """The story's figures from the query's rows (pure, so the test checks them on made-up rows).
    Returns {counted, debtFree, share, lenders, noBalanceSheet, sectors: [...], sizes: [...], years: [...]}."""
    counted = free = lenders = no_bs = 0
    by_sector: Dict[str, List[int]] = {}
    by_size: Dict[str, List[int]] = {}
    years: Dict[str, int] = {}
    for r in rows:
        if (_f(r.get("is_bank")) or 0.0) >= 1.0:
            lenders += 1
            continue
        debt, equity = _f(r.get("borrowings")), _f(r.get("equity"))
        if debt is None or equity is None:
            no_bs += 1
            continue
        is_free = debt <= 0.0
        counted += 1
        free += is_free
        sec = (r.get("sector") or "").strip() or NOT_CLASSIFIED
        cell = by_sector.setdefault(sec, [0, 0])
        cell[0] += 1
        cell[1] += is_free
        size = sizes.size_of(r.get("market_cap")) or sizes.NOT_KNOWN
        cell = by_size.setdefault(size, [0, 0])
        cell[0] += 1
        cell[1] += is_free
        fy = (str(r.get("fy") or "").strip()) or "Not known"
        years[fy] = years.get(fy, 0) + 1
    sectors = [{"sector": k, "companies": n, "debtFree": d, "share": share(d, n), "small": n < SMALL_GROUP}
               for k, (n, d) in by_sector.items()]
    # Largest share first; ties by more companies, then by name. "Not classified" always last.
    sectors.sort(key=lambda x: (x["sector"] == NOT_CLASSIFIED, -(x["share"] or 0.0), -x["companies"], x["sector"]))
    size_rows = [{"size": sizes.LABEL.get(k, k), "range": sizes.RANGE.get(k, "no market value stored"), "companies": by_size[k][0],
                  "debtFree": by_size[k][1], "share": share(by_size[k][1], by_size[k][0])}
                 for k in (*sizes.SIZES, sizes.NOT_KNOWN) if k in by_size]
    year_rows = sorted(({"year": y, "companies": n} for y, n in years.items()), key=lambda x: (-x["companies"], x["year"]))
    return {"counted": counted, "debtFree": free, "share": share(free, counted), "lenders": lenders, "noBalanceSheet": no_bs,
            "sectors": sectors, "sizes": size_rows, "years": year_rows}


def extremes(fig: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """The sectors (of SMALL_GROUP companies or more, classified) with the highest and the lowest share."""
    big = [s for s in fig.get("sectors") or [] if not s["small"] and s["sector"] != NOT_CLASSIFIED and s["share"] is not None]
    if len(big) < 2:
        return None, None
    return big[0], big[-1]


def _pct(v: Optional[float]) -> str:
    return "–" if v is None else f"{v:.1f}%"


def _n(v: int) -> str:
    return f"{v:,}"


def day_text(d: date) -> str:
    return f"{d.day} {d.strftime('%B')} {d.year}"


def texts(story: Story, fig: Dict[str, Any], read_on: date) -> Dict[str, Any]:
    """Every sentence the page, the crawler HTML, the Markdown copy and the CSV share. Describes; never advises."""
    hi, lo = extremes(fig)
    lead = [f"Of the {_n(fig['counted'])} listed Indian companies outside banking and lending whose latest annual balance sheet FinLit has stored, "
            f"{_n(fig['debtFree'])} ({_pct(fig['share'])}) reported no borrowings, as read on {day_text(read_on)}."]
    if hi and lo:
        lead.append(f"Among sectors with at least {SMALL_GROUP} companies, the share was highest in {hi['sector']} ({_pct(hi['share'])}, "
                    f"{_n(hi['debtFree'])} of {_n(hi['companies'])}) and lowest in {lo['sector']} ({_pct(lo['share'])}, {_n(lo['debtFree'])} of {_n(lo['companies'])}).")
    big = [s for s in fig["sizes"] if s["size"] != sizes.NOT_KNOWN]
    if big:
        lead.append("By company size: " + "; ".join(f"{s['size']} {_pct(s['share'])} ({_n(s['debtFree'])} of {_n(s['companies'])})" for s in big) + ".")
    top_year = fig["years"][0] if fig.get("years") else None
    method = [
        "Debt-free here means the company's latest annual balance sheet lists no borrowings, long-term or short-term, as the company reports them.",
        "One row per company: its consolidated figures where it files them, else its standalone figures. It is the same row, and the same "
        "borrowings figure, that FinLit's stock screener shows as Total borrowings.",
        f"Banks and other lenders ({_n(fig['lenders'])} companies) are left out, because borrowing is the raw material of their business. "
        f"Companies with no annual balance sheet stored ({_n(fig['noBalanceSheet'])}) are left out too.",
        "Sectors are the 12 macro sectors of NSE Indices' industry classification, as FinLit applies it to each company; "
        f"companies it has not classified are shown as \"{NOT_CLASSIFIED}\". Company size uses the site's rule: {sizes.RULE_TEXT}.",
        f"The figures were read once from FinLit's stored data on {day_text(read_on)} and stay fixed for {story.month_text}."
        + (f" The latest annual year differs by company; the most common is {top_year['year']} ({_n(top_year['companies'])} companies)." if top_year else ""),
        f"Sectors with fewer than {SMALL_GROUP} companies are listed but not named as the highest or lowest, because a few companies swing their share.",
    ]
    return {"lead": lead, "method": method, "disclaimer": DISCLAIMER, "sources": [{"title": t, "url": u} for t, u in SOURCES]}


def csv_text(story: Story, fig: Dict[str, Any], read_on: date) -> str:
    """The sector table, then the size table and the method, as CSV (UTF-8, comma-separated, a header row per table)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["sector", "companies_counted", "debt_free", "debt_free_share_pct"])
    for s in fig["sectors"]:
        w.writerow([s["sector"], s["companies"], s["debtFree"], "" if s["share"] is None else f"{s['share']:.1f}"])
    w.writerow(["All sectors", fig["counted"], fig["debtFree"], "" if fig["share"] is None else f"{fig['share']:.1f}"])
    w.writerow([])
    w.writerow(["company_size", "companies_counted", "debt_free", "debt_free_share_pct"])
    for s in fig["sizes"]:
        w.writerow([s["size"], s["companies"], s["debtFree"], "" if s["share"] is None else f"{s['share']:.1f}"])
    w.writerow([])
    w.writerow(["note", "text"])
    w.writerow(["title", story.title])
    w.writerow(["figures_read_on", read_on.isoformat()])
    w.writerow(["lenders_left_out", fig["lenders"]])
    w.writerow(["no_balance_sheet_left_out", fig["noBalanceSheet"]])
    for line in texts(story, fig, read_on)["method"]:
        w.writerow(["method", line])
    w.writerow(["source", f"FinLit Ventures, https://finlitventures.com/{story.path}"])
    w.writerow(["disclaimer", DISCLAIMER])
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------------------------- stored figures

_locks: Dict[str, asyncio.Lock] = {}


async def figures(store, story: Story) -> Optional[Tuple[Dict[str, Any], date]]:
    """The story's figures and the day they were read: the stored copy, else worked out now (one query) and stored. None while no company has
    stored figures (a new or empty database): nothing is stored, so the first real read fixes them."""
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT computed_at, figures FROM data_stories WHERE slug = $1", story.slug)
    if row:
        fig = row["figures"]
        return (json.loads(fig) if isinstance(fig, str) else fig), row["computed_at"].astimezone(timezone.utc).date()
    lock = _locks.setdefault(story.slug, asyncio.Lock())
    async with lock:                     # one read at a time in this process; ON CONFLICT keeps the first copy if two processes race
        async with store.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT computed_at, figures FROM data_stories WHERE slug = $1", story.slug)
            if row:
                fig = row["figures"]
                return (json.loads(fig) if isinstance(fig, str) else fig), row["computed_at"].astimezone(timezone.utc).date()
            rows = [dict(r) for r in await conn.fetch(ROWS_SQL)]
            fig = tabulate(rows)
            if fig["counted"] == 0:
                return None
            got = await conn.fetchrow("INSERT INTO data_stories(slug, computed_at, figures) VALUES ($1, now(), $2::jsonb) ON CONFLICT (slug) DO NOTHING "
                                      "RETURNING computed_at", story.slug, json.dumps(fig))
            if got is None:              # another process stored it first: theirs is the copy
                row = await conn.fetchrow("SELECT computed_at, figures FROM data_stories WHERE slug = $1", story.slug)
                f2 = row["figures"]
                return (json.loads(f2) if isinstance(f2, str) else f2), row["computed_at"].astimezone(timezone.utc).date()
            log.info("data story %s: figures read (%d companies)", story.slug, fig["counted"])
            return fig, got["computed_at"].astimezone(timezone.utc).date()


async def read_days(store) -> Dict[str, date]:
    """slug -> the day its figures were read, for the stories that have them (the sitemap's lastmod and the list)."""
    async with store.pool.acquire() as conn:
        return {r["slug"]: r["computed_at"].astimezone(timezone.utc).date() for r in await conn.fetch("SELECT slug, computed_at FROM data_stories")}


def payload(story: Story, fig: Dict[str, Any], read_on: date) -> Dict[str, Any]:
    return {"slug": story.slug, "path": "/" + story.path, "month": story.month, "monthText": story.month_text, "title": story.title,
            "dek": story.dek, "description": story.description, "author": AUTHOR, "readOn": read_on.isoformat(), "figures": fig,
            "csv": f"/api/data-stories/{story.slug}.csv", "markdown": f"/{story.path}.md", **texts(story, fig, read_on)}


@router.get("/api/data-stories")
async def list_stories(request: Request, response: Response):
    try:
        days = await read_days(request.app.state.store)
    except Exception:   # no table yet or the database is busy: the list without dates
        days = {}
    response.headers.update(HEADERS)
    return {"stories": [{"slug": s.slug, "path": "/" + s.path, "month": s.month, "monthText": s.month_text, "title": s.title, "dek": s.dek,
                         "readOn": days[s.slug].isoformat() if s.slug in days else None} for s in sorted(STORIES, key=lambda x: x.month, reverse=True)]}


@router.get("/api/data-stories/{slug}.csv")
async def story_csv(slug: str, request: Request):
    story = BY_SLUG.get(slug)
    if story is None:
        return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store"})
    got = await figures(request.app.state.store, story)
    if got is None:
        return Response("The figures are being prepared. Please try again later.", status_code=503, media_type="text/plain",
                        headers={"Retry-After": "600", "Cache-Control": "no-store"})
    fig, read_on = got
    return Response(csv_text(story, fig, read_on), media_type="text/csv; charset=utf-8",
                    headers={**HEADERS, "Content-Disposition": f'attachment; filename="finlit-{story.slug}.csv"'})


@router.get("/api/data-stories/{slug}")
async def story_json(slug: str, request: Request, response: Response):
    story = BY_SLUG.get(slug)
    if story is None:
        response.status_code = 404
        response.headers["Cache-Control"] = "no-store"
        return {"status": "not_found"}
    got = await figures(request.app.state.store, story)
    if got is None:
        response.status_code = 503
        response.headers.update({"Retry-After": "600", "Cache-Control": "no-store"})
        return {"status": "preparing", "message": "The figures are being prepared. Please try again later."}
    response.headers.update(HEADERS)
    return payload(story, *got)
