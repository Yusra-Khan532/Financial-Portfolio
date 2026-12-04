"""The company history timeline (task #496, Chinmay Jain, 1 Dec 2026): section 01 "Company description" of the company report.

Structured milestone data (table company_milestones, migration 165), managed by the team in the Console; never hard-coded cards and never written by a
model. The task's rule is "Never fabricate historical events, dates or achievements", so:
  * a milestone is shown only once a person publishes it, and it can be published only with at least one source that has an address;
  * the card's summary is 20 to 35 words (the task's own limit); the report shows only the parts that have content ("Only display sections for which
    actual information is available");
  * describe, never advise: the same advice words that keep a company brief off the page (company_brief.core.ADVICE) keep a milestone unpublished.

Public, read-only, free (registered before the generic /api/stocks/{symbol}/{section} route):
    GET /api/stocks/{symbol}/milestones          the published milestones, light: what the cards show (the full report is not sent)
    GET /api/stocks/{symbol}/milestones/{id}     one published milestone's full report, fetched only when the reader opens it
Administrators (role + authenticator code + Origin/CSRF like every admin write; every change audited): /api/admin/milestones/*
    GET    /{symbol}            every milestone of the company, drafts too, each with the problems that keep it from being published
    POST   /{symbol}            add one
    PUT    /{symbol}/{id}       change one (published: true asks to publish it; refused with the problems while there are any)
    DELETE /{symbol}/{id}       remove one
"""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .aliases import canonical
from .auth.routes import Ctx, admin_ctx, fail, ip_of
from .auth.service import audit
from .company_brief.core import ADVICE

router = APIRouter()
admin = APIRouter(prefix="/api/admin/milestones")

SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
SUMMARY_WORDS = (20, 35)            # the task: "A short 20–35-word overview"
TITLE_MAX, CATEGORY_MAX, TEXT_MAX = 90, 24, 6000
LIST_MAX = 30                       # developments, achievements, images, documents, sources: at most this many each
CATEGORIES = ("Foundation", "Expansion", "Innovation", "Transformation", "Listing", "Acquisition", "Restructuring", "Milestone")   # suggestions; any short word is allowed
DISCLAIMER = ("History drawn from the sources listed with each milestone. It describes what happened; "
              "it is not FinLit's view of the stock and not investment advice.")
EMPTY_NOTE = "No milestones yet. They are added only from the company's own reports and other named sources."   # task #532 (dev-44c H2): plainer wording
HEADERS = {"Cache-Control": "public, max-age=300, stale-while-revalidate=600"}


class Development(BaseModel):
    date: str = Field("", max_length=40)
    text: str = Field(..., max_length=600)


class Image(BaseModel):
    url: str = Field(..., max_length=600)
    caption: str = Field("", max_length=300)
    credit: str = Field("", max_length=200)


class Document(BaseModel):
    url: str = Field(..., max_length=600)
    title: str = Field(..., max_length=200)


class Source(BaseModel):
    title: str = Field(..., max_length=300)
    url: str = Field("", max_length=600)
    publisher: str = Field("", max_length=200)
    date: str = Field("", max_length=40)


class MilestoneIn(BaseModel):
    year: int = Field(..., ge=1800, le=2100)
    event_date: str = Field("", max_length=40)
    category: str = Field(..., min_length=1, max_length=CATEGORY_MAX)
    title: str = Field(..., min_length=1, max_length=TITLE_MAX)
    summary: str = Field(..., min_length=1, max_length=600)
    overview: str = Field("", max_length=TEXT_MAX)
    background: str = Field("", max_length=TEXT_MAX)
    developments: List[Development] = Field(default_factory=list, max_length=LIST_MAX)
    achievements: List[str] = Field(default_factory=list, max_length=LIST_MAX)
    significance: str = Field("", max_length=TEXT_MAX)
    images: List[Image] = Field(default_factory=list, max_length=LIST_MAX)
    documents: List[Document] = Field(default_factory=list, max_length=LIST_MAX)
    sources: List[Source] = Field(default_factory=list, max_length=LIST_MAX)
    display_order: int = Field(0, ge=-10000, le=10000)
    published: bool = False


def words(text: str) -> int:
    return len(re.findall(r"[\w’'%₹.-]+", text or ""))


def _https(url: str) -> bool:
    return bool(re.match(r"^https://[\w.-]+\.[a-z]{2,}(?:[/?#][^\s<>\"]*)?$", (url or "").strip(), re.I))


def problems(m: MilestoneIn) -> List[str]:
    """Why this milestone cannot be published (empty: it can). Drafts may be saved with problems; publishing needs none."""
    out: List[str] = []
    n = words(m.summary)
    if not SUMMARY_WORDS[0] <= n <= SUMMARY_WORDS[1]:
        out.append(f"The summary is {n} words; the card needs {SUMMARY_WORDS[0]} to {SUMMARY_WORDS[1]}.")
    if m.year > date.today().year:
        out.append("The year is in the future: a history milestone has happened.")
    if not any(s.title.strip() and _https(s.url) for s in m.sources):
        out.append("Add at least one source with its address (https://...): a milestone is never published without one.")
    for kind, items in (("image", [i.url for i in m.images]), ("document", [d.url for d in m.documents]), ("source", [s.url for s in m.sources if s.url])):
        bad = [u for u in items if not _https(u)]
        if bad:
            out.append(f"A {kind} address is not a full https:// address: {bad[0][:80]}")
    text = " ".join([m.category, m.title, m.summary, m.overview, m.background, m.significance, *m.achievements, *(d.text for d in m.developments)])
    hit = ADVICE.search(text)
    if hit:
        out.append(f"\"{hit.group(0)}\" reads as advice; FinLit describes, never advises.")
    return out


def _clean(m: MilestoneIn) -> Dict[str, Any]:
    sp = lambda s: re.sub(r"\s+", " ", (s or "")).strip()          # noqa: E731
    para = lambda s: re.sub(r"[ \t]+", " ", (s or "")).strip()     # noqa: E731  (keeps paragraph breaks)
    return {"year": m.year, "event_date": sp(m.event_date), "category": sp(m.category), "title": sp(m.title), "summary": sp(m.summary),
            "overview": para(m.overview), "background": para(m.background), "significance": para(m.significance),
            "developments": [{"date": sp(d.date), "text": sp(d.text)} for d in m.developments if sp(d.text)],
            "achievements": [sp(a) for a in m.achievements if sp(a)],
            "images": [{"url": i.url.strip(), "caption": sp(i.caption), "credit": sp(i.credit)} for i in m.images if i.url.strip()],
            "documents": [{"url": d.url.strip(), "title": sp(d.title)} for d in m.documents if d.url.strip()],
            "sources": [{"title": sp(s.title), "url": s.url.strip(), "publisher": sp(s.publisher), "date": sp(s.date)} for s in m.sources if sp(s.title)],
            "display_order": m.display_order}


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else (v or [])


def card(r: Any) -> Dict[str, Any]:
    """What a timeline card shows: no full report (the task: "Full historical content should only load when a milestone is selected")."""
    return {"id": r["id"], "year": r["year"], "date": r["event_date"] or None, "category": r["category"], "title": r["title"], "summary": r["summary"],
            "order": r["display_order"]}


def report(r: Any) -> Dict[str, Any]:
    """The full report of one milestone, only the parts that have content, in the task's order."""
    sections: List[Dict[str, Any]] = []
    if r["overview"]:
        sections.append({"key": "overview", "title": "Historical overview", "text": r["overview"]})
    if r["background"]:
        sections.append({"key": "background", "title": "Background and context", "text": r["background"]})
    dev = _j(r["developments"])
    if dev:
        sections.append({"key": "developments", "title": "Major developments", "items": dev})
    ach = _j(r["achievements"])
    if ach:
        sections.append({"key": "achievements", "title": "Important achievements", "items": ach})
    if r["significance"]:
        sections.append({"key": "significance", "title": "Historical significance", "text": r["significance"]})
    imgs, docs = _j(r["images"]), _j(r["documents"])
    if imgs or docs:
        sections.append({"key": "media", "title": "Supporting images and documents", "images": imgs, "documents": docs})
    src = _j(r["sources"])
    if src:
        sections.append({"key": "sources", "title": "Sources and references", "items": src})
    return {**card(r), "sections": sections, "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None}


ORDER = "ORDER BY display_order, year, event_date, id"


def _sym(symbol: str) -> str:
    sym = canonical(symbol)
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol")
    return sym


@router.get("/api/stocks/{symbol}/milestones")
async def public_list(request: Request, symbol: str):
    sym = _sym(symbol)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT id, year, event_date, category, title, summary, display_order FROM company_milestones "  # nosec B608 - ORDER is a fixed string
                                f"WHERE symbol = $1 AND published {ORDER}", sym)
    items = [card(r) for r in rows]
    body = {"symbol": sym, "items": items, "count": len(items), "disclaimer": DISCLAIMER}
    if not items:
        body["note"] = EMPTY_NOTE
    return Response(json.dumps(body), media_type="application/json", headers=HEADERS)


@router.get("/api/stocks/{symbol}/milestones/{mid}")
async def public_one(request: Request, symbol: str, mid: int):
    sym = _sym(symbol)
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM company_milestones WHERE symbol = $1 AND id = $2 AND published", sym, mid)
    if not r:
        raise fail(404, "not_found", "This milestone is not published.")
    return Response(json.dumps({**report(r), "disclaimer": DISCLAIMER}), media_type="application/json", headers=HEADERS)


def _admin_row(r: Any) -> Dict[str, Any]:
    full = report(r)
    m = MilestoneIn(year=r["year"], event_date=r["event_date"] or "", category=r["category"], title=r["title"], summary=r["summary"],
                    overview=r["overview"], background=r["background"], developments=_j(r["developments"]), achievements=_j(r["achievements"]),
                    significance=r["significance"], images=_j(r["images"]), documents=_j(r["documents"]), sources=_j(r["sources"]),
                    display_order=r["display_order"])
    return {**full, "published": r["published"], "problems": problems(m), "fields": {**_clean(m), "published": r["published"]}, "updatedBy": r["updated_by"]}


@admin.get("/{symbol}")
async def a_list(request: Request, symbol: str, ctx: Ctx = Depends(admin_ctx)):
    sym = _sym(symbol)
    async with request.app.state.store.pool.acquire() as conn:
        name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", sym)
        rows = await conn.fetch(f"SELECT * FROM company_milestones WHERE symbol = $1 {ORDER}", sym)  # nosec B608 - ORDER is a fixed string
    return {"symbol": sym, "name": name, "items": [_admin_row(r) for r in rows], "categories": list(CATEGORIES), "summaryWords": list(SUMMARY_WORDS)}


async def _save(request: Request, sym: str, body: MilestoneIn, ctx: Ctx, mid: Optional[int] = None) -> Dict[str, Any]:
    probs = problems(body)
    if body.published and probs:
        raise fail(422, "not_publishable", "Not published: " + " ".join(probs), problems=probs)
    v = _clean(body)
    who = str(getattr(ctx, "email", None) or ctx.user_id)
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT 1 FROM companies WHERE symbol = $1", sym):
            raise fail(404, "not_found", "No listed company has this code.")
        cols = ("year", "event_date", "category", "title", "summary", "overview", "background", "developments", "achievements", "significance",
                "images", "documents", "sources", "display_order")
        vals = [json.dumps(v[c]) if isinstance(v[c], list) else v[c] for c in cols]
        if mid is None:
            r = await conn.fetchrow(
                f"INSERT INTO company_milestones (symbol, {', '.join(cols)}, published, updated_by) VALUES ($1, "  # nosec B608 - fixed column names
                + ", ".join(f"${i}" for i in range(2, len(cols) + 2)) + f", ${len(cols) + 2}, ${len(cols) + 3}) RETURNING *",
                sym, *vals, body.published, who)
        else:
            sets = ", ".join(f"{c} = ${i}" for i, c in enumerate(cols, 3))
            r = await conn.fetchrow(f"UPDATE company_milestones SET {sets}, published = ${len(cols) + 3}, updated_by = ${len(cols) + 4}, updated_at = now() "  # nosec B608
                                    "WHERE symbol = $1 AND id = $2 RETURNING *", sym, mid, *vals, body.published, who)
            if not r:
                raise fail(404, "not_found", "No such milestone for this company.")
    await audit(store.pool, str(ctx.user_id), "milestone." + ("add" if mid is None else "edit"), f"{sym}#{r['id']}", ip_of(request),
                published=body.published, year=v["year"], title=v["title"])
    return _admin_row(r)


@admin.post("/{symbol}")
async def a_add(request: Request, symbol: str, body: MilestoneIn, ctx: Ctx = Depends(admin_ctx)):
    return await _save(request, _sym(symbol), body, ctx)


@admin.put("/{symbol}/{mid}")
async def a_edit(request: Request, symbol: str, mid: int, body: MilestoneIn, ctx: Ctx = Depends(admin_ctx)):
    return await _save(request, _sym(symbol), body, ctx, mid)


@admin.delete("/{symbol}/{mid}")
async def a_delete(request: Request, symbol: str, mid: int, ctx: Ctx = Depends(admin_ctx)):
    sym = _sym(symbol)
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("DELETE FROM company_milestones WHERE symbol = $1 AND id = $2 RETURNING id, title, year", sym, mid)
    if not r:
        raise fail(404, "not_found", "No such milestone for this company.")
    await audit(store.pool, str(ctx.user_id), "milestone.delete", f"{sym}#{mid}", ip_of(request), year=r["year"], title=r["title"])
    return {"ok": True, "id": mid}
