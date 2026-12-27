"""FinLit Learn's routes (task #640, Phase 1). Behind the `learn_docs` switch (migration 231, on): off, they answer 404 to everyone but administrators.

    GET  /api/learn/hub                 the Learn hub: families, For you, What changed, Coming up, the economy now, the industry map (a Pulse dot on
                                        every plan), Moving now (Platinum only; a locked stub below), indices and tools
    GET  /api/learn/doc?path=&view=     one doc for this member (access.payload: paid text never reaches a plan that cannot open it), its live blocks,
                                        "New" marks since the last visit (and the visit recorded), related docs; a single-child sub-industry answers
                                        {"redirect": <its industry's address>}
    GET  /api/learn/search?q=           docs and companies, ranked as spec 7 says, with plain-word synonyms
    GET  /api/learn/entity?symbol=|name= the doc of a company or an industry name (company page E1, screener E2): link, first line, count, state
    GET  /api/learn/ai?id=&q=           FinLit AI's read of a doc (ask/site_pages 'learn_docs'): the sections this plan opens, each with its citation,
                                        and with a question the pieces of the doc (Quick view and Full report) that answer it best (task #760)
    GET  /api/learn/pieces?q=&id=&symbols=&limit=  FinLit AI's search of every Learn doc's pieces (task #760, plan B2): the best pieces this plan
                                        opens, each with its doc, section, heading, as-of date, citation and link (learn/search.py)
    PUT/DELETE /api/learn/follow/{doc_id}  follow a doc (signed in; CSRF)
"""
from __future__ import annotations

import html as html_lib
import math
import re
from collections import OrderedDict
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import jsonx
from .. import macro as macro_mod
from .. import flows as flows_mod
from .. import p2a_flags
from ..auth.routes import Ctx, admin_ctx, fail, secure_ctx, user_ctx
from ..auth.service import current
from . import access, chunker, content, figures, live, loader, pack, quickview, tree
from . import search as piece_search

router = APIRouter(prefix="/api/learn")
admin = APIRouter(prefix="/api/admin/learn")       # task #764: the deep reports' live figures and the section versions (administrators)
FLAG = "learn_docs"
DISCLAIMER = "Information only, not investment advice."
WPM = 230                      # spec 6.3: prose at 230 words a minute, plus 2 seconds per table row
ROW_SECONDS = 2
PRIVATE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
FREQ = [("Daily", r"daily|nightly"), ("Weekly", r"weekly"), ("Monthly", r"monthly"), ("Quarterly", r"quarterly"), ("When news lands", r".")]
ECON_FOR = {"Financial Services": ["B03", "B05", "B24"], "Capital Goods": ["B18", "B08", "B33"], "Fast Moving Consumer Goods": ["B05", "B11", "B07"],
            "Consumer Services": ["B05", "B07"], "Realty": ["B03", "B07"], "Metals & Mining": ["B33", "B08", "B12"], "Consumer Discretionary": ["B05", "B33"]}
CITES: "OrderedDict[str, str]" = OrderedDict()      # chunk -> its as-of date, for the citation chips under an answer (ask/pages.page_links)


def _json(body: Any, status: int = 200, headers: Optional[Dict[str, str]] = None) -> Response:
    data = jsonx.dumps(body, default=str)
    return Response(data, status_code=status, media_type="application/json", headers=headers or PRIVATE)


async def _open(request: Request) -> Ctx:
    ctx = await current(request)
    if not await p2a_flags.shown(request, FLAG, ctx):
        raise fail(404, "not_found", "Not found.")
    return ctx


def _published(d: Dict[str, Any]) -> Optional[str]:
    """The address a doc opens at, or None when it is not published yet (Phase 2 and 3)."""
    return (d.get("canonical") or d["slug"]) if d.get("phase") == 1 else None


def _coming(d: Dict[str, Any]) -> bool:
    """A published sector-family doc whose text is not loaded yet (rework point 3): the hub lists it as "Coming", without a link."""
    return d["family"] == "A" and d.get("phase") == 1 and not content.written(d["doc_id"])


def _hub_to(d: Dict[str, Any]) -> Optional[str]:
    """The address the hub links a doc to: none for a doc that is not published, or is "Coming"."""
    return None if _coming(d) else _published(d)


def _nearest(doc_id: str) -> Optional[Dict[str, Any]]:
    """The doc itself if published, else the nearest published doc above it."""
    for d in reversed(tree.chain(doc_id)):
        if _published(d):
            return d
    return None


def _sub_id(row: Dict[str, Any]) -> Optional[str]:
    """The tree doc of a company_classification row (its sub-industry)."""
    want = tuple(tree.slug(row.get(k) or "") for k in ("sector", "industry", "basic_industry"))
    for d in tree.doc_list():
        if d["level"] == "sub" and (tree.slug(d["sector"]), tree.slug(d["industry"]), tree.slug(d["sub"])) == want:
            return d["doc_id"]
    for d in tree.doc_list():                  # a sector name spelt differently: the sub-industry under the same industry
        if d["level"] == "sub" and (tree.slug(d["industry"]), tree.slug(d["sub"])) == want[1:]:
            return d["doc_id"]
    return None


def _day(s: Any) -> str:
    return live._day(s)


# ------------------------------------------------------------------------------------------------------------------------ reading the stored doc
async def stored_doc(conn, doc_id: str, view: str) -> Optional[Dict[str, Any]]:
    head = await conn.fetchrow("SELECT * FROM doc WHERE doc_id = $1 AND status = 'live'", doc_id)
    if not head:
        return None
    rows = await conn.fetch("SELECT * FROM doc_section WHERE doc_id = $1 AND view = $2 AND is_current ORDER BY section_no", doc_id, view)
    if not rows:
        return None
    built = content.head(doc_id, view)
    # task #890 (A14, step e): a deep report's Quick view is composed from its Full report's own sections (one text, one data date), keeping the
    # Quick view's live blocks; see learn/quickview.py
    one = view == "quick" and doc_id in pack.deep_ids()
    full_rows = await conn.fetch("SELECT * FROM doc_section WHERE doc_id = $1 AND view = 'full' AND is_current ORDER BY section_no", doc_id) if one else []
    if one and full_rows:
        built = dict(built, as_of=content.head(doc_id, "full").get("as_of") or built.get("as_of"))
    secs = _secs(rows)
    if one and full_rows:
        d = tree.by_id().get(doc_id) or {}
        to = _published(d) if d else None
        secs = quickview.compose(_secs(full_rows), secs, f"{to}?view=full" if to else None)
    out = {"doc_id": doc_id, "title": head["title"] or head["name"], "eb": built.get("eb") or head["eyebrow"], "sub": built.get("sub"),
           "meta": built.get("meta"), "type": built.get("type"), "template": built.get("template"), "sections": secs,
           "as_of": built.get("as_of"), "questions": built.get("questions") or []}
    return await _filled(conn, doc_id, out, built)


def _secs(rows) -> List[Dict[str, Any]]:
    secs = []
    for r in rows:
        s = {"key": r["section_key"], "title": r["title"], "short": r["short_title"], "access": r["access"], "lead": r["answer_line"],
             "body_html": r["body_html"], "blocks": jsonx.loads(r["blocks"]) if isinstance(r["blocks"], str) else (r["blocks"] or []),
             "lenses": list(r["lenses"] or []), "version": r["version"]}
        if r["live_block_ids"]:
            s["live"] = r["live_block_ids"][0]
        if r["writing"]:
            s["writing"] = True
        if r["held"]:
            s["held"] = True
        secs.append(s)
    return secs


async def _filled(conn, doc_id: str, out: Dict[str, Any], built: Dict[str, Any]) -> Dict[str, Any]:
    figs = None
    if figures.has_marks(out):      # task #764 (plan A5): a deep report's price-moved figures from the night's figures (the ones FinLit AI read)
        figs = await figures.read(conn, doc_id)
        figures.fill_doc(out, figs, built.get("as_of"))
        # task #766 (the team's comparison, point 2: "Data as of 16 Dec" over figures dated 17 Dec): the page's date is the date of the figures it
        # shows, the night's when they were filled, else the date they were written on
        out["figures_as_of"] = (figs or {}).get("as_of") or built.get("as_of")
    if doc_id in pack.deep_ids():   # task #890 (A14, L4): statement figures linked to the company's own results filing (learn/sourcemarks.py)
        from . import sourcemarks
        await sourcemarks.add(conn, out, figs if figs is not None else await figures.read(conn, doc_id))      # never raises: unmarked on error
    return out


async def _last_visit(conn, user_id: Optional[str], doc_id: str) -> Optional[datetime]:
    if not user_id:
        return None
    return await conn.fetchval("SELECT last_seen FROM doc_visit WHERE member_id = $1 AND doc_id = $2", user_id, doc_id)


async def _changes(conn, doc_ids: List[str], last: Optional[datetime], limit: int = 40) -> List[Dict[str, Any]]:
    rows = await conn.fetch("""SELECT c.doc_id, c.happened_on, c.text_html, c.kind, c.importance, d.name, d.slug, d.canonical_slug, d.family
                               FROM doc_change c JOIN doc d USING (doc_id)
                               WHERE c.doc_id = ANY($1::text[]) AND NOT c.held ORDER BY c.happened_on DESC, c.change_id LIMIT $2""", doc_ids, limit)
    since = last.date() if last else None
    return [{"doc_id": r["doc_id"], "doc": r["name"], "to": r["canonical_slug"] or r["slug"], "family": r["family"], "date": r["happened_on"].isoformat(),
             "html": r["text_html"], "importance": r["importance"], "new": bool(since and r["happened_on"] > since)} for r in rows]


# ------------------------------------------------------------------------------------------------------------------------ live blocks
class Sources:
    """What a request reads once, however many blocks use it."""

    def __init__(self, conn):
        self.conn = conn
        self._m: Any = ...
        self._f: Any = ...
        self.b = live.board()
        self.rot = live.rotation()
        self._sb: Any = ...

    @property
    def sb(self):
        """Sector Pulse's Sectors view, read once and only when a sector doc asks (rework point 4)."""
        if self._sb is ...:
            self._sb = live.sector_board()
        return self._sb

    async def macro(self):
        if self._m is ...:
            try:
                self._m = await macro_mod.get_meta(self.conn, "payload")
            except Exception:
                self._m = None
        return self._m

    async def flows(self):
        if self._f is ...:
            try:
                self._f = await flows_mod.get_meta(self.conn, "payload")
            except Exception:
                self._f = None
        return self._f


async def counts_by_doc(conn) -> Dict[str, int]:
    """Companies per tree doc, from company_classification (one query)."""
    rows = await conn.fetch("SELECT macro_sector, sector, industry, basic_industry, count(*) AS n FROM company_classification GROUP BY 1, 2, 3, 4")
    by: Dict[Tuple[str, ...], int] = {}
    for r in rows:
        m, s, i, b = (tree.slug(r[k] or "") for k in ("macro_sector", "sector", "industry", "basic_industry"))
        for key in (("macro", m), ("sector", s), ("industry", i), ("sub", i, b)):
            by[key] = by.get(key, 0) + r["n"]
    out = {}
    for d in tree.doc_list():
        if d["family"] != "A":
            continue
        key = {"macro": ("macro", tree.slug(d["macro"])), "sector": ("sector", tree.slug(d["sector"])), "industry": ("industry", tree.slug(d["industry"] or "")),
               "sub": ("sub", tree.slug(d["industry"] or ""), tree.slug(d["sub"] or ""))}[d["level"]]
        out[d["doc_id"]] = by.get(key, 0)
    return out


async def block(kind: str, d: Dict[str, Any], src: Sources, plan: str, ctx: Ctx, last: Optional[datetime]) -> Any:
    conn = src.conn
    if kind == "t1_glance":
        out = {"companies": await live.company_count(conn, d), "state": live.state_for(d, src.b, src.sb if d["level"] == "sector" else None),
               "rotation": live.rotation_point(d, src.rot), "level": d["level"]}
        if d["level"] == "sector":             # rework point 4: a sector reads its own Pulse row and lists its industries' rotation positions
            out["rotations"] = live.rotation_industries(d, src.rot)
            out["rotation_date"] = (src.rot or {}).get("date")
        return out
    if kind == "changes":
        rows = await _changes(conn, [d["doc_id"]], last)
        return {"rows": rows, "new": sum(r["new"] for r in rows), "last_visit": last.date().isoformat() if last else None}
    if kind == "companies":
        rows = await live.companies(conn, d)
        return {"rows": rows, "total": len(rows), "shown": 5 if d["level"] == "sub" else len(rows)} if rows else None
    if kind == "now":
        rows = live.sector_rows(d, src.b, src.sb) if d["level"] == "sector" else []
        rows = rows or live.pulse_rows(d, src.b)
        if not rows:
            return None
        r = rows[0]
        out = {"state": live.state_of(r), "breadth": r.get("breadth"), "index_vs_52w_high": r.get("index_vs_52w_high"), "stocks_counted": r.get("stocks_counted"),
               "date": r.get("date") or (src.b or {}).get("date")}
        title = "Rotation trail and Pulse detail"
        if plan == "plat":                      # spec 6.7: the Platinum part is never built for a lower plan
            rp = next((x for x in (src.rot or {}).get("rows") or [] if r.get("slug") == x.get("slug")), None)
            out["platinum"] = {"title": title, "trail": [{"date": t.get("date"), "strength": t.get("strength"), "change": t.get("change"), "corner": t.get("corner")}
                                                          for t in (rp or {}).get("tail") or []][-12:],
                               "detail": {k: r.get(k) for k in ("last_thrust", "last_60d_low", "higher_low_share", "leader_flags", "meaning")}}
        else:
            out["platinum"] = {"title": title, "locked": True, "opens_on": "Platinum", "line": "The industry's path through the rotation map, and the signals behind its Pulse state."}
        return out
    if kind == "for_you":
        return await live.for_you(conn, d, ctx.user_id)
    if kind == "sources":
        return live.sources(d, await src.macro(), src.b)
    if kind in ("macro_glance", "children"):
        counts = await counts_by_doc(conn)
        kids = live.children(d, src.b, counts)
        if kind == "children":
            return {"rows": kids}
        mine = [x for x in tree.doc_list() if x["family"] == "A" and x.get("macro") == d.get("macro")]
        return {"sectors": sum(x["level"] == "sector" for x in mine), "industries": sum(x["level"] == "industry" for x in mine),
                "subs": sum(x["level"] == "sub" for x in mine), "companies": counts.get(d["doc_id"], 0), "rows": kids}
    if kind == "series_glance":
        return live.series_glance(await src.macro(), d["doc_id"])
    if kind == "series_hist":
        return live.series_hist(await src.macro(), d["doc_id"])
    if kind == "policy_glance":
        return live.policy_glance(await src.macro())
    if kind == "policy_hist":
        return live.policy_hist(await src.macro())
    if kind == "econ_tiles":
        return live.econ_tiles(await src.macro(), await src.flows())
    if kind == "hub_feed":
        rows = [r for r in await _changes(conn, [x["doc_id"] for x in tree.phase1()], last, 80) if r["importance"] == 1]
        return {"rows": rows[:8]} if rows else None
    if kind == "calendar":
        return live.calendar(date.today(), await live.official_dates(conn, date.today()))
    if kind == "market_glance":
        return live.market_glance(src.b, await src.flows())
    if kind == "flows_detail":
        return live.flows_detail(await src.flows())
    return None


def _words(html: str) -> int:
    prose = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", html or "")
    return len(re.sub(r"<[^>]+>", " ", prose).split())


def reading(sections: List[Dict[str, Any]]) -> Dict[str, int]:
    """Spec 6.3 (readMins): the sections this member receives, prose at 230 words a minute plus 2 seconds per table row; Answers only reads the
    one-line answers alone."""
    words = rows = lead_words = title_words = 0
    for s in sections:
        lead_words += len(re.sub(r"<[^>]+>", " ", s.get("lead") or "").split())
        title_words += len((s.get("title") or "").split())
        if s.get("locked"):
            continue
        words += _words(s.get("body_html") or "")
        rows += len(re.findall(r"<tr[\s>]", s.get("body_html") or ""))
        for b in s.get("blocks") or []:
            words += _words(b.get("html") or "")
            rows += len(re.findall(r"<tr[\s>]", b.get("html") or ""))
    minutes = (words + lead_words) / WPM + rows * ROW_SECONDS / 60          # the preview's readMins and skimMins: rounded, at least 1
    return {"minutes": max(1, math.floor(minutes + 0.5)), "answers_minutes": max(1, math.floor((lead_words + title_words) / WPM + 0.5)),
            "sections": len(sections), "table_rows": rows}


def questions(doc: Dict[str, Any], d: Dict[str, Any]) -> List[str]:
    """Three questions: the doc's own suggested FinLit AI questions (the pack's `questions`), then its "Questions people ask", then its section titles."""
    out: List[str] = [q for q in doc.get("questions") or [] if q][:3]
    faq = next((s for s in doc["sections"] if s["key"] == "faq"), None)
    for q in re.findall(r"<summary>([\s\S]*?)</summary>", (faq or {}).get("body_html") or ""):
        q = " ".join(re.sub(r"<[^>]+>", " ", q).split())
        if q and q not in out:
            out.append(q)
    for s in doc["sections"]:
        if len(out) >= 3:
            break
        if s["key"] in ("changed", "ind", "glance", "now", "risk", "brk", "hist"):
            out.append(f"{s['title']}: what does {d['name']} show now?" if s["key"] != "changed" else f"What changed in {d['name']} recently?")
    return out[:3]


def related(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Same sub-industry (its industry's other sub-industries), up the tree, next to it, and the economy docs that move it; published docs only."""
    out: List[Dict[str, Any]] = []

    def add(x: Optional[Dict[str, Any]], why: str):
        if x and _published(x) and x["doc_id"] != d["doc_id"] and all(o["doc_id"] != x["doc_id"] for o in out):
            out.append({"doc_id": x["doc_id"], "name": x["name"], "to": _published(x), "why": why})
    if d["family"] == "A":
        for x in reversed(tree.chain(d["doc_id"])[:-1]):
            add(x, "Up the tree")
        for x in tree.doc_list():
            if x.get("parent_id") and x.get("parent_id") == d.get("parent_id") and x["family"] == "A":
                add(x, "Next to it")
        for e in ECON_FOR.get(d.get("macro") or "", ["B01", "B07"]):
            add(tree.by_id().get(e), "Economy")
    elif d["family"] == "C":                      # the other indices, and the market's own state and flows
        for x in tree.phase1():
            if x["family"] == "C":
                add(x, "Other indices")
        for e in ("B29", "B24"):
            add(tree.by_id().get(e), "Economy")
    elif d["family"] == "D":                      # the other guides of the same area on the landing page
        for x in tree.phase1():
            if x["family"] == "D" and x.get("group") == d.get("group"):
                add(x, f"Tool guides · {d.get('group')}" if d.get("group") else "Tool guides")
    elif d["family"] == "K":                      # the overlap map's pages (the document's must_link), then its category's other documents
        from . import knowledge
        for p in ((knowledge.load(d["doc_id"]) or {}).get("links") or {}).get("must_link") or []:
            add(tree.by_slug().get(p), "Linked in this document")
        for x in tree.phase1():
            if x["family"] == "K" and x.get("group") == d.get("group"):
                add(x, f"Knowledge Centre · {d.get('group')}")
    else:
        for e in ["B01"] + [x["doc_id"] for x in tree.phase1() if x["family"] == "B" and content.GROUP_OF.get(x["doc_id"]) == content.GROUP_OF.get(d["doc_id"])]:
            add(tree.by_id().get(e), "Economy")
    return out[:8]


def breadcrumb(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = [{"name": "Learn", "to": "/learn"}]
    if d["family"] == "C":
        out.append({"name": "Indices", "to": "/learn#indices"})
    elif d["family"] == "D":
        out.append({"name": "Tool guides", "to": "/learn#indices"})
        if d.get("group"):
            out.append({"name": d["group"], "to": "/learn#indices"})
    elif d["family"] == "K":
        out.append({"name": "Knowledge Centre", "to": "/learn#knowledge"})
        if d.get("group"):
            out.append({"name": d["group"], "to": "/learn#knowledge"})
    elif d["family"] == "B":
        if d["doc_id"] != "B01":
            out.append({"name": "Indian economy", "to": tree.by_id()["B01"]["slug"]})
    else:
        for x in tree.chain(d["doc_id"])[:-1]:
            out.append({"name": x["name"] + (" (map)" if x["level"] == "macro" else ""), "to": _published(x)})
    return out


async def dated_meta(conn, doc_id: str, meta: Optional[str], today: Optional[date] = None) -> Optional[str]:
    """The meta line as of today in India (content.dated_meta): a "Next release" day that has passed reads "Release was due ..."; or the next day
    FinLit's economic calendar holds for exactly this doc's series (live.RELEASES; a publisher's own date, never the usual-day estimate)."""
    today = today or content.today_ist()
    if not content.meta_is_past(meta, today):
        return meta
    later = None
    series = content.release_series(doc_id)
    if series:
        rows = live.monthly_releases(today, await live.official_dates(conn, today))
        later = next((date.fromisoformat(r["date"]) for r in rows if r["kind"] == series and r["basis"] == "calendar"), None)
    return content.dated_meta(meta, today, later)


async def doc_payload(conn, d: Dict[str, Any], view: str, ctx: Ctx, record: bool = True, app: Any = None) -> Optional[Dict[str, Any]]:
    doc = await stored_doc(conn, d["doc_id"], view)
    if not doc:
        return None
    plan = access.doc_plan(ctx)
    last = await _last_visit(conn, ctx.user_id, d["doc_id"])
    out = access.payload(doc, plan, last.date().isoformat() if last else None, ai=access.ai_on(ctx), admin=access.is_admin(ctx))
    out["meta"] = await dated_meta(conn, d["doc_id"], out.get("meta"))
    src = Sources(conn)
    if d["doc_id"] in pack.deep_ids():      # task #890 (A14, step d): what changed since the report's last version, from the section versions
        from . import whatchanged
        # step e: a deep report's Quick view carries the Full report's text (learn/quickview.py), so both views list the Full report's revisions
        out["changed"] = await whatchanged.for_doc(conn, d["doc_id"], "full", out["sections"])
    dates: List[str] = []
    for s in out["sections"]:
        kind = s.pop("live", None)
        if not kind or s.get("locked"):
            continue
        data = await block(kind, d, src, plan, ctx, last)
        s["kind"] = kind
        s["data"] = data
        if not data:
            s["loading"] = True
        if not s.get("lead"):
            s["lead"] = access.signin_lead(doc) if (kind == "for_you" and not ctx.user_id) else live.lead_for(kind, data, d)
        if kind not in ("changes", "hub_feed", "calendar"):         # event days, not data dates
            dates += live.as_of_dates({"x": data} if data else {})
    # task #845 (plan C4): "Since you last read": the sections rewritten or added and the What changed lines published since this member's last read
    from . import tellme
    since = await tellme.since(conn, ctx.user_id, d["doc_id"], view, {x["key"]: x["title"] for x in out["sections"]})
    from . import highlights        # task #890 (A14, step b): the Key highlights box, built by code from the night's figures and facts
    out["highlights"] = await highlights.for_doc(conn, d)
    if record and ctx.user_id:
        await conn.execute("""INSERT INTO doc_visit (member_id, doc_id, last_seen) VALUES ($1, $2, now())
                              ON CONFLICT (member_id, doc_id) DO UPDATE SET last_seen = now()""", ctx.user_id, d["doc_id"])
        await tellme.record_read(conn, ctx.user_id, d["doc_id"], view)
    following = bool(ctx.user_id and await conn.fetchval("SELECT 1 FROM doc_follow WHERE member_id = $1 AND doc_id = $2", ctx.user_id, d["doc_id"]))
    # task #890 (A14, step a): a deep report's charts, from the figures FinLit keeps for it, on the sections open to this reader; its Quick view
    # carries the Full report's sections (step e, learn/quickview.py), so it carries their charts too
    if view == "full" or d["doc_id"] in pack.deep_ids():
        from . import charts
        try:
            charts.attach(out["sections"], await charts.for_doc(conn, app, d))
        except Exception:   # the report is served without its charts rather than not at all
            import logging
            logging.getLogger(__name__).exception("report charts: %s not built", d["doc_id"])
    out.update({
        "view": view, "to": _published(d), "slug": d["slug"], "level": d["level"], "family": d["family"], "has_full": bool(d.get("full_report")),
        # rework point 5: one data date, the hub's and every sector-family doc's; an economy, index or tool-guide doc's figures are the pack's, dated by
        # its text (task #723), so its as-of date is the text's own and its meta line names the release and the source
        "as_of": doc.get("figures_as_of") or ((live.data_date() or (max(dates) if dates else None)) if d["family"] == "A" else (doc.get("as_of") or live.data_date())),
        "refresh": d.get("refresh") or ("Nightly (Sector Pulse); text reviewed twice a year" if d["family"] == "A" else None),
        "group": content.GROUP_OF.get(d["doc_id"]) or d.get("group"),
        "reading": reading(out["sections"]), "questions": questions(doc, d) if out["ai_on"] else [], "related": related(d),
        "breadcrumb": breadcrumb(d), "signed_in": bool(ctx.user_id), "following": following, "disclaimer": DISCLAIMER, "since": since,
    })
    return out


# ------------------------------------------------------------------------------------------------------------------------ routes
@router.get("/doc")
async def get_doc(request: Request, path: str = "", view: str = "quick"):
    ctx = await _open(request)
    p = "/" + (path or "").strip().strip("/").split("?")[0].split("#")[0]
    d = tree.by_slug().get(p)
    if not d or d.get("phase") != 1:
        raise fail(404, "not_found", "There is no doc at this address yet.")
    if d.get("canonical"):                  # spec 13.1: a single-child sub-industry opens its industry's page
        return _json({"redirect": d["canonical"]})
    view = "full" if view == "full" and d.get("full_report") else "quick"
    async with request.app.state.store.pool.acquire() as conn:
        out = await doc_payload(conn, d, view, ctx, app=request.app)
    if out is None:
        raise fail(404, "not_found", "There is no doc at this address yet.")
    return _json(out)


def _freq(refresh: str) -> str:
    for name, rx in FREQ:
        if re.search(rx, (refresh or "").lower()):
            return name
    return "When news lands"


# Task #728 (14 Dec 2026): the hub's parts that are the same for every visitor (the industry map with its counts and Pulse states, What changed, Coming
# up, the economy tiles, the families) are worked out once and kept in the website process (finlit/hotcache.py): HUB_TTL seconds, then served HUB_STALE
# seconds more while ONE rebuild runs; the nightly docs job bumps the data version (loader.nightly). Only what is the member's own (the "New" marks
# since their visit, For you, what they follow) and what their plan opens (Moving now) is read per request, as before. Up to 2.4 s measured before.
HUB_TTL = 120.0
HUB_STALE = 600.0
HUB_VERSION = "learn"


async def _hub_public(store) -> Dict[str, Any]:
    """Everything of the hub that does not depend on who asks: no session, plan or member is read here. Never changed after it is built."""
    docs = tree.doc_list()
    async with store.pool.acquire() as conn:
        src = Sources(conn)
        counts = await counts_by_doc(conn)
        feed_all = await _changes(conn, [x["doc_id"] for x in tree.phase1()], None, 200)    # "new" is False here: the member's marks are set per request
        cal = live.calendar(date.today(), await live.official_dates(conn, date.today()))
        tiles = live.econ_tiles(await src.macro(), await src.flows())
    econ = []
    for g, ids in content.ECON_GROUPS:
        econ.append({"group": g, "docs": [{"doc_id": i, "name": tree.by_id()[i]["name"], "to": _published(tree.by_id()[i]),
                                           "freq": _freq(tree.by_id()[i].get("refresh") or ""), "synonyms": tree.by_id()[i].get("synonyms") or []} for i in ids]})
    week = {r["doc"] for r in cal["rows"] if r.get("doc") and (date.fromisoformat(r["date"]) - date.today()).days < 7}
    for g in econ:
        for x in g["docs"]:
            x["this_week"] = x["to"] in week
    macros = []
    for m in (x for x in docs if x["level"] == "macro"):
        sectors = []
        for s in (x for x in docs if x["level"] == "sector" and x["parent_id"] == m["doc_id"]):
            inds = []
            for i in (x for x in docs if x["level"] == "industry" and x["parent_id"] == s["doc_id"]):
                subs = [{"doc_id": b["doc_id"], "name": b["name"], "to": _hub_to(b), "coming": _coming(b), "companies": counts.get(b["doc_id"], 0)}
                        for b in docs if b["level"] == "sub" and b["parent_id"] == i["doc_id"]]
                st = live.state_for(i, src.b)
                inds.append({"doc_id": i["doc_id"], "name": i["name"], "to": _hub_to(i), "coming": _coming(i), "companies": counts.get(i["doc_id"], 0),
                             "state": {"code": st["code"], "word": st["word"]} if st else None, "subs": subs})
            sectors.append({"doc_id": s["doc_id"], "name": s["name"], "to": _hub_to(s), "coming": _coming(s), "industries": inds})
        macros.append({"doc_id": m["doc_id"], "name": m["name"], "to": _hub_to(m), "coming": _coming(m), "companies": counts.get(m["doc_id"], 0), "sectors": sectors})
    groups: Dict[str, List[Dict[str, Any]]] = {}      # spec 9: doc_tree_by_state, sent to Platinum only (the route decides per request)
    for m in macros:
        for s in m["sectors"]:
            for i in s["industries"]:
                if i["state"]:
                    groups.setdefault(i["state"]["code"], []).append({"doc_id": i["doc_id"], "name": i["name"], "to": i["to"], "coming": i["coming"],
                                                                     "sector": s["name"]})
    dates = [x for x in [((src.b or {}).get("date"))] + [t.get("date") for t in (tiles or {}).get("tiles", [])] if x]
    as_of = live.data_date() or (max(dates) if dates else None)         # rework point 5: the same data date as every doc
    fam = {"industries": sum(1 for x in docs if x["family"] == "A"), "economy": sum(1 for x in docs if x["family"] == "B"),
           "indices": sum(1 for x in docs if x["family"] == "C"), "tools": sum(1 for x in docs if x["family"] == "D")}
    # every address that opens a written doc (a single-child sub-industry opens its industry's), by family; "coming": published but not written yet
    sector_pages = [x for x in tree.phase1() if x["family"] == "A"]
    live_n = {"industries": sum(1 for x in sector_pages if not _coming(x)), "economy": sum(1 for x in tree.phase1() if x["family"] == "B"),
              "indices": sum(1 for x in tree.phase1() if x["family"] == "C"), "tools": sum(1 for x in tree.phase1() if x["family"] == "D"),
              "coming": sum(1 for x in sector_pages if _coming(x) and not x.get("canonical"))}
    return {"b": src.b, "rot": src.rot, "feed_all": feed_all, "cal": cal, "tiles": tiles,
            "tiles_lead": live.lead_for("econ_tiles", tiles, {"name": "India"}) if tiles else "", "econ": econ, "macros": macros,
            "moving_plat": {"locked": False, "groups": [{"code": k, "word": live.PULSE_WORD.get(k, k), "industries": v} for k, v in groups.items()]},
            "as_of": as_of, "families": fam, "published": live_n,
            "indices": [{"doc_id": x["doc_id"], "name": x["name"], "to": _published(x)} for x in docs if x["family"] == "C"],
            # published guides only (21 Dec 2026: a written guide kept unpublished, tree.UNPUBLISHED, is not listed without a link)
            "tools": [{"doc_id": x["doc_id"], "name": x["name"], "group": x.get("group") or "", "to": _published(x)} for x in docs if x["family"] == "D" and _published(x)],
            # the Knowledge Centre (family K): written documents only, by category in the list's order (KNOWLEDGE-CENTRE.md section 8a)
            "knowledge": [{"doc_id": x["doc_id"], "name": x["name"], "group": x.get("group") or "", "to": _published(x)} for x in docs
                          if x["family"] == "K" and _published(x)]}


async def hub_public(request: Request) -> Dict[str, Any]:
    """The kept public part (one build for every visitor, finlit/hotcache.py); the day is in the key (Coming up and "this week" count from today)."""
    from ..hotcache import CACHE
    store = request.app.state.store
    ver = await CACHE.version(store.redis, HUB_VERSION)
    return await CACHE.get(f"{HUB_VERSION}:{ver}:hub:{date.today().isoformat()}", HUB_TTL, lambda: _hub_public(store), stale=HUB_STALE)


@router.get("/hub")
async def hub(request: Request):
    ctx = await _open(request)
    plan = access.doc_plan(ctx)
    pub = await hub_public(request)
    b, rot = pub["b"], pub["rot"]
    visits: Dict[str, Any] = {}
    mine: List[Dict[str, Any]] = []
    followed = set()
    rows: List[Any] = []
    if ctx.user_id:                       # the member's own reads, per request and never kept
        async with request.app.state.store.pool.acquire() as conn:
            visits = {r["doc_id"]: r["last_seen"] for r in await conn.fetch("SELECT doc_id, last_seen FROM doc_visit WHERE member_id = $1", ctx.user_id)}
            followed = {r["doc_id"] for r in await conn.fetch("SELECT doc_id FROM doc_follow WHERE member_id = $1", ctx.user_id)}
            rows = await conn.fetch(
                """WITH s AS (SELECT DISTINCT upper(e->>'symbol') AS symbol, 'holding' AS how FROM user_state u,
                                  jsonb_array_elements(CASE WHEN jsonb_typeof(u.portfolio->'holdings') = 'array' THEN u.portfolio->'holdings' ELSE '[]'::jsonb END) e
                              WHERE u.user_id = $1 AND coalesce(e->>'symbol', '') <> ''
                              UNION SELECT DISTINCT upper(x #>> '{}'), 'watchlist' FROM user_state u,
                                  jsonb_array_elements(CASE WHEN jsonb_typeof(u.watchlist->'lists') = 'array' THEN u.watchlist->'lists' ELSE '[]'::jsonb END) l,
                                  jsonb_array_elements(CASE WHEN jsonb_typeof(l->'symbols') = 'array' THEN l->'symbols' ELSE '[]'::jsonb END) x
                              WHERE u.user_id = $1)
                   SELECT s.symbol, s.how, k.sector, k.industry, k.basic_industry FROM s JOIN company_classification k ON k.symbol = s.symbol""", ctx.user_id)
    feed_all = []                         # copies: the kept list is never changed
    for r in pub["feed_all"]:
        seen = visits.get(r["doc_id"])
        feed_all.append({**r, "new": bool(seen and date.fromisoformat(r["date"]) > seen.date())})
    feed = [r for r in feed_all if r["importance"] == 1]
    if ctx.user_id:
        by: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            sid = _sub_id(dict(r))
            near = _nearest(sid) if sid else None
            if not near:
                continue
            e = by.setdefault(near["doc_id"], {"doc_id": near["doc_id"], "name": near["name"], "to": _hub_to(near), "coming": _coming(near),
                                               "holdings": 0, "watchlist": 0,
                                               "state": live.state_for(near, b) or live.state_for(tree.by_id()[sid], b),
                                               "rotation": (live.rotation_point(tree.by_id()[sid], rot) or {}).get("corner"),
                                               "new": sum(1 for c in feed_all if c["doc_id"] == near["doc_id"] and c["new"])})
            e["holdings" if r["how"] == "holding" else "watchlist"] += 1
        mine = sorted(by.values(), key=lambda x: (-x["holdings"], -x["watchlist"], x["name"]))
    if plan == "plat":           # spec 9: doc_tree_by_state is sent to Platinum only
        moving = pub["moving_plat"]
    else:
        moving = {"locked": True, "opens_on": "Platinum", "line": "Every industry grouped by its Sector Pulse state."}
    body = {
        "plan": plan, "signed_in": bool(ctx.user_id), "ai_on": access.ai_on(ctx), "as_of": pub["as_of"], "families": pub["families"], "published": pub["published"],
        "for_you": {"signed_in": bool(ctx.user_id), "docs": mine[:8], "economy": [{"name": tree.by_id()[e]["name"], "to": _published(tree.by_id()[e])} for e in ("B03", "B05", "B24")],
                    "followed": sorted(followed)},
        "changes": feed_all[:60], "feed": feed[:8], "calendar": pub["cal"], "tiles": pub["tiles"], "tiles_lead": pub["tiles_lead"],
        "economy": pub["econ"], "macros": pub["macros"], "moving_now": moving,
        "pulse_date": (b or {}).get("date"),
        "indices": pub["indices"],
        "tools": pub["tools"],
        "knowledge": pub.get("knowledge") or [],
        # task #751 D1: F&O Academy is no longer listed under Learn (its pages stay at /learn/fno-academy)
        "also": [{"name": "Glossary", "to": "/glossary"},
                 {"name": "Market state", "to": tree.by_id()["B29"]["slug"]}, {"name": "Indian economy hub", "to": tree.by_id()["B01"]["slug"]},
                 {"name": "Economic calendar", "to": tree.by_id()["B02"]["slug"]}],
        "starters": ["What changed in the Indian economy this month?", "How does the repo rate reach bank shares?", "What does CPI inflation measure?"],
        "disclaimer": DISCLAIMER,
    }
    return _json(body)


def _syn() -> Dict[str, List[str]]:
    out = {k: list(v) for k, v in chunker.SYNONYMS.items()}
    for d in tree.phase1():
        if d.get("synonyms"):
            out.setdefault(d["slug"], [])
            out[d["slug"]] += [s for s in d["synonyms"] if s not in out[d["slug"]]]
    return out


# the Knowledge Centre ranks after the companies and before the index, macro and tool pages for a plain word ("bank" keeps Banks, Bank credit
# and deposits, then the company Bank X, once "Bank for International Settlements" is written); an exact name or synonym, or a title that
# opens with exactly the query, still comes first through `exact` (the coordinator, 26 Dec 2026, from KC-PLAN's 199-document check)
GROUP_RANK = {"sub": 0, "industry": 0, "economy": 0, "knowledge": 2.5, "sector": 1, "company": 2, "index": 3, "macro": 3, "tool": 3}


def _syn_hit(ql: str, w: str) -> bool:
    """A search word (synonym) names the query: the synonym appears in the query as whole words ("nav" in "what is nav", not in "navratna";
    "ter" not in "interest rates"; a plural "s" or "es" after it still counts: "stock splits"), or the query is the start of one of the synonym's words ("divid" finds "dividend"). The coordinator's
    ruling, 26 Dec 2026: the old substring test let B91's short synonyms answer "navratna" and "interest rates". Pure: tested."""
    if not w:
        return False
    return ql == w or re.search(r"(?<!\w)" + re.escape(w) + r"(?:s|es)?(?!\w)", ql) is not None or re.search(r"(?<!\w)" + re.escape(ql), w) is not None


def rank_docs(q: str, companies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Spec 7's search order: title matches on the first word; docs (sub-industry, industry, economy) before sectors; then companies; then indices,
    macro maps and tool guides. A plain word that names a doc (synonym) counts as a title match. Pure: tested."""
    ql = " ".join((q or "").lower().split())
    if not ql:
        return []
    first = ql.split()[0]
    syn = _syn()
    hits = []
    for d in tree.phase1():
        if d.get("canonical"):
            continue
        name = d["name"].lower()
        words = syn.get(d["slug"], [])
        lw = [w.lower() for w in words]
        if ql in name or any(w.startswith(ql) or ql == w for w in name.split()):
            tm = 0 if name.split()[0].startswith(first) or name.startswith(ql) else 1
        elif any(_syn_hit(ql, w) for w in lw):
            tm = 0
        else:
            continue
        # task #723: among title matches, a doc whose name or one of its search words is exactly the query comes first ("gst council" opens GST rates
        # and the GST Council, not GST collections, whose word "gst" is only part of the query)
        exact = 0 if (ql == name or ql in lw) else 1
        # a Knowledge Centre page whose title opens with exactly the query, up to its first ':' or ',' ("NAV, AUM and Expense Ratio" for "nav",
        # "Mutual Funds: Complete Introduction" for "mutual fund"), counts as exact, so the companies sharing the word do not bury it; "Bank for
        # International Settlements" does not open with just "bank" and stays after the companies (the coordinator, 26 Dec 2026)
        if d["level"] == "knowledge" and exact and any(h in (ql, ql + "s") for h in (x.strip() for x in re.split(r"[:,]", name))):
            exact = 0
        hits.append((tm, exact, GROUP_RANK[d["level"]], d["name"], {"kind": "doc", "level": d["level"], "title": d["name"], "to": _hub_to(d),
                                                                   "sub": content.eyebrow(d, "quick"), "coming": _coming(d)}))
    for c in companies:
        tm = 0 if c["name"].lower().startswith(first) or c["symbol"].lower().startswith(first) else 1
        exact = 0 if ql in (c["name"].lower(), c["symbol"].lower()) else 1
        hits.append((tm, exact, GROUP_RANK["company"], c["name"], c))
    hits.sort(key=lambda h: (h[0], h[1], h[2], h[3]))
    return [h[4] for h in hits][:12]


async def _unlisted_results(request: Request, q: str, room: int) -> List[Dict[str, Any]]:
    """Task #806 (FinLit AI A12b): the unlisted companies whose name or alias matches, each opening its industry doc like a listed company, its
    line saying it is unlisted (finlit/unlisted/api.py find). `symbol` is only the list's key here ("unlisted:<key>"), never a stock symbol."""
    if room <= 0:
        return []
    from ..unlisted.api import find
    try:
        async with request.app.state.store.pool.acquire() as conn:
            hits = await find(conn, q, room)
    except Exception:                       # the unlisted table not answering never hides the docs and the listed companies
        import logging
        logging.getLogger(__name__).warning("learn search: the unlisted companies could not be read", exc_info=True)
        return []
    out: List[Dict[str, Any]] = []
    for h in hits:
        near = _nearest(h["docId"])
        if not near:
            continue
        coming = _coming(near)
        out.append({"kind": "company", "symbol": f"unlisted:{h['key']}", "name": h["name"], "title": h["name"], "to": _hub_to(near),
                    "coming": coming, "unlisted": True,
                    "sub": f"Unlisted ({h['ownershipWords']}) · " + (f"its doc, {near['name']}, is coming" if coming else f"opens its doc: {near['name']}")})
    return out


@router.get("/search")
async def search(request: Request, q: str = ""):
    await _open(request)
    q = (q or "")[:60]
    comps: List[Dict[str, Any]] = []
    if len(q.strip()) >= 2:
        async with request.app.state.store.pool.acquire() as conn:
            rows = await conn.fetch("""SELECT k.symbol, coalesce(c.name, k.symbol) AS name, k.sector, k.industry, k.basic_industry
                                       FROM company_classification k LEFT JOIN companies c ON c.symbol = k.symbol
                                       WHERE upper(k.symbol) = upper($1) OR c.name ILIKE $2 OR c.name ILIKE $3
                                       ORDER BY (upper(k.symbol) = upper($1)) DESC, (c.name ILIKE $2) DESC, c.name LIMIT 8""",
                                    q.strip(), q.strip() + "%", "% " + q.strip() + "%")
        for r in rows:
            sid = _sub_id(dict(r))
            near = _nearest(sid) if sid else None
            if near:
                coming = _coming(near)
                comps.append({"kind": "company", "symbol": r["symbol"], "name": r["name"], "title": r["name"], "to": _hub_to(near), "coming": coming,
                              "sub": f"Its doc, {near['name']}, is coming" if coming else f"Opens its doc: {near['name']}"})
        comps += await _unlisted_results(request, q.strip(), 8 - len(comps))
    return _json({"q": q, "results": rank_docs(q, comps)}, headers={"Cache-Control": "private, max-age=60", "Vary": "Cookie"})


@router.get("/index")
async def index(request: Request):
    """The published sector-family docs by name (E2): the screeners mark an industry that has a doc without asking once per row. Public, the same
    for every plan (names and addresses only); private, since a switched-off flag still answers admins."""
    await _open(request)
    seen, out = set(), []
    for d in tree.phase1():
        if d["family"] != "A" or d["level"] not in ("industry", "sub"):
            continue
        k = (d["level"], d["name"])
        if k not in seen:
            seen.add(k)
            out.append({"name": d["name"], "level": d["level"], "to": _published(d)})
    return _json({"docs": out}, headers={"Cache-Control": "private, max-age=300"})


@router.get("/entity")
async def entity(request: Request, symbol: str = "", name: str = ""):
    """The doc of a company (E1) or of an industry / sub-industry name (E2), with the doc_tiles line: first line, company count, Pulse state, latest change."""
    await _open(request)
    async with request.app.state.store.pool.acquire() as conn:
        d = None
        if symbol:
            r = await conn.fetchrow("SELECT sector, industry, basic_industry FROM company_classification WHERE symbol = upper($1)", symbol.strip()[:24])
            sid = _sub_id(dict(r)) if r else None
            d = tree.by_id().get(sid) if sid else None
        elif name:
            key = tree.slug(name)
            d = next((x for x in tree.doc_list() if x["family"] == "A" and x["level"] in ("sub", "industry") and tree.slug(x["name"]) == key), None) \
                or next((x for x in tree.doc_list() if x["family"] == "A" and tree.slug(x["name"]) == key), None)
        near = _nearest(d["doc_id"]) if d else None
        if not near:
            return _json({"doc": None}, headers={"Cache-Control": "private, max-age=300", "Vary": "Cookie"})
        b = live.board()
        n = await live.company_count(conn, near)
        ch = await _changes(conn, [near["doc_id"]], None, 1)
        glance = await conn.fetchval("SELECT answer_line FROM doc_section WHERE doc_id = $1 AND view = 'quick' AND section_key = 'glance' AND is_current AND NOT held",
                                     near["doc_id"])
    st = live.state_for(near, b)
    first = glance or live.lead_for("t1_glance", {"companies": n, "state": st}, near)
    return _json({"doc": {"doc_id": near["doc_id"], "name": near["name"], "level": near["level"], "to": _published(near), "exact": near is d},
                  "line": re.sub(r"<[^>]+>", "", first or ""), "companies": n, "state": st,
                  "change": {"date": ch[0]["date"], "text": first_sentence(ch[0]["html"])} if ch else None},
                 headers={"Cache-Control": "private, max-age=300", "Vary": "Cookie"})


def first_sentence(html: str) -> str:
    """The first sentence of a stored change line as plain text (E1's one line). Pure: tested."""
    text = " ".join(html_lib.unescape(re.sub(r"<[^>]+>", "", html or "")).split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:240]


def cite_label(doc: str, section: str, as_of: Optional[str]) -> str:
    return f"From {doc} › {section}" + (f" · {_day(as_of)}" if as_of else "")


@router.get("/ai")
async def ai_read(request: Request, id: str = "", q: str = ""):
    """FinLit AI's read of one doc (spec 10): only the sections this member's plan opens (the chunks of the locked ones are never read), each with its
    citation and link. A question names its section by title ("Explain 'Indicators to watch' in plain words") or by its words (chunker.route)."""
    ctx = await _open(request)
    p = "/" + (id or "").strip().strip("/").split("?")[0].split("#")[0]
    d = tree.by_slug().get(p)
    if d is None and q:
        docs, _ = chunker.route(q, None, _syn())
        d = tree.by_slug().get(docs[0]) if docs else None
    if not d or d.get("phase") != 1:
        found: Dict[str, Any] = {"found": False, "docs": [{"name": x["name"], "to": _published(x)} for x in tree.phase1() if not x.get("canonical")][:60]}
        if q:
            # task #760: no doc named, but the question may be answered somewhere in the library: the best pieces of every doc this plan opens
            async with request.app.state.store.pool.acquire() as conn:
                found["pieces"] = await _pieces(conn, q, access.doc_plan(ctx), None, 6)
            if found["pieces"]:
                found["rule"] = PIECE_RULE
            # the Knowledge Centre, apart: its pages that answer the question on their own lines, under the answer (title, question, date, link)
            deeper = piece_search.go_deeper(q, {x["doc_id"] for x in found["pieces"]})
            if deeper:
                found["go_deeper"] = deeper
        return _json(found)
    if d.get("canonical"):
        d = tree.by_slug()[d["canonical"]]
    async with request.app.state.store.pool.acquire() as conn:
        # task #760: the pieces of this doc, Quick view and Full report, that answer the question best: the Full report's text reaches FinLit AI
        # (the sections below are the Quick view's, each cut at 220 words, so a deep report's company snapshots and risks never did)
        best = await _pieces(conn, q, access.doc_plan(ctx), [d["doc_id"]], 5) if q else []
        out = await doc_payload(conn, d, "quick", ctx, record=False)
        if out is None:
            return _json({"found": False})
        named = re.findall(r"[‘'\"“]([^’'\"”]{3,80})[’'\"”]", q or "")
        _, hint = chunker.route(q or "")
        pick = [s["key"] for s in out["sections"] if any(n.lower() == s["title"].lower() for n in named)] or [k for k in hint if any(s["key"] == k for s in out["sections"])]
        rows = []
        for s in out["sections"]:
            if s.get("held"):
                continue                       # rework point 2: a held section is never read, cited or listed (only an administrator's page carries it)
            opened = not s.get("locked") and not s.get("writing")
            cite = cite_label(out["title"], s["title"], out.get("as_of"))
            item = {"key": s["key"], "section": s["title"], "answer_line": re.sub(r"<[^>]+>", "", s.get("lead") or ""), "cite": cite, "link": f"{out['to']}#{s['key']}"}
            if not opened:
                item["not_read"] = "locked for this plan" if s.get("locked") else "not published yet"
            elif s["key"] in pick or not pick:
                prose, trows = chunker._text(s.get("body_html") or "")
                item["text"] = " ".join(prose.split()[:220])
                item["rows"] = trows[:4] if s["key"] in pick else trows[:2]
                if s.get("data"):
                    item["data"] = s["data"]
            rows.append(item)
            CITES[f"{out['to']}#{s['key']}"] = out.get("as_of") or ""
        while len(CITES) > 500:
            CITES.popitem(last=False)
        kpi_table = None
        try:    # task #763 (FinLit AI A2): the industry's KPIs from its companies' filings, beside the doc's own text
            from ..ask import kpis as kpi_mod
            key = kpi_mod.INDUSTRY.get(d.get("industry") or "")
            if key:
                kpi_table = kpi_mod.compact_industry(await kpi_mod.for_industry(conn, key, limit=25), limit=25)
                if not kpi_table["companies"]:
                    kpi_table = None
        except Exception:
            import logging
            logging.getLogger(__name__).warning("learn ai: the industry KPIs could not be read", exc_info=True)
        await conn.execute("INSERT INTO doc_question_log (member_plan, question, routed_doc_id, sections_used, asked_from) VALUES ($1, $2, $3, $4, $5)",
                           access.doc_plan(ctx), (q or "")[:500], d["doc_id"], pick, "section:" + d["doc_id"] + "#" + pick[0] if pick else "page:" + d["doc_id"])
    return _json({"found": True, "doc": out["title"], "doc_id": d["doc_id"], "as_of": out.get("as_of"), "link": out["to"], "sections_picked": pick,
                  "sections": rows, **({"pieces": best} if best else {}), **({"kpis": kpi_table} if kpi_table else {}),
                  "rule": "Name the doc, the section and the as-of date; give the figures as the page shows them; describe, never advise."
                          + (" " + PIECE_RULE if best else "") + (" " + kpi_mod.RULE if kpi_table else "")})


PIECE_RULE = ("pieces: the parts of the docs (each sub-heading, company profile or question of a section) that answer the question best, Full "
              "reports included, in order; read them first and cite each by its cite line.")


PIECE_LINKS: "OrderedDict[str, List[Dict[str, str]]]" = OrderedDict()     # question -> the links of its best pieces, for the answer's chips


def _qkey(q: Any) -> str:
    return " ".join(str(q or "").lower().split())[:300]


def remember_pieces(q: str, got: List[Dict[str, Any]]) -> None:
    """The first two pieces a question found, kept (500 questions at most) so the answer's "Read on FinLit" chips open those exact sections. This
    memory is shared by everyone in the process, so it holds only what every plan may see: a free piece's citation, and for a paid piece the doc and
    section (the locked stub every plan sees) without the piece's own heading."""
    if got:
        PIECE_LINKS[_qkey(q)] = [{"to": g["link"], "label": g["cite"] if g.get("access") == "free"
                                  else piece_search.cite_of(g["doc"], g["section"], "", g.get("as_of"))} for g in got[:2]]
        PIECE_LINKS.move_to_end(_qkey(q))
        while len(PIECE_LINKS) > 500:
            PIECE_LINKS.popitem(last=False)


def piece_chips(q: Any) -> List[Dict[str, str]]:
    """The chips of the pieces a question found (task #760), [] when it found none in this process."""
    return list(PIECE_LINKS.get(_qkey(q)) or [])


async def _pieces(conn, q: str, plan: str, doc_ids: Optional[List[str]], limit: int) -> List[Dict[str, Any]]:
    """The best pieces for a question (learn/search.py), never raising: a failed search leaves the answer to the sections."""
    try:
        qv, model = piece_search.query_vector(q)
        got = await piece_search.search(conn, q, plan, doc_ids=doc_ids, limit=limit, qv=qv, model=model)
        remember_pieces(q, got)
        return content.mark_passed_pieces(got)
    except Exception:
        import logging
        logging.getLogger(__name__).warning("learn pieces: the search failed", exc_info=True)
        return []


@router.get("/pieces")
async def pieces(request: Request, q: str = "", id: str = "", symbols: str = "", limit: int = 6):
    """FinLit AI's search of the Learn docs' pieces (task #760): only what this member's plan opens (paid text never reaches a plan that cannot open
    it), each piece with its citation and link. `id` narrows to one doc (its address), `symbols` to the pieces about those companies."""
    ctx = await _open(request)
    q = (q or "")[:300]
    if len(q.strip()) < 2 and not symbols.strip():
        return _json({"pieces": [], "searched": "nothing asked"})
    docs = None
    if id:
        p = "/" + id.strip().strip("/").split("?")[0].split("#")[0]
        d = tree.by_slug().get(p)
        if d is None or d.get("phase") != 1:
            return _json({"pieces": [], "searched": "no doc at this address"})
        docs = [(tree.by_slug()[d["canonical"]] if d.get("canonical") else d)["doc_id"]]
    syms = [x.strip().upper() for x in symbols.split(",") if x.strip()][:5] or None
    qv = None
    async with request.app.state.store.pool.acquire() as conn:
        try:
            qv, model = piece_search.query_vector(q)
            got = await piece_search.search(conn, q, access.doc_plan(ctx), doc_ids=docs, limit=max(1, min(10, limit)), qv=qv, model=model, symbols=syms)
            remember_pieces(q, got)
            got = content.mark_passed_pieces(got)
        except Exception:
            import logging
            logging.getLogger(__name__).warning("learn pieces: the search failed", exc_info=True)
            got = []
    deeper = piece_search.go_deeper(q, {x["doc_id"] for x in got}) if not docs and q.strip() else []
    return _json({"pieces": got, **({"go_deeper": deeper} if deeper else {}), "searched": "one doc" if docs else "every Learn doc", "meaning": qv is not None,
                  "rule": "Cite each piece by its cite line (doc › section › heading · as-of date); give the figures as the piece shows them; "
                          "describe, never advise."})


@router.put("/follow/{doc_id}")
async def follow(request: Request, doc_id: str, ctx: Ctx = Depends(secure_ctx)):
    await _open(request)
    d = tree.by_id().get(doc_id[:120])
    if not d or d.get("phase") != 1:
        raise fail(404, "not_found", "No such doc.")
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO doc_follow (member_id, doc_id, source) VALUES ($1, $2, 'manual') ON CONFLICT DO NOTHING", ctx.user_id, doc_id)
    return _json({"following": True})


@router.delete("/follow/{doc_id}")
async def unfollow(request: Request, doc_id: str, ctx: Ctx = Depends(secure_ctx)):
    await _open(request)
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_follow WHERE member_id = $1 AND doc_id = $2", ctx.user_id, doc_id[:120])
    return _json({"following": False})


def chips(args: Dict[str, Any]) -> List[Dict[str, str]]:
    """E5: the citation chips of an answer that read a doc (ask/pages.page_links): the section the question named, else the doc. Pure but for the
    as-of dates the /ai read remembered."""
    p = "/" + str(args.get("id") or "").strip().strip("/").split("?")[0].split("#")[0]
    d = tree.by_slug().get(p)
    if not d or d.get("phase") != 1:
        return piece_chips(args.get("query")) or [{"to": "/learn", "label": "FinLit Learn"}]
    d = tree.by_slug()[d["canonical"]] if d.get("canonical") else d
    q = str(args.get("query") or "")
    named = re.findall(r"[‘'\"“]([^’'\"”]{3,80})[’'\"”]", q)
    built = content.stored(d["doc_id"], "quick")
    built = loader.checked(built)[0] if built else {"sections": [], "title": d["name"]}
    out = []
    for s in built["sections"]:
        if s.get("held"):
            continue                           # rework point 2: never a chip to a section members do not see
        if any(n.lower() == s["title"].lower() for n in named):
            to = f"{d['slug']}#{s['key']}"
            out.append({"to": to, "label": cite_label(built["title"], s["title"], CITES.get(to))})
    if not out and not named:      # task #760: no section named: the pieces of this doc the question found, else the doc
        out = [c for c in piece_chips(q) if c["to"].split("?")[0].split("#")[0] == d["slug"]]
    return out or [{"to": d["slug"], "label": f"From {built['title']}"}]


# ------------------------------------------------------------------------------------------------------------------------ task #764 (plan A5)
@admin.get("/versions")
async def admin_versions(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """Section versions measured now (rows, old rows, sizes, the archive), the last nightly run's result (and what it took out while the switch
    learn_version_trim is on), and each deep report's live figures: the date they are of and when they were worked out."""
    from . import versions
    async with request.app.state.store.pool.acquire() as conn:
        now = await versions.measure(conn)
        last = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", versions.META_KEY)
        figs = await conn.fetch("SELECT doc_id, industry, as_of, made_at, (SELECT count(*) FROM jsonb_object_keys(figures -> 'companies')) AS companies "
                                "FROM doc_figures ORDER BY doc_id")
        switch = await versions.switch_on(conn)
    return _json({"switch": switch, "now": now, "lastNight": jsonx.loads(last) if isinstance(last, (str, bytes)) else last,
                  "figures": [{"docId": r["doc_id"], "industry": r["industry"], "asOf": r["as_of"].isoformat() if r["as_of"] else None,
                               "madeAt": r["made_at"].isoformat(), "companies": r["companies"]} for r in figs]},
                 headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------------------------------ task #890 (A14, L4)
@admin.get("/source-marks")
async def admin_source_marks(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """The deep reports' filing marks in this website process (learn/sourcemarks.py): report views served, those with marks, the marks added,
    the views served unmarked because of an error (fail-open) with the last error, and the last view's time."""
    from . import sourcemarks
    return _json(dict(sourcemarks.STATS, cachedViews=len(sourcemarks._CANDS), cachedGroups=len(sourcemarks._NAMES)), headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------------------------------ task #766 (point 7)
async def held_sections(conn) -> Dict[str, Any]:
    """Every Learn section held from members now, with the open check results that hold it, and each deep report's sections as stored against
    its file (a section of the file the page does not send, held or missing, is named). The team's comparison of 18 Dec 2026 found the Banks
    Full report sending 15 of its 17 sections live while the same file and code send 17 locally; this says why at once."""
    rows = await conn.fetch("SELECT doc_id, view, section_key, title, version, as_of FROM doc_section WHERE is_current AND held "
                            "ORDER BY doc_id, view, section_no")
    why = await conn.fetch("SELECT doc_id, view, section_key, level, rule, detail, run_at FROM check_result WHERE resolved_at IS NULL "
                           "ORDER BY doc_id, view, section_key, level, run_at DESC")
    reasons: Dict[Tuple[str, str, Optional[str]], List[Dict[str, Any]]] = {}
    for r in why:
        reasons.setdefault((r["doc_id"], r["view"], r["section_key"]), []).append(
            {"level": r["level"], "rule": r["rule"], "detail": r["detail"], "runAt": r["run_at"].isoformat() if r["run_at"] else None})
    held = [{"docId": r["doc_id"], "view": r["view"], "key": r["section_key"], "title": r["title"], "version": r["version"],
             "asOf": r["as_of"].isoformat() if r["as_of"] else None,
             "reasons": reasons.get((r["doc_id"], r["view"], r["section_key"]), [])} for r in rows]
    deep = []
    for doc_id in sorted(pack.deep_ids()):
        want = [s["key"] for s in (pack.doc(doc_id, "full") or {}).get("sections") or []]
        got = await conn.fetch("SELECT section_key, held FROM doc_section WHERE doc_id = $1 AND view = 'full' AND is_current", doc_id)
        have = {r["section_key"]: r["held"] for r in got}
        deep.append({"docId": doc_id, "fileSections": len(want), "sent": sum(1 for k in want if k in have and not have[k]),
                     "held": [k for k in want if have.get(k)], "missing": [k for k in want if k not in have]})
    return {"held": held, "deep": deep}


@admin.get("/held")
async def admin_held(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """Task #766 (point 7): the held Learn sections with their reasons, and each deep report's sections as stored against its file."""
    async with request.app.state.store.pool.acquire() as conn:
        out = await held_sections(conn)
    return _json(out, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------------------------------ task #802 (plan C1)
@admin.get("/facts")
async def admin_facts(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """Every doc's nightly facts as kept: when they were worked out, and the docs whose written figures moved (what moved, and since when), the
    newest first: the list the rewrite step (C3) starts from."""
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT doc_id, level, grp, as_of, digest, moved, moved_at, made_at FROM doc_facts ORDER BY moved_at DESC NULLS LAST, doc_id")
    out = [{"docId": r["doc_id"], "level": r["level"], "group": r["grp"], "asOf": r["as_of"].isoformat() if r["as_of"] else None,
            "madeAt": r["made_at"].isoformat(), "movedAt": r["moved_at"].isoformat() if r["moved_at"] else None,
            "moved": jsonx.loads(r["moved"]) if isinstance(r["moved"], (str, bytes)) else r["moved"]} for r in rows]
    return _json({"docs": len(out), "moved": sum(1 for x in out if x["movedAt"]), "items": out}, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------------------------------ task #838 (plan C3)
class RewriteIn(BaseModel):
    doc_id: str = Field(pattern=r"^A-[ISBM]-[a-z0-9\-]{3,160}$")
    view: str = Field(default="full", pattern=r"^(quick|full)$")
    section_key: str = Field(pattern=r"^[a-z0-9_\-]{1,40}$")
    lead: str = Field(default="", max_length=600)
    body_html: str = Field(min_length=1, max_length=60000)
    written_by: str = Field(min_length=1, max_length=120)
    facts_digest: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")


@admin.get("/rewrites/queue")
async def admin_rewrite_queue(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """The Full reports flagged by the nightly facts and the sections still to rewrite (plan C3)."""
    from . import rewrites
    async with request.app.state.store.pool.acquire() as conn:
        items = await rewrites.queue(conn)
    return _json({"docs": len(items), "sections": sum(len(x["sections"]) for x in items), "items": items}, headers={"Cache-Control": "no-store"})


@admin.get("/rewrites/brief/{doc_id}")
async def admin_rewrite_brief(request: Request, doc_id: str, ctx: Ctx = Depends(admin_ctx)):
    """What a writer needs to rewrite one doc's flagged sections: what moved, tonight's facts, the sections' text and the rules."""
    from . import rewrites
    async with request.app.state.store.pool.acquire() as conn:
        b = await rewrites.brief(conn, doc_id)
    if not b:
        raise fail(404, "not_found", "No Full report with nightly facts by that id.")
    return _json(b, headers={"Cache-Control": "no-store"})


@admin.post("/rewrites")
async def admin_rewrite_submit(request: Request, body: RewriteIn, ctx: Ctx = Depends(admin_ctx)):
    """One rewritten section: audited, then published (laid over at the next learn-docs run) or held with its reasons, never shown."""
    from . import rewrites
    async with request.app.state.store.pool.acquire() as conn:
        out = await rewrites.submit(conn, body.doc_id, body.section_key, body.lead, body.body_html, body.written_by, body.view, body.facts_digest)
    return _json(out, headers={"Cache-Control": "no-store"})


@admin.get("/rewrites")
async def admin_rewrites(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """Every rewrite kept, newest first: published, held (with its reasons) and superseded."""
    from . import rewrites
    async with request.app.state.store.pool.acquire() as conn:
        rows = await rewrites.listing(conn)
    return _json({"items": rows, "held": sum(1 for r in rows if r["status"] == "held")}, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------------------------------------------------------------ task #845 (plan C4)
class WatchIn(BaseModel):
    kind: str = Field(pattern=r"^(company|topic)$")
    value: str = Field(min_length=1, max_length=60)


@router.get("/watch")
async def my_watches(request: Request, ctx: Ctx = Depends(user_ctx)):
    """The member's "tell me when": the documents they follow, and the companies and topics they watch in Learn's updates."""
    from . import tellme
    async with request.app.state.store.pool.acquire() as conn:
        items = await tellme.watches(conn, ctx.user_id)
        docs = [{"docId": r["doc_id"], "name": r["name"], "to": r["canonical_slug"] or r["slug"]} for r in await conn.fetch(
            "SELECT f.doc_id, d.name, d.slug, d.canonical_slug FROM doc_follow f JOIN doc d USING (doc_id) WHERE f.member_id = $1 ORDER BY f.created_at",
            ctx.user_id)]
    return _json({"watches": items, "docs": docs, "max": tellme.MAX_WATCHES}, headers={"Cache-Control": "no-store"})


@router.put("/watch")
async def add_watch(request: Request, body: WatchIn, ctx: Ctx = Depends(secure_ctx)):
    from . import tellme
    async with request.app.state.store.pool.acquire() as conn:
        w, why = await tellme.add_watch(conn, ctx.user_id, body.kind, body.value)
    if not w:
        raise fail(400, "watch_refused", why or "That could not be added.")
    return _json({"watch": w}, headers={"Cache-Control": "no-store"})


@router.delete("/watch/{watch_id}")
async def remove_watch(request: Request, watch_id: int, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM learn_watch WHERE id = $1 AND member_id = $2", watch_id, ctx.user_id)
    return _json({"removed": True}, headers={"Cache-Control": "no-store"})
