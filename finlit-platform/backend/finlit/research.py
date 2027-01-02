"""Task #804 (FinLit AI plan D5, "research on demand"): a sourced report for any listed company, a comparison of 2 to 4 companies, or an industry,
built in seconds from FinLit's own data, with no outside model (the owner's zero budget, docs/finlit-ai/NO-API.md), every figure audited before
it is shown.

  POST /api/research   {kind: "company" | "compare" | "industry", symbols?: [..], industry?: "banks" | "cement" | "it" | "pharma" | "autos"}
  GET  /api/research/{id}, GET /api/research (the member's own, newest 20)

What a report reads, as the member (MemberGateway: their plan, exactly what the website shows them):
  - the company card (the top of the company page: classification, price, key figures, returns, FinLit Prism on a plan that has it,
    strengths and watch-outs), the quarterly and yearly results (get_financials);
  - the industry measures read from filings, each with its document and page (company_kpis, task #763);
  - the checked articles of the company's newest filings (doc_articles, task #620: every point checked on its page);
  - for an industry: its measures across companies and FinLit Learn's pieces on it.
Then the text is written by code from those reads (figures copied, never worked out), every line passes the advice check, and the B4 figure
check (ask/figcheck.py) traces each figure to a read; a line whose figure is not found in what was read is left out. The report says how many
figures were traced. Kept per member in research_reports (migration 270); the same report asked again the same day (India time) on the same
plan is served from it. At most RESEARCH_PER_DAY a day per member (Redis; fails open). Describe, never advise.
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .auth.routes import fail, ip_of, limit, secure_ctx, user_ctx
from .auth.service import VIEW_AS_HEADER, Ctx, cookie_name

log = logging.getLogger("finlit.research")
router = APIRouter(prefix="/api/research", tags=["research"])
NO_STORE = {"Cache-Control": "no-store"}
RESEARCH_PER_DAY = 30
READ_SECONDS = 25.0
SYMBOL = re.compile(r"^[A-Z0-9&\-.]{1,20}$")
QUARTERS = 5
YEARS = 5
DISCLAIMER = "Describes companies and industries from their filings and FinLit's data; not a recommendation. Information only, not investment advice."


class ResearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["company", "compare", "industry"]
    symbols: List[str] = Field(default_factory=list, max_length=4)
    industry: Optional[str] = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def by_kind(self) -> "ResearchIn":
        self.symbols = list(dict.fromkeys(s.strip().upper() for s in self.symbols if s and s.strip()))
        if any(not SYMBOL.fullmatch(s) for s in self.symbols):
            raise ValueError("bad symbol")
        if self.kind == "company" and len(self.symbols) != 1:
            raise ValueError("a company report takes one symbol")
        if self.kind == "compare" and not 2 <= len(self.symbols) <= 4:
            raise ValueError("a comparison takes 2 to 4 symbols")
        if self.kind == "industry":
            from .ask.kpis import INDUSTRY_NAME
            if self.industry not in INDUSTRY_NAME:
                raise ValueError(f"industry is one of: {', '.join(INDUSTRY_NAME)}")
        return self


# ---------------------------------------------------------------------------------------------------- writing (pure)
def _num(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _indian(n: int) -> str:
    """12345678 -> "1,23,45,678" (the Indian grouping a member reads). Pure."""
    s = str(abs(n))
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ("-" if n < 0 else "") + ",".join(groups + [tail]) if groups else ("-" if n < 0 else "") + tail


def fmt(v: Optional[float]) -> str:
    """A figure as a member reads it: Indian grouping from 1,000 (₹1,92,113), two decimals at most below. Pure: tested."""
    if v is None:
        return "–"
    if abs(v) >= 1000:
        return _indian(int(round(v)))
    return f"{v:,.2f}".rstrip("0").rstrip(".")


# the owner's signed-in check (21 Dec 2026): "192113 Rs crore" read raw; a value is written with its unit as a member reads it
_UNIT_SHOWN = {"cr": ("₹", " Cr"), "₹ cr": ("₹", " Cr"), "rs": ("₹", ""), "rs_t": ("₹", " per tonne"), "usd_mn": ("US$", " million"), "%": ("", "%"),
               "mt": ("", " million tonnes"), "mtpa": ("", " MTPA"), "x": ("", "x"), "units": ("", " units"), "count": ("", "")}


def shown(v: Dict[str, Any]) -> str:
    """One industry measure as the report shows it: "₹1,92,113 Cr (FY26) [Investor presentation, 2026-10-20, p.12]". Pure: tested."""
    num = _num(v.get("value"))
    pre, post = _UNIT_SHOWN.get(str(v.get("unit") or "").lower(), ("", f" {v.get('unit')}" if v.get("unit") else ""))
    body = f"{pre}{fmt(num)}{post}" if num is not None else str(v.get("value"))
    d = v.get("document") or {}
    cite = (cited(f"{d.get('kind')}, {d.get('filed')}, p.{d.get('page')}", d.get("link"), d.get("page")) if v.get("source") == "filing"
            else "[FinLit, the yearly statements]")
    return f"{body} ({v.get('period')}) {cite}"


def cited(label: str, link: Any, page: Any = None) -> str:
    """A source as the report writes it: "[label](link#page=N)", a link the answer panel draws (components/AnswerText), opening the filing at
    its page; "[label]" when FinLit holds no https address for it. Pure: tested."""
    url = str(link or "").strip()
    if not re.fullmatch(r"https://[^\s()\[\]<>\"']+", url):
        return f"[{label}]"
    if isinstance(page, int) and page > 0 and "#" not in url:
        url += f"#page={page}"
    return f"[{label}]({url})"


def _env(text: Any) -> Dict[str, Any]:
    try:
        env = json.loads(text) if isinstance(text, str) else {}
    except ValueError:
        env = {}
    return env if isinstance(env, dict) else {}


def overview(card: Dict[str, Any], as_of: Optional[str]) -> List[str]:
    """The company card as lines: name and classification, price, key figures with their period, returns, FinLit Prism. Pure: tested."""
    sym = str(card.get("symbol") or "")
    prof = card.get("profile") if isinstance(card.get("profile"), dict) else {}
    tax = card.get("classification") if isinstance(card.get("classification"), dict) else {}
    name = prof.get("name") or prof.get("companyName") or sym
    where = " · ".join(str(x) for x in (tax.get("sector") or prof.get("sector"), tax.get("industry") or prof.get("industry")) if x)
    out = [f"**{name}** ({sym})" + (f": {where}" if where else "") + "."]
    q = card.get("quote") if isinstance(card.get("quote"), dict) else {}
    price = _num(q.get("price"))
    if price:
        out.append(f"- Price ₹{fmt(price)}" + (f" on {str(q.get('asOf'))[:10]}" if q.get("asOf") else ""))
    for m in [m for m in (card.get("keyMetrics") or []) if isinstance(m, dict) and _num(m.get("value")) is not None][:10]:
        unit = str(m.get("unit") or "")
        v = fmt(_num(m["value"]))
        val = f"{v}%" if unit == "%" else f"₹{v} Cr" if unit in ("Cr", "₹ Cr") else f"{v}{'x' if unit == 'x' else (' ' + unit if unit else '')}"
        out.append(f"- {m.get('label') or m.get('key')}: {val}" + (f" ({m['period']})" if m.get("period") else ""))
    rets = [r for r in (card.get("returns") or []) if isinstance(r, dict) and _num(r.get("price")) is not None][:6]
    if rets:
        out.append("- Price returns: " + "; ".join(f"{r.get('period')} {_num(r['price']):+.1f}%" for r in rets) + (f" (as of {as_of[:10]})" if as_of else ""))
    prism = card.get("finlitPrism") if isinstance(card.get("finlitPrism"), dict) else {}
    score = _num(prism.get("score") if prism.get("score") is not None else prism.get("final"))
    if score is not None and prism.get("label"):
        out.append(f"- Prism Fundamental (FinLit Prism): {fmt(score)} of 100 ({prism['label']})")
    return out


def notes_of(card: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """FinLit's own strengths and watch-outs of the company page (rule texts), as written there. Pure."""
    def texts(xs: Any) -> List[str]:
        out = []
        for x in xs or []:
            t = x.get("text") or x.get("title") or x.get("label") if isinstance(x, dict) else x
            if isinstance(t, str) and t.strip():
                out.append(t.strip())
        return out[:5]
    return texts(card.get("strengths")), texts(card.get("watchouts"))


def results_table(fin: Dict[str, Any], n: int) -> List[str]:
    """Revenue and net profit by period, as a table (₹ crore), copied from the statements. Pure: tested."""
    pl = fin.get("profitAndLoss") if isinstance(fin.get("profitAndLoss"), dict) else {}
    periods = list(pl.get("periods") or [])[-n:]
    rows = pl.get("rows") or {}
    if not periods:
        return []
    lines = ["| Period | " + " | ".join(str(p) for p in periods) + " |", "|---|" + "---|" * len(periods)]
    for key, label in (("revenue", "Revenue (₹ Cr)"), ("net_profit", "Net profit (₹ Cr)")):
        vals = list(rows.get(key) or [])[-n:]
        if vals and any(_num(v) is not None for v in vals):
            lines.append(f"| {label} | " + " | ".join(fmt(_num(v)) for v in vals) + " |")
    return lines if len(lines) > 2 else []


def kpi_lines(kp: Dict[str, Any]) -> List[str]:
    """Each industry measure's newest value with its period and its document and page (kpis.said). Pure."""
    out = []
    for m in kp.get("measures") or []:
        vals = m.get("values") or []
        if vals:
            out.append(f"- {m['label']}: {shown(vals[0])}" + (f"; before: {shown(vals[1])}" if len(vals) > 1 else ""))
    return out[:12]


def article_lines(arts: Sequence[Dict[str, Any]], per: int = 3) -> List[str]:
    """The checked articles' points, each with its document and page. Pure."""
    out: List[str] = []
    for a in arts:
        out.append(f"From the {a.get('document')}, filed {a.get('filed')}:")
        n = 0
        for sec, pts in (a.get("sections") or {}).items():
            for p in pts:
                if n >= per * 3:
                    break
                label = f"{a.get('document')}, {a.get('filed')}, p.{p['page']}"
                out.append(f"- {sec}: {p['point']} {cited(label, a.get('link'), p.get('page'))}")
                n += 1
    return out


def compare_table(cards: Sequence[Dict[str, Any]]) -> List[str]:
    """Key figures side by side, each company's own value and period. Pure: tested."""
    keys: List[Tuple[str, str]] = []
    for c in cards:
        for m in c.get("keyMetrics") or []:
            if isinstance(m, dict) and m.get("key") and (m["key"], m.get("label") or m["key"]) not in keys:
                keys.append((m["key"], m.get("label") or m["key"]))
    if not cards or not keys:
        return []
    head = "| Measure | " + " | ".join(str(c.get("symbol")) for c in cards) + " |"
    lines = [head, "|---|" + "---|" * len(cards)]
    for k, label in keys[:12]:
        cells = []
        for c in cards:
            m = next((m for m in c.get("keyMetrics") or [] if isinstance(m, dict) and m.get("key") == k), None)
            v = _num(m.get("value")) if m else None
            unit = str((m or {}).get("unit") or "")
            val = (f"{fmt(v)}%" if unit == "%" else f"₹{fmt(v)} Cr" if unit in ("Cr", "₹ Cr", "cr") else f"{fmt(v)}{'x' if unit == 'x' else (' ' + unit if unit else '')}")
            cells.append("–" if v is None else val + (f" ({m['period']})" if m.get("period") else ""))
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return lines


def industry_table(t: Dict[str, Any], limit: int = 25) -> List[str]:
    """An industry's measures across its companies: each company's newest value of each measure, with its period. Pure."""
    out: List[str] = []
    for m in (t.get("measures") or [])[:8]:
        rows = [r for r in (m.get("companies") or m.get("values") or []) if isinstance(r, dict)][:limit]
        cells = []
        for r in rows[:10]:
            v = r.get("latest") if isinstance(r.get("latest"), dict) else r
            if isinstance(v, dict) and v.get("value") is not None:
                cells.append(f"| {r.get('symbol') or v.get('symbol')} | {shown(v)} |")
        if cells:                        # one small table a measure: the company and its newest value, period and source
            out += (["", f"| Company | {m.get('label')} |", "|---|---|"] + cells)
    return out


def learn_pieces(pieces: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The Learn pieces worth a line: a section's own intro ("Short answers to what investors ask most ...", heading = the section title) is left
    out, so a question-and-answer piece keeps its question (the owner's signed-in check, 21 Dec 2026). Pure: tested."""
    out = []
    for p in pieces:
        heading, section = str(p.get("heading") or "").strip(), str(p.get("section") or "").strip()
        if heading and heading == section and re.search(r"\bquestions?\b", section, re.I):
            continue
        out.append(p)
    return out


def learn_lines(pieces: Sequence[Dict[str, Any]]) -> List[str]:
    """Each piece as a point: its question or heading, then its text (80 words at most) and its page. Pure: tested."""
    out = []
    for p in pieces:
        heading, section = str(p.get("heading") or "").strip(), str(p.get("section") or "").strip()
        text = " ".join(html.unescape(str(p.get("text") or "")).split()[:80])
        label = html.unescape(heading if heading and heading != section else section)
        out.append(f"- **{label}:** {text}" + (f" [FinLit Learn, {p.get('cite')}]" if p.get("cite") else "") if label else f"- {text}")
    return out


def assemble(sections: Sequence[Tuple[str, List[str]]]) -> str:
    """The report's text: each section under a numbered heading, empty sections left out. Pure: tested."""
    parts = []
    for title, lines in sections:
        lines = [x for x in lines if x is not None]
        if any(x.strip() for x in lines):
            # a numbered heading ("1. Overview"): the answer panel draws it as a section (components/AnswerText), never as raw "## Overview"
            parts.append(f"{len(parts) + 1}. {title}\n" + "\n".join(lines))
    return "\n\n".join(parts)


HEADING = re.compile(r"^\d{1,2}\. [^|\n]{2,80}$")


def audit(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Tuple[str, Dict[str, Any]]:
    """Every line passes the advice check, and every figure is traced to a read (ask/figcheck.check); a line whose figure was not found is left
    out. Returns the audited text and the audit {figures, found, cut, advice}. Pure: tested."""
    from .ask import figcheck
    from .ask.service import reads_like_advice
    kept, advice = [], 0
    for line in text.split("\n"):
        if line.strip() and not line.startswith(("##", "|---")) and not HEADING.match(line) and reads_like_advice(line):
            advice += 1
            continue
        kept.append(line)
    text = "\n".join(kept)
    fc = figcheck.check(text, reads)
    cut = 0
    if fc.get("lines"):
        text, cut = figcheck.cut(text, fc)
        fc = figcheck.check(text, reads)
    return text, {"figures": fc.get("figures", 0), "found": fc.get("found", 0), "cut": cut, "advice": advice}


# ---------------------------------------------------------------------------------------------------- reading (as the member)
async def _reads(gw: Any, calls: Sequence[Tuple[str, Dict[str, Any]]], seconds: float = READ_SECONDS) -> List[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    from .ask import tools as T
    tasks = [asyncio.ensure_future(T.run(gw, n, a)) for n, a in calls]
    done, pending = await asyncio.wait(tasks, timeout=seconds)
    for p in pending:
        p.cancel()
    out = []
    for (n, a), t in zip(calls, tasks):
        if t in done and not t.cancelled() and t.exception() is None and not t.result().get("error"):
            out.append((n, a, t.result()))
    return out


async def _articles(pool: Any, symbol: str) -> List[Dict[str, Any]]:
    from .ask.articles import articles_for
    async with pool.acquire() as conn:
        links = [r["link"] for r in await conn.fetch("SELECT link FROM doc_articles WHERE symbol = $1 AND status = 'ok' ORDER BY filed DESC NULLS LAST LIMIT 2",
                                                     symbol)]
        return await articles_for(conn, links, limit=2) if links else []


async def build(gw: Any, pool: Any, body: ResearchIn) -> Dict[str, Any]:
    """The report: {title, kind, subject, text, sources, audit, disclaimer}. Never raises for a missing read: a section without data is left out
    and the report says which reads were not available."""
    from .ask import kpis
    started = time.monotonic()
    reads: List[Tuple[str, Dict[str, Any], Any]] = []
    sections: List[Tuple[str, List[str]]] = []
    missing: List[str] = []
    if body.kind in ("company", "compare"):
        calls = [("get_company_card", {"symbol": s}) for s in body.symbols]
        calls += [("get_financials", {"symbol": s, "period": "quarterly", "limit": QUARTERS}) for s in body.symbols]
        if body.kind == "company":
            calls.append(("get_financials", {"symbol": body.symbols[0], "period": "annual", "limit": YEARS}))
        got = await _reads(gw, calls)
        reads += [(n, a, r["text"]) for n, a, r in got]
        by = {(n, a.get("symbol"), a.get("period")): _env(r["text"]) for n, a, r in got}
        for n, a in calls:
            if (n, a.get("symbol"), a.get("period")) not in by:
                missing.append(f"{a.get('symbol')}: {'the company page' if n == 'get_company_card' else a.get('period') + ' results'}")
        cards = [by[("get_company_card", s, None)].get("data") or {} for s in body.symbols if ("get_company_card", s, None) in by]
        if body.kind == "company":
            sym = body.symbols[0]
            env = by.get(("get_company_card", sym, None)) or {}
            card = env.get("data") or {}
            sections.append(("Overview", overview(card, env.get("asOf")) if card else []))
            q = (by.get(("get_financials", sym, "quarterly")) or {}).get("data") or {}
            y = (by.get(("get_financials", sym, "annual")) or {}).get("data") or {}
            sections.append(("Quarterly results", results_table(q, QUARTERS) + (["", "Source: the company's results as on its FinLit page (consolidated where filed)."] if q else [])))
            sections.append(("Yearly results", results_table(y, YEARS)))
            try:
                async with pool.acquire() as conn:
                    kp = await kpis.for_company(conn, sym)
                if kp.get("measures"):
                    reads.append(("get_industry_kpis", {"symbol": sym}, json.dumps({"tool": "kpis", "data": kp}, default=str)))
                sections.append((f"{kp.get('industry') or 'Industry'} measures from the filings", kpi_lines(kp)))
            except Exception:
                missing.append(f"{sym}: the industry measures")
            try:
                arts = await _articles(pool, sym)
                if arts:
                    reads.append(("search_documents", {"symbol": sym}, json.dumps({"tool": "articles", "data": arts}, default=str)))
                sections.append(("What the newest filings say (each point checked on its page)", article_lines(arts)))
            except Exception:
                missing.append(f"{sym}: the filing articles")
            good, watch = notes_of(card)
            sections.append(("Strengths on FinLit's company page", [f"- {x}" for x in good]))
            sections.append(("Watch-outs on FinLit's company page", [f"- {x}" for x in watch]))
            title = f"{(card.get('profile') or {}).get('name') or sym}: research report"
        else:
            sections.append(("Key figures side by side", compare_table(cards)))
            for s in body.symbols:
                q = (by.get(("get_financials", s, "quarterly")) or {}).get("data") or {}
                sections.append((f"{s}: quarterly results", results_table(q, QUARTERS)))
            for c in cards:
                env = by.get(("get_company_card", c.get("symbol"), None)) or {}
                sections.append((f"{c.get('symbol')}: overview", overview(c, env.get("asOf"))[1:]))
            title = " vs ".join(body.symbols) + ": comparison"
    else:
        name = kpis.INDUSTRY_NAME[body.industry or ""]
        try:
            async with pool.acquire() as conn:
                t = await kpis.for_industry(conn, body.industry or "")
            reads.append(("get_industry_kpis", {"industry": body.industry}, json.dumps({"tool": "kpis", "data": t}, default=str)))
            table = industry_table(t)
            sections.append((f"{name}: measures from the filings, by company", table or [
                f"- FinLit holds no {name.lower()} measures read from the filings yet; the yearly statements of each company are on its page."]))
        except Exception:
            missing.append(f"{name}: the industry measures")
        try:
            got = await asyncio.wait_for(gw.json("/api/learn/pieces", {"q": name, "limit": 8}), 10.0)
            pieces = learn_pieces(list((got or {}).get("pieces") or []))[:4]
            if pieces:
                reads.append(("search_documents", {"query": name}, json.dumps({"tool": "learn", "data": {"learn": pieces}}, default=str)))
            sections.append((f"{name} in FinLit Learn", learn_lines(pieces)))
        except Exception:
            missing.append(f"{name}: FinLit Learn")
        title = f"{name}: industry research report"
    if missing:
        sections.append(("Not available in this report", [f"- {m}: FinLit could not read it just now, or it is not in your plan." for m in missing]))
    text, aud = audit(assemble(sections), reads)
    if not text.strip():
        text = "FinLit holds no data for this report yet. Nothing is guessed."
    sources = sorted({n for n, _, _ in reads})
    return {"title": title, "kind": body.kind, "subject": body.symbols or [body.industry], "text": text, "sources": sources, "audit": aud,
            "missing": missing, "disclaimer": DISCLAIMER, "seconds": round(time.monotonic() - started, 2), "builtWith": "FinLit's data, no outside model"}


# ---------------------------------------------------------------------------------------------------- the routes
def _gw(request: Request, ctx: Ctx) -> Any:
    from .ask.gateway import MemberGateway
    st = request.app.state.settings
    return MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                         cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                         origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                         view_as=request.headers.get(VIEW_AS_HEADER))


def _subject(body: ResearchIn) -> str:
    return ",".join(body.symbols) if body.kind != "industry" else str(body.industry)


def _today() -> Any:
    from .ask.service import IST
    return datetime.now(IST).date()


def _plan(ctx: Ctx) -> str:
    from .auth.entitlements import sees_all
    return "admin" if sees_all(ctx) else str(getattr(ctx, "plan_key", "") or ctx.plan)


@router.post("")
async def make(request: Request, body: ResearchIn, ctx: Ctx = Depends(secure_ctx)) -> JSONResponse:
    pool = request.app.state.store.pool
    plan = _plan(ctx)
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, report FROM research_reports WHERE user_id = $1 AND kind = $2 AND subject = $3 AND plan = $4 "
                                  "AND day = $5 ORDER BY id DESC LIMIT 1", ctx.user_id, body.kind, _subject(body), plan, _today())
    if row:
        rep = row["report"] if isinstance(row["report"], dict) else json.loads(row["report"])
        return JSONResponse({"id": row["id"], "again": True, **rep}, headers=NO_STORE)
    await limit(request, "research:day", f"u:{ctx.user_id}", RESEARCH_PER_DAY, 86400, fail_open=True)
    gw = _gw(request, ctx)
    try:
        rep = await build(gw, pool, body)
    finally:
        await gw.aclose()
    async with pool.acquire() as conn:
        rid = await conn.fetchval("INSERT INTO research_reports (user_id, kind, subject, plan, day, report) VALUES ($1, $2, $3, $4, $5, $6::jsonb) RETURNING id",
                                  ctx.user_id, body.kind, _subject(body), plan, _today(), json.dumps(rep, default=str))
    return JSONResponse({"id": rid, "again": False, **rep}, headers=NO_STORE)


@router.get("")
async def mine(request: Request, ctx: Ctx = Depends(user_ctx)) -> JSONResponse:
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, kind, subject, built_at, report->>'title' AS title FROM research_reports WHERE user_id = $1 "
                                "ORDER BY id DESC LIMIT 20", ctx.user_id)
    return JSONResponse({"reports": [{"id": r["id"], "kind": r["kind"], "subject": r["subject"], "title": r["title"], "builtAt": r["built_at"].isoformat()}
                                     for r in rows]}, headers=NO_STORE)


@router.get("/{rid}")
async def one(request: Request, rid: int, ctx: Ctx = Depends(user_ctx)) -> JSONResponse:
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, report, built_at FROM research_reports WHERE id = $1 AND user_id = $2", rid, ctx.user_id)
    if not row:
        raise fail(404, "not_found", "No such report.")
    rep = row["report"] if isinstance(row["report"], dict) else json.loads(row["report"])
    return JSONResponse({"id": row["id"], "builtAt": row["built_at"].isoformat(), **rep}, headers=NO_STORE)
