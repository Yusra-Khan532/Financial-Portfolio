"""POST /api/ask: Ask FinLit AI, answered from FinLit's own data and streamed as Server-Sent Events. GET /api/ask/quota: the questions left this month.

Silver and Gold members only (Basic keeps the instant listed questions); each plan has a monthly allowance (finlit/ask/quota.py). Events, in order:
    meta    {"limit", "used", "left", "resets", "cached"}      once, first
    status  {"text"}                                         while FinLit data is being read ("Reading the ratios (TCS)")
    since   {"askedAt", "question", "match", "changes", "newItems", "said"}   before "text", only when the member asked the same or a similar
                                                             question 1 hour to 30 days ago (task #349 PR 3, docs/ASK-AI.md "Since you last asked")
    relation {"tags": [{"kind", "text", "tip"}]}               right after meta, only when the member holds, watches or has an alert on the company
                                                             (task #349 PR 4, docs/ASK-AI.md "Your holdings")
    text    {"text"}                                         pieces of the answer as they are written
    replace {"text"}                                         the answer so far is replaced (withdrawn as advice-like; "" clears a tool round's lead-in)
    ping    {}                                               a keep-alive after 10 s of quiet, while FinLit data is read or the model thinks
    charts  {"charts": [{"id", "kind", "title", "unit", "x", "series": [{"name", "values"}], "source", "asOf", "link", "note"?}]}   task #779 (D17):
                                                             before done, at most two, drawn only from what the answer's tools returned
    action  {"id", "kind", "title", "text", "confirm", "note", ...}   task #775 (D16): an action the member confirms with a button (watchlist,
                                                             alert, saved screen); the panel runs it through the site's own routes
    clarify {"question", "kind"?, "options": [{"label", "ask"}], "skip"}   task #775: a clarifying question, answered in one tap
    done    {"disclaimer", "sources", "pages", "figures"?}   last, on success; pages: the FinLit pages the answer read, [{"to", "label"}] (task #218);
                                                             figures: what the answer read, with dates, for a follow-up to send back (task #349 PR 5)
    error   {"code", "text"}                                 last, on failure (the question is given back when nothing was written)
A stream that ends with neither "done" nor "error" was cut: the panel says the answer was interrupted (task #349).
Task #771 (FinLit AI B7, never a dead end; ask/ladder.py): an engine failure, a refusal or an empty answer is handed to the stand-in engine, then
to an answer from FinLit's own data without a model, then to "what FinLit has on this"; such an answer ends with "done" carrying `fallback`
(the rung) and `counted: false` (no question used). The same no-model answer serves a member without written answers (no key, the Free plan,
the month's questions used), with the plan's note. "error" is now only for a request the server could not even start."""

from __future__ import annotations

from ..lazymod import lazy

import functools
import asyncio
import copy
import hashlib
import json
import logging
import re
import time
from datetime import datetime
from typing import Any, AsyncIterator, Awaitable, Callable, Dict, List, Literal, Optional, Tuple

anthropic = lazy("anthropic")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)
openai = lazy("openai")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth.entitlements import AI_QUESTIONS_BY_PLAN, sees_all
from ..auth.routes import admin_ctx, fail, ip_of, limit, read_limit, secure_ctx
from ..auth.service import VIEW_AS_HEADER, Ctx, cookie_name, current
from . import companies, pages, quota, routing, service, tools
from . import answermeasure, answermix, answersend, answertopic, companyblock, evidence
from .gateway import MemberGateway
from . import nodata   # 21 Dec 2026: FinLit keeps no analysts' estimates (the fixed reply)
from . import memory   # task #349 PR 2: question memory (stores what was asked; changes no answer)
def _branch_rules() -> bool:
    """#2923's rules: the explained answers on, never through ask_explain_company alone (ladder.branch_rules)."""
    from .ladder import branch_rules
    return branch_rules()


def averaging_rule(question: str) -> Optional[str]:
    """With #2923's rules on, the advice rule of a question on when or on what to average down (advice.averaging_intent: #2931's B99
    explains the term, never the moment); None otherwise."""
    return advice.averaging_intent(question) if _branch_rules() else None


from . import carryover   # OWN-AI (M9/M10 C1 to C3): a follow-up takes the subject of the member's last question (behind ASK_EXPLAIN)
from . import ownwriter   # task #814 (F6): the most-asked questions (bank ids only)
from . import shapedcards   # the qualitative shape (24 Dec 2026): a shaped card reports its own answer level
from . import mine     # task #349 PR 4: how the member is linked to the company (holdings, funds, ETFs, watchlists, alerts)
from . import owndata   # WRITER W1b: account data stays home
from . import whatsnew  # task #349 PR 5: "what's new for me" in the member's own companies
from . import ownreports  # task #868: answers use FinLit's own deep reports and KPI facts first
from ..learn import tree as learn_tree
from . import figcheck  # task #762 (FinLit AI B4): every figure of an answer checked against what it read
from . import claims    # task #867: an answer never contradicts its own figures
from . import notes     # task #866 (FinLit AI B7): never a working note or planning text as an answer
from . import followup  # task #349 PR 5: follow-ups keep the figures the earlier answers read
from . import cards                # task #767 (plan B3): answer cards without a model
from . import risk   # task #867: the member's equal-weighted portfolio said so in the answer
from . import blueprints, shape, variant   # the answer style v2 (blueprints), the shape check, and its console switch
from . import engine as engines   # Claude, ChatGPT or Perplexity (Console > FinLit AI > Engine)
from . import depth                # the owner, 7 Dec 2026: answering levels (brief, standard, deep), no 200-word cap
from . import site_pages           # task #614: every FinLit page, the page the member is on, and the pages a question points to
from . import guard, qbank         # task #538: the team's question bank (the note by bucket, intent and data code) and the secrets guard
from . import growth               # task #557: a CAGR in the answer is worked out again from the financials tool's own figures
from . import disclosed            # task #559: "not disclosed" is checked against every page of the three documents
from . import advice               # task #621, pack 07: advice questions get a fixed reply, before the model
from . import charts as answer_charts   # task #779 (D17): charts from the figures the answer's tools returned
from . import facts as member_facts   # task #781 (D18): the facts FinLit AI keeps about the member, in their own words
from . import actions, clarify     # task #775 (D16): actions from chat (confirmed by the member) and a clarifying question when ambiguous
from . import world as world_ai    # Global Desk Part 20 (task #649): the desk's tools, its wording check and its label
TOOL_TITLES = {n: t.title for n, t in tools.BY_NAME.items() if getattr(t, "title", None)}   # task #867: written instead of a tool's internal name
from . import ladder               # task #771 (FinLit AI B7): never a dead end: the fallback ladder, failures counted
from . import repeat               # task #875: a cut answer asked again, or a question sent twice at once, is not counted twice
from ..report_format import day_text   # task #542: the house date, "4 Dec 2026"

log = logging.getLogger("finlit.ask")
router = APIRouter(prefix="/api/ask", tags=["ask"])
CACHE_SECONDS = 30 * 60          # the same first question on the same page and plan is answered from Redis within 30 minutes
SUMMARY_CACHE_SECONDS = 26 * 3600   # task #312: a card's summary is kept for its score day; a second press that day is instant and free
PING_SECONDS = 10                   # task #312: a keep-alive every 10 s of quiet, so a quiet stream is never taken for a dead one (task #349: questions too)
PREREAD_SECONDS = 15.0              # task #349: one budget for everything read before the model starts (the companies named, cards, documents)
# Task #628 (issue 5: "Tata Motors vs Maruti vs M&M" showed M&M "Not verified"): up to three companies named in a question are found and their
# cards read before the model starts (read side by side, within the same budget); two left the third to chance.
READ_FIRST = 3
REWRITE_BY = 105.0                  # task #558: a rewrite check (ask/growth) starts only if it can finish by then; the panel waits 120 s (askAi.ASK_TIMEOUT_MS)
NO_STORE = {"Cache-Control": "no-store"}
STREAM_HEADERS = {"Cache-Control": "no-store, no-cache", "X-Accel-Buffering": "no"}
SYMBOL = re.compile(r"^[A-Z0-9&\-\.]{1,20}$")
_clients: Dict[str, anthropic.AsyncAnthropic] = {}


TURN_CHARS = 4000               # task #349: an earlier turn is cut to this, never refused (a long answer made every later follow-up a 422)


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)
    figures: Optional[str] = None    # task #349 PR 5: the "figures read" summary the `done` event gave this answer, sent back by the panel

    @field_validator("content")
    @classmethod
    def cut(cls, v: str) -> str:
        v = guard.redact(v)            # task #538: a password, OTP, PIN or card number in an earlier turn is never sent on
        return v if len(v) <= TURN_CHARS else v[:TURN_CHARS - 1].rstrip() + "…"

    @field_validator("figures")
    @classmethod
    def plain(cls, v: Optional[str]) -> Optional[str]:
        return followup.clean(v)       # plain text, at most 600 characters: cut, never refused

    @model_validator(mode="after")
    def answers_only(self) -> "Turn":
        if self.role != "assistant":
            self.figures = None
        return self


class AskIn(BaseModel):
    """kind "summary" (task #228): the AI summary of the FinLit Prism card of `symbol`, counted apart from the questions; the server writes its
    question (service.summary_question), so it takes no question and no history."""
    model_config = ConfigDict(extra="forbid")
    kind: Literal["question", "summary"] = "question"
    question: str = Field(default="", max_length=1000)     # task #628: the panel's box takes 1,000 characters (it took 300 and cut questions)
    history: List[Turn] = Field(default_factory=list, max_length=12)
    symbol: Optional[str] = Field(default=None, max_length=20)
    fresh: bool = False     # task #349 PR 3: the full answer, without "since you last asked"
    # The Answer check (ask/check.py), administrators only (ignored for anyone else): which answer style to use ("v1" today's, "v2" the
    # blueprints), and `check` = a test question: no allowance used, no cache, nothing kept in the question memory.
    variant: Optional[Literal["v1", "v2"]] = None
    check: bool = False
    # Administrators only (ignored for anyone else): ask one engine on purpose, whatever the Console's switch says (the Answer check does).
    engine: Optional[Literal["claude", "openai", "perplexity"]] = None
    # The owner, 7 Dec 2026 (ask/depth.py): the member's answer level, from the panel's Auto / Brief / Detailed and Go deeper. Auto lets the question decide.
    depth: Optional[Literal["auto", "brief", "standard", "deep"]] = None
    # Task #614: the address of the FinLit page the member asked from (location.pathname), so "these results" or "this page" is read from it.
    page: Optional[str] = Field(default=None, max_length=200, pattern=r"^/[A-Za-z0-9/_&.%-]*$")
    clarified: bool = False      # task #775 (D16): the member answered a clarifying question (or chose to answer without): never asked back again
    # The head-to-head on FinLit's own path (22 Dec 2026), with `check`, administrators only: try the answer card first, as a member gets it.
    cards: bool = False

    @model_validator(mode="after")
    def by_kind(self) -> "AskIn":
        if self.kind == "summary":
            if not self.symbol:
                raise ValueError("a summary needs the company's symbol")
            if self.history or self.question.strip():
                raise ValueError("a summary takes no question and no history")
        elif len(self.question.strip()) < 2:
            raise ValueError("question is too short")
        return self

    @field_validator("symbol")
    @classmethod
    def sym(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        v = v.strip().upper()
        if not SYMBOL.fullmatch(v):
            raise ValueError("bad symbol")
        return v

    @field_validator("history")
    @classmethod
    def alternate(cls, v: List[Turn]) -> List[Turn]:
        v = v[-6:]                                   # the last three exchanges are enough context, and keep each question fast
        while v and v[0].role != "user":
            v = v[1:]
        for a, b in zip(v, v[1:]):
            if a.role == b.role:
                raise ValueError("history must alternate user and assistant")
        if v and v[-1].role != "assistant":
            raise ValueError("history must end with an answer")
        return v


def client_for(key: str) -> anthropic.AsyncAnthropic:
    """One client per key (it keeps its connections open: the next question starts faster)."""
    c = _clients.get(key)
    if c is None:
        c = _clients[key] = anthropic.AsyncAnthropic(api_key=key, max_retries=1, timeout=35.0)
    return c


def plan_key(ctx: Ctx) -> str:
    return "admin" if sees_all(ctx) else ctx.plan


def sse(event: str, data: Dict[str, Any]) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


LATE = {"text": "This was not read in time.", "error": True}


async def within(aws: List[Awaitable[Any]], until: float) -> List[Any]:
    """Runs the reads together until `until` (time.monotonic()); each one not finished by then, or that failed, is None (task #349: one budget
    for every read before the model starts)."""
    if not aws:
        return []
    tasks = [asyncio.ensure_future(a) for a in aws]
    done, pending = await asyncio.wait(tasks, timeout=max(0.0, until - time.monotonic()))
    for p in pending:
        p.cancel()
    out: List[Any] = []
    for t in tasks:
        if t in done and not t.cancelled() and t.exception() is None:
            out.append(t.result())
        else:
            if t in done and not t.cancelled():
                log.warning("ask: a read before the model failed: %r", t.exception())
            out.append(None)
    return out


def cache_key(model: str, ctx: Ctx, body: AskIn) -> str:
    if body.kind == "summary":   # task #312: one summary per company per score day (scores are worked out once a night), the same for every plan
        return f"ask:answer:summary:{service.SUMMARY_VERSION}:{model}:{(body.symbol or '').upper()}:{datetime.now(service.IST).date().isoformat()}"
    q = re.sub(r"\s+", " ", (service.summary_question(body.symbol or "") if body.kind == "summary" else body.question).strip().lower())
    page = f"|{body.page}" if body.page else ""      # task #614: "these results" asked on another page is another answer
    h = hashlib.sha256(f"{q}|{body.symbol or ''}{page}".encode()).hexdigest()[:32]
    kind = "summary:" if body.kind == "summary" else ""
    # the owner, 7 Dec 2026 (ask/depth.py): an answer level the member chose is its own answer; Auto keeps the key it always had
    level = f":L{body.depth}" if body.depth in depth.LEVELS else ""
    return f"ask:answer:{kind}{model}{level}:{plan_key(ctx)}:{datetime.now(service.IST).date().isoformat()}:{h}"


async def subject_of(gw, body: "AskIn", question: str, kind: str, until: float) -> Tuple[List[str], Optional[str]]:
    """The companies the question names and the page's company when the question is about it (task #279), read within the budget `until`."""
    # The company of the page, and the companies the question names: their cards first (what the page shows, as this member), so the
    # model starts with the facts whatever the wording, and answers in one round. Task #254 rework: the company list unreadable means none
    # named, never a failed answer.
    named = ((await within([companies.named_in(gw, question, READ_FIRST, skip=body.symbol)], until))[0] or []) if kind == "question" else []
    # Task #279 (the team, 20 Nov 2026: "read the question clearly and not only the company report from where chatbot is opened"): the
    # page's company is read only when the question is about it: it points at it ("this company", "this stock", "here"), or names no
    # other company. A question naming another company ("why is icici low", asked on HCLTECH's page), or a word that starts several
    # companies' names, is about that company; a follow-up with no company keeps the company the conversation was about.
    page = body.symbol
    # Task #349 fix C: a question about a field (the RBI, inflation, a sector, the market, a term) asked with a company pinned is not about that
    # company unless it names it or points at it, and does not inherit the company of the conversation either.
    if page and kind == "question" and not named and routing.off_company(question):
        own = (await within([companies.named_in(gw, question, 3)], until))[0] or []
        if page not in own:
            return named, None
    if page and kind == "question" and not companies.points_at_page(question, strong_only=True):
        other = bool(named)
        if not other:
            other = bool((await within([companies.other_group(gw, question, skip=page)], until))[0])
        # founder check 29 Nov: a field question asked after a company question (CPI after WAAREERTL) does not inherit that company
        if not other and body.history and not routing.off_company(question):   # "and its margins?" after "why is icici low": the company the conversation is about
            last = next((t.content for t in reversed(body.history) if t.role == "user"), "")
            before = (await within([companies.named_in(gw, last, 2, skip=page)], until))[0] or []
            if before:
                named, other = before, True
        if other:
            page = None
    return named, page


@router.get("/quota")
async def get_quota(request: Request):
    """Whether written answers are switched on, and, for a signed-in member, the questions left this month (a visitor learns only the first)."""
    st = request.app.state.settings
    ctx = await current(request)
    # OWN-AI PR0 (the owner, 22 Dec 2026: no outside key; FinLit relies on its own AI): "enabled" still says whether a model writes the answers; "answers"
    # says FinLit answers a member's typed question at all (always since task #771: with no key, from its own data), so the page sends it; "mode" says
    # which. A visitor's reply is unchanged (written answers are for members).
    from .. import ai_modes
    await ai_modes.load(request.app.state.store.pool)
    served = {"answers": True, "mode": "written" if any_key(st) and ai_modes.outside("ask") else "local"}
    if not ctx.authed:
        return JSONResponse({"enabled": any_key(st), "signedIn": False}, headers=NO_STORE)    # a visitor learns only whether a model writes
    m, pool = quota.month_of(), request.app.state.store.pool
    n, ns = await quota.used(pool, ctx.user_id, m), await quota.used(pool, ctx.user_id, m, "summary")
    return JSONResponse({"enabled": any_key(st), "signedIn": True, "plan": ctx.plan, **served, **quota.status(quota.allowance(ctx), n, m),
                         "summary": quota.status(quota.allowance(ctx, "summary"), ns, m)}, headers=NO_STORE)   # task #228: AI summaries, counted apart


async def advice_company(request: Request, st, ctx: Ctx, question: str, page_symbol: Optional[str]) -> Optional[str]:
    """Task #621: the company an advice question is about, for the fixed reply's link: one the question names, else the page's company. At most
    2 seconds; none found (or the list unreadable) gives the reply without a company."""
    try:
        gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                           cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                           origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                           view_as=request.headers.get(VIEW_AS_HEADER))
        named = await asyncio.wait_for(companies.named_in(gw, question, 1), 2.0)
    except Exception:
        named = []
    return (named[0] if named else None) or (page_symbol or None)


async def advice_log(pool, question: str, rule: str, plan: Optional[str], symbol: Optional[str], page: Optional[str]) -> None:
    """Task #621: an advice question answered with the fixed reply, kept for tuning the rule (the words, the rule, the plan, the company and the page;
    no e-mail, no member id). A failed write never stops the reply."""
    try:
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO ai_advice_refusals (question, rule, plan, symbol, page) VALUES ($1, $2, $3, $4, $5)",
                               question[:500], rule[:40], (plan or "")[:40] or None, (symbol or "")[:20] or None, (page or "")[:200] or None)
    except Exception as e:      # the table missing on an older database, or a busy pool
        log.warning("ask: the advice refusal was not logged (%s)", type(e).__name__)


@router.get("/trace/{tid}")
async def trace_replay(request: Request, tid: str, ctx: Ctx = Depends(admin_ctx)) -> JSONResponse:
    """Task #840 part 2 (D7): an answer replayed on the data it read (administrators only; ask/replay.py)."""
    from . import replay
    if not re.fullmatch(r"[0-9a-f]{16}", tid or ""):
        raise fail(400, "invalid", "Not a trace id.")
    async with request.app.state.store.pool.acquire() as conn:
        got = await replay.replay(conn, tid)
    if got is None:
        raise fail(404, "not_found", "No kept answer with this id (answers are kept 30 days, and only while the switch is on).")
    return JSONResponse(got, headers=NO_STORE)


@router.get("/suggestions/{symbol}")
async def suggested_questions(request: Request, symbol: str) -> JSONResponse:
    """Task #961, fix 3: the questions the panel suggests for a company, by its kind of business (ask/businessquestions.py). The kind itself is not
    sent. The same for everyone."""
    from . import businessquestions as BQ
    sym = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9&.\-]{1,20}", sym):
        raise fail(400, "bad_symbol", "Not a company symbol.")
    async with request.app.state.store.pool.acquire() as conn:
        got = await BQ.suggestions(conn, sym)
    return JSONResponse(got, headers={"Cache-Control": "public, max-age=600"})


@router.get("/suggestions/{symbol}/{qid}")
async def suggested_answer(request: Request, symbol: str, qid: str) -> JSONResponse:
    """Task #961, fix 3: the answer to a suggested question that is read from the company's filings. Open to everyone and not counted, as the other
    listed questions are: by rules, no model, no member's data, the same for everyone, so it is kept a few minutes for the next reader."""
    from . import businessquestions as BQ, cards
    st, store = request.app.state.settings, request.app.state.store
    await read_limit(request, await current(request), "ask:suggested", 20, 40)
    sym = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9&.\-]{1,20}", sym) or not re.fullmatch(r"[BF]\.[a-z]{4,10}", qid):
        raise fail(404, "not_found", "Not a suggested question.")
    key = f"ask:suggested:1:{sym}:{qid}"
    try:
        raw = await store.redis.get(key)
    except Exception:                        # the cache not reached: read again
        raw = None
    if raw:
        return JSONResponse(json.loads(raw), headers={"Cache-Control": "public, max-age=300"})
    async with store.pool.acquire() as conn:
        q = next((x for x in (await BQ.suggestions(conn, sym))["questions"] or [] if x["id"] == qid), None)
        if q is None:
            raise fail(404, "not_found", "Not a question suggested for this company.")
        card = cards.passes_guard(await BQ.answer_card(conn, qid, sym)) if qid.startswith("B.") else None
    if qid.startswith("F."):
        gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st), cookie="", csrf="",
                           origin=f"{request.url.scheme}://{request.headers.get('host', 'localhost')}", view_as=None)
        card = await cards.results_card(gw, store, q["text"], sym)
    if card is None:
        from . import secondread
        card = {"kind": "kpi", "text": secondread.NOT_FOUND, "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}]}
    out = {"question": q["text"], "text": card["text"], "pages": card.get("pages") or [], "label": cards.LABEL, "disclaimer": service.disclaimer_for("company")}
    try:
        await store.redis.set(key, json.dumps(out), ex=600)
    except Exception:   # nosec B110 - a cache write never breaks an answer
        pass
    return JSONResponse(out, headers={"Cache-Control": "public, max-age=300"})


@router.get("/advice-refusals")
async def advice_refusals(request: Request, days: int = 30, ctx: Ctx = Depends(admin_ctx)) -> JSONResponse:
    """Task #621 (an upgrade to pack 07): for administrators, the advice questions answered with the fixed reply in the last `days` (1 to 90):
    how many by rule, and the newest 50 with their words, so the rule can be tuned (a question wrongly refused shows here)."""
    days = max(1, min(90, days))
    async with request.app.state.store.pool.acquire() as conn:
        by = await conn.fetch("SELECT rule, count(*) AS n FROM ai_advice_refusals WHERE asked_at > now() - make_interval(days => $1) GROUP BY rule ORDER BY n DESC", days)
        rows = await conn.fetch("SELECT asked_at, question, rule, plan, symbol, page FROM ai_advice_refusals WHERE asked_at > now() - make_interval(days => $1) "
                                "ORDER BY asked_at DESC LIMIT 50", days)
    return JSONResponse({"days": days, "total": sum(int(r["n"]) for r in by), "byRule": [{"rule": r["rule"], "n": int(r["n"])} for r in by],
                         "recent": [{**dict(r), "asked_at": r["asked_at"].isoformat()} for r in rows]}, headers=NO_STORE)


def with_document(handler):
    """The answer with its answer document beside the text when the new answers are on (ask/answersend.py); off, the handler's own response.
    One document at most, in this order: ANSWER-FORMAT's (a company, a report, a calculator, a series, a concept); then, for a FinLit-data
    reply, WRITER's general document once the reply is composed; then, only where neither made one and the reply says nothing answers it,
    the honest document about the one company asked (answersend.honest, through with_doc's `instead`)."""
    @functools.wraps(handler)
    async def answered(request: Request, body: AskIn, ctx: Ctx):
        request.state.general_reply = None              # the FinLit-data reply's question and pieces, once composed (data_answer)
        request.state.general_ready = ready = asyncio.Event()
        resp = await handler(request, body, ctx)
        reads: Dict[str, str] = {}                          # what became of each read while the document was made
        plain = body.question.strip()
        from . import explainswitch
        data_reply = bool(getattr(resp, "finlit_data", False)) and explainswitch.on()
        if data_reply:                                  # a FinLit-data reply is known by its `done` (or the stream's end): the general document
            inner = resp.body_iterator                  # waits for it, never longer; a written answer's stream is never held for it

            async def watched() -> AsyncIterator[Any]:
                try:
                    async for chunk in inner:
                        raw = chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode()
                        if raw.startswith((b"event: done\n", b"event: error\n")):
                            ready.set()
                        yield chunk
                finally:
                    ready.set()
                    close = getattr(inner, "aclose", None)
                    if close is not None:
                        await close()
            resp.body_iterator = watched()

        async def instead() -> Optional[Dict[str, Any]]:   # FinLit's data says only that nothing answers it: what is not held, named
            if body.kind != "question":
                return None
            gw = gateway_of(request, request.app.state.settings, ctx)
            try:
                return await answersend.honest(gw, plain, body.symbol, reads)
            finally:
                await gw.aclose()

        async def make() -> Optional[Dict[str, Any]]:
            if body.kind != "question":
                return None
            doc = await company_side()
            if doc is not None or not data_reply:       # ANSWER-FORMAT's documents first (company, report, calculator, series, concept)
                return doc
            await ready.wait()
            return general_document(request.state.general_reply)

        async def company_side() -> Optional[Dict[str, Any]]:
            nonlocal plain
            answersend.READS.set(reads)
            from ..learn.access import doc_plan
            from ..learn.search import access_levels
            gw = gateway_of(request, request.app.state.settings, ctx)
            try:
                turns = carryover.user_turns(body.history)
                asked = answertopic.carried(body.question.strip(), turns)                          # "explain that to me like I am a beginner": on the topic asked before
                asked, back = (asked, None) if asked != body.question.strip() else await carried(request, gw, asked, body)
                asked = answermeasure.carried(asked, turns)       # "how does that compare with ...": on the measure asked before
                asked = answermix.carried(asked, turns)           # "which sectors am I missing?": on the companies the member named before (B3)
                plain = asked
                doc = None if back else await answersend.build(gw, asked, body.symbol, request.app.state.store.pool, access_levels(doc_plan(ctx)),
                                                                        tier="all" if sees_all(ctx) else ctx.plan, showcase=request.app.state.settings.showcase_symbols,
                                                                        page=body.page)
                return doc if doc is not None or back else await answersend.why_moved(gw, asked, body.symbol)          # what a share did, and that no reason for it is held
            finally:
                await gw.aclose()
        return answersend.with_doc(resp, make, instead, body.question if body.kind == "question" else "")
    return answered


def explain_on() -> bool:
    """Whether the explained answers are on (ASK_EXPLAIN): the honest document only then, as WRITER built it."""
    from . import explain
    return explain.on()


def general_document(reply: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """WRITER's general answer document (ask/answergeneral.py), last in the order, from the pieces of the FinLit-data reply just composed: no
    second search, and the same line one as the text (the one FAQ-lead rule, faqlead, framed both). None (the text stands as it is) for no
    reply, a reply without pieces, or a document the check refuses. Never raises. Pure: tested."""
    if reply and reply.get("honest"):                   # WRITER's honest document: what is not held, the Glossary's meanings, links on the subject
        try:
            from . import answergeneral
            make = getattr(answergeneral, "honest", None)
            made = make(str(reply.get("question") or ""), list(reply.get("links") or [])) if make else None
            made = answergeneral.offered(made, list(reply.get("followups") or []))
            return answergeneral.no_pack(answergeneral.not_advice_last(made, str(reply.get("question") or "")))
        except Exception:  # noqa: BLE001
            log.warning("ask: the honest document could not be made; the text stands", exc_info=True)
            return None
    if not reply or not reply.get("pieces"):
        return None
    try:
        from . import answergeneral
        from .explain import pieces_for_document
        question = str(reply.get("question") or "")
        pieces = pieces_for_document(question, list(reply["pieces"]))
        made = answergeneral.general(question, pieces, list(reply.get("followups") or [])) if pieces else None
        if made is None and getattr(answergeneral, "meanings_document", None):
            made = answergeneral.meanings_instead(question, list(reply["pieces"]))   # a meaning asked that no lead piece speaks of (EDU-02, BNK-19)
        return answergeneral.no_pack(answergeneral.not_advice_last(made, question))
    except Exception:  # noqa: BLE001
        log.warning("ask: the general answer document could not be made; the text stands", exc_info=True)
        return None


@router.post("")
@with_document
async def ask(request: Request, body: AskIn, ctx: Ctx = Depends(secure_ctx)):   # signed in, Origin + CSRF checked
    st = request.app.state.settings
    no_key = not any_key(st)      # task #771: no engine has a key: answered from FinLit's own data without a model (it used to be a 503)
    store = request.app.state.store
    kind = body.kind
    # Task #794 (F2): the feature's AI mode. Local or off (or ai_outside off) answers like no key: FinLit's own data, no outside model; the
    # network guard (finlit/ai_modes.py) refuses any outside AI host for it anyway.
    from .. import ai_modes
    await ai_modes.load(store.pool)
    feature = "prism_summary" if kind == "summary" else "ask"
    ai_modes.set_feature(feature)
    local = not ai_modes.outside(feature)
    month, cap = quota.month_of(), quota.allowance(ctx, kind)
    question = service.summary_question(body.symbol or "") if kind == "summary" else body.question.strip()
    is_admin = sees_all(ctx) or getattr(ctx, "role", None) == "admin"
    checking = bool(body.check and is_admin and kind == "question")
    from . import explainswitch   # the explained answer shape's release switch, read once for this question (Console > Feature switches)

    async def company_question() -> bool:
        if kind != "question":
            return False
        gw = gateway_of(request, st, ctx)
        try:
            return await explainswitch.about_company(gw, question, body.symbol, body.history or ())
        finally:
            await gw.aclose()
    ladder._RULES.set(None)            # #2923's gate is read from this request's switch: a value left by an earlier answer never stays
    await explainswitch.enter(store.pool, company_question)
    await explainswitch.note_company(company_question)   # #2923's rules are for general questions only (the coordinator, 30 Dec 2026)
    branch = _branch_rules()           # read once for this request's two card checks
    v2 = (body.variant == "v2") if (body.variant and is_admin) else await variant.answer_v2_on(request.app.state.store.pool)
    # Which engine writes this answer (ask/engine.py): the Console's switch, a member kept on one engine; never one without its key.
    cfg = await engines.setting(store.pool)
    spent = await engines.spent_today(store.redis, store.pool)      # today's spend per engine (Console budgets), at most every 30 s; None: unreadable
    if spent is not None and not await engines.seed(store.redis, store.pool):
        spent = None                    # the day's spend vanished from Redis and could not be restored from ask_cost_log: fails closed
    cap_redis = None if (is_admin and body.engine) else store.redis     # an administrator's own engine check is not capped (W1)
    holds: List[Tuple[Any, ...]] = []   # this answer's reservations (keys, held, cost, engine, model), given back once its cost is recorded
    # "route": the engine by the kind of question (ask/routing.py); a card summary is a company question
    qtypes = (["company"] if kind == "summary" else routing.classify(question, bool(body.symbol))) if cfg.get("mode") == "route" else None
    eng = engines.choose(st, cfg, ctx.user_id, body.engine if is_admin else None, qtypes=qtypes, spent=spent) or "claude"
    # W1 (docs/finlit-ai/ANSWER-PIPELINE.md section 4): the daily budget is a hard cap. Every engine with a key at its cap: FinLit's own data
    # answers until midnight, without a model (an administrator who asks one engine on purpose is not capped, as choose() allows)
    # The cap fails closed (26 Dec 2026): no budget set (0 or empty), the spend unreadable, or the engine's budget or the all-engines total used
    # up stops the writer too (engines.cap_reason). Decided here, before the answer cards (B3's depth gate reads over_cap), and with the answers
    # already running and room for this question's first request counted, read fresh (engines.headroom), so a budget that is full a moment
    # before the writer would start opens the card gate instead of failing at the reservation.
    over_cap = not (is_admin and body.engine) and engines.capped(st, cfg, spent)
    cap_why = (engines.cap_reason(st, cfg, spent) or "budget") if over_cap else None
    if not over_cap and not (is_admin and body.engine) and engines.keys(st).get(eng) and not engines.price_known(engines.model_of(eng, st, cfg)):
        over_cap, cap_why = True, "no_price"     # the cap is only as right as the price table: a model with no price never answers
    if not over_cap and not (is_admin and body.engine) and engines.keys(st).get(eng):
        # room for this question's first request at its own level (the coordinator, 26 Dec 2026: not the heaviest answer; each later request
        # is topped up before it is sent, ask/meter.py)
        lvl = body.depth if body.depth in depth.LEVELS else "standard"
        cap_why = await engines.headroom(store.redis, cfg, eng, engines.request_usd(engines.model_of(eng, st, cfg), engines.RESERVE_INPUT,
                                                                                     depth.max_tokens(lvl, st)))
        over_cap = cap_why is not None
    if checking:
        body = body.model_copy(update={"fresh": True})          # a test question: the full answer, never "since you last asked"
    # Task #781 (D18): "remember that ...", "forget ...", "what do you remember about me?" keep, delete or list the member's own facts, at once,
    # without the model and without using a question (on the plans with written answers, where the facts are used)
    if kind == "question" and not checking and cap > 0 and not guard.find(question):
        mem_ask = member_facts.detect(question)
        if mem_ask is not None:
            return await facts_reply(request, store, ctx, mem_ask, cap, month)
    # Task #775 (D16): an action ("add TCS to my watchlist", "alert me when ...") is proposed with a button, and an ambiguous first question is asked
    # back with one-tap choices; both before anything is counted, without the model. An action works on every plan (the site's own route decides
    # when the member presses the button); asking back only on a plan with written answers.
    if kind == "question" and not checking and not guard.find(question):
        early_reply = await chat_action_or_clarify(request, st, store, ctx, body, question, cap, month)
        if early_reply is not None:
            return early_reply
    if cap <= 0 and kind == "summary":
        raise fail(403, "plan_required", "AI summaries from FinLit AI are part of every paid plan (10 a month).", plan="silver")
    # Free (founder, 17 Nov 2026: the listed questions only, which answer in the browser): task #771, never a dead end: a question typed on Free is
    # answered from FinLit's own data without a model (what the member's own plan shows on the website, read as them), with the plans note below.
    # At most 6 questions a minute, whatever the allowance. Task #771: fail OPEN for this limiter only, when Redis does not answer: a closed limiter
    # turned every question into a 429. It stays safe: the month's allowance (Postgres, taken atomically) still caps each member's written answers,
    # a member whose allowance cannot be written either is answered without a model (no model cost), and the site-wide limits still apply.
    await limit(request, "ask:min", f"u:{ctx.user_id}", 6, 60, fail_open=True)
    if (no_key or local) and kind == "summary":
        # FinLit AI plan F3 (docs/finlit-ai/NO-API.md row 2): with no model key at all, or the Prism summary in local mode (OWN-AI, 22 Dec 2026), the
        # Prism summary is written from the card by rules (ask/prism_local.py: the same stance, checked by the same rule); not taken from the month's
        # summaries. No card: the answer from FinLit's own data below (task #771, never a dead end).
        card_reply = await local_summary(request, st, store, ctx, body.symbol or "", cap, month)
        if card_reply is not None:
            return card_reply
    # Global Desk Part 20 (D121): the desk's tools are offered only while the desk is open to this member (administrators always)
    world_open = kind == "question" and await world_desk_open(request)
    if kind == "question" and guard.find(question):
        # Task #538 (the team's question bank, "Refuse or redirect": account passwords, OTPs or card numbers: never ask for or accept them). Answered
        # at once, without the model: the secret never reaches the AI provider, is not cached, not kept in the question memory, not counted.
        log.info("ask: a question carrying a %s was answered by the guard, without the model", guard.find(question))
        n_g = await used_safe(store.pool, ctx.user_id, month, kind)
        await served(store, "guard", checking)

        async def guarded() -> AsyncIterator[bytes]:
            yield sse("meta", {**quota.status(cap, n_g, month), "cached": False})
            yield sse("text", {"text": guard.REPLY})
            yield sse("done", {"disclaimer": service.disclaimer_for(None), "sources": [], "pages": [], "engine": "guard",
                               **({"check": {"style": "v2" if v2 else "v1", "engine": "guard", "model": None, "kind": None, "stop": "guard", "usage": {},
                                             "bank": qbank.classify(question).as_dict()}} if checking else {})})
        return StreamingResponse(guarded(), media_type="text/event-stream", headers={**STREAM_HEADERS})

    # Task #551: "Summarise my portfolio (SWOT)" answers with the same cached summary the portfolio pages show (computed figures, no model call, no
    # question used), its figures handed back for follow-ups; an advice question right after it ("which fund should I exit?") is declined politely.
    sw = await swot_lookup(request.app, ctx, question, body.history) if kind == "question" and cap > 0 else None
    if sw is not None:
        n_s = await used_safe(store.pool, ctx.user_id, month, kind)
        await served(store, "computed", checking)

        async def swot_answer() -> AsyncIterator[bytes]:
            yield sse("meta", {**quota.status(cap, n_s, month), "cached": False, "subject": dict(MINE)})
            yield sse("text", {"text": sw["text"]})
            yield sse("done", {"disclaimer": sw["disclaimer"], "sources": [], "pages": sw["pages"], **({"figures": sw["figures"]} if sw.get("figures") else {})})
        return StreamingResponse(swot_answer(), media_type="text/event-stream", headers={**STREAM_HEADERS})

    # Task #621, pack 07: a question asking FinLit AI to advise (buy, sell, hold or exit; a price target; where a price will go) gets the fixed
    # reply at once, without the model: not counted, not cached, not kept in the question memory; the question and the rule are logged for tuning.
    # OWN-AI (the coordinator, 24 Dec 2026, from B7's finding): the no-advice rule is a safety rule, so it runs for every caller whatever the
    # p1_ai_card switch says. That switch staged task #621's pack 07 for release (administrators first); it still releases the pack's other parts.
    rule = advice.advice_intent(question) or averaging_rule(question) if kind == "question" else None
    if rule:
        sym = await advice_company(request, st, ctx, question, body.symbol)
        from . import explain as _explain
        if not sym and _explain.on() and ladder.branch_rules() and advice.general_moment(question, rule):
            rule = None                       # investing in general, nothing named to buy: answered from Learn, the no-advice line last (point 6)
    if rule:
        # OWN-AI (the coordinator's decision, 24 Dec 2026): behind ASK_EXPLAIN, an advice question on one company is answered with the facts a
        # member weighs, asked again in describing words through the same path as any question (so every figure is FinLit's and the output
        # advice guard runs on it), with one line above saying it is not advice. No company, or the switch off: the fixed refusal, as before.
        from . import explain, nearest
        facts_q = nearest.advice_facts_question(sym) if sym and explain.on() and re.fullmatch(r"[A-Za-z0-9&.-]{1,20}", sym) else None
        if facts_q and not advice.advice_intent(facts_q):
            await advice_log(store.pool, question, rule, ctx.plan, sym, body.page)
            n_before = await used_safe(store.pool, ctx.user_id, month, kind)
            answered = await ask(request, body.model_copy(update={"question": facts_q, "symbol": sym.upper()}), ctx)
            fixed = advice.reply_for(sym)
            refusal_done = {"disclaimer": service.disclaimer_for(None), "sources": [], "pages": fixed["pages"], "engine": "refusal", "refusal": True,
                            "note": fixed["note"], "fixed": fixed["fixed"], "counted": False,
                            **({"check": {"style": "v2" if v2 else "v1", "engine": "refusal", "model": None, "kind": None, "stop": "refusal",
                                          "usage": {}, "rule": rule, "bank": qbank.classify(question).as_dict()}} if checking else {})}

            async def settle(refused: bool) -> Dict[str, Any]:
                """Never one of the month's questions, as the refusal never was (B7's review, point 4): a question the inner answer took is
                given back; the quota as it then stands, for the meta event; the refusal served as the old path served it."""
                n_now = await used_safe(store.pool, ctx.user_id, month, kind)
                for _ in range(max(0, n_now - n_before)):
                    await give_back_safe(store, ctx.user_id, month, kind)
                if refused:
                    await served(store, "refusal", checking)
                return quota.status(cap, await used_safe(store.pool, ctx.user_id, month, kind), month)
            return _led_by(answered, sym.upper(), fixed["text"], refusal_done, settle)
        n_a = await used_safe(store.pool, ctx.user_id, month, kind)
        fixed = advice.reply_for(sym)
        await advice_log(store.pool, question, rule, ctx.plan, sym, body.page)
        await served(store, "refusal", checking)

        async def refused() -> AsyncIterator[bytes]:
            yield sse("meta", {**quota.status(cap, n_a, month), "cached": False})
            yield sse("text", {"text": fixed["text"]})
            yield sse("done", {"disclaimer": service.disclaimer_for(None), "sources": [], "pages": fixed["pages"], "engine": "refusal",
                               "refusal": True, "note": fixed["note"], "fixed": fixed["fixed"], "counted": False,
                               **({"check": {"style": "v2" if v2 else "v1", "engine": "refusal", "model": None, "kind": None, "stop": "refusal",
                                             "usage": {}, "rule": rule, "bank": qbank.classify(question).as_dict()}} if checking else {})})
        return StreamingResponse(refused(), media_type="text/event-stream", headers={**STREAM_HEADERS})

    # 21 Dec 2026 (B3, the launch, Iris EST-03 / EST-17): FinLit keeps no analysts' estimates. A question about them (coverage, the range or the
    # consensus of estimates, how it moved) gets the fixed, honest reply at once, without the model (ask/nodata.py): not counted, not cached.
    if kind == "question" and nodata.asks_estimates(question):
        n_e = await used_safe(store.pool, ctx.user_id, month, kind)
        sym = await advice_company(request, st, ctx, question, body.symbol)
        nd = nodata.reply_for(sym, claims=await nodata.has_claims(store.pool, sym))
        await served(store, "refusal", checking)

        async def no_estimates() -> AsyncIterator[bytes]:
            yield sse("meta", {**quota.status(cap, n_e, month), "cached": False})
            yield sse("text", {"text": nd["text"]})
            yield sse("done", {"disclaimer": service.disclaimer_for("company" if sym else None), "sources": [], "pages": nd["pages"], "engine": "fixed",
                               "note": nd["note"], "fixed": nd["fixed"], "counted": False,
                               **({"check": {"style": "v2" if v2 else "v1", "engine": "fixed", "model": None, "kind": None, "stop": "fixed",
                                             "usage": {}, "bank": qbank.classify(question).as_dict()}} if checking else {})})
        return StreamingResponse(no_estimates(), media_type="text/event-stream", headers={**STREAM_HEADERS})

    # Task #349 PR 3: "since you last asked". A member with a question kept between 1 hour and 30 days ago: the question's subject is worked out
    # now, and the newest earlier answer on it is looked for. Anyone else is answered exactly as before (nothing more is read).
    started = time.monotonic()
    # Task #349 PR 5: "anything new in my holdings?" is answered from the member's own companies (at most 5), each compared with their last
    # question on it or the last 7 days. A member who keeps no company gets a plain answer at once, without the model and without using a question.
    wn = await whatsnew_lookup(store, ctx, question) if kind == "question" else None
    if wn is not None and not wn["companies"]:
        n0 = await used_safe(store.pool, ctx.user_id, month, kind)
        await served(store, "computed", checking)

        async def nothing() -> AsyncIterator[bytes]:
            yield sse("meta", {**quota.status(cap, n0, month), "cached": False, "subject": dict(MINE)})
            yield sse("text", {"text": whatsnew.NOTHING_KEPT})
            yield sse("done", {"disclaimer": service.disclaimer_for("mine"), "sources": [], "pages": whatsnew.NOTHING_PAGES})
        return StreamingResponse(nothing(), media_type="text/event-stream", headers={**STREAM_HEADERS})
    # Task #767 (docs/finlit-ai/PLAN.md B3): an answer card without a model. A first question the Glossary, the Learn docs or the company report
    # answers outright (define, compare, a documented question, a doc's section, a company's figures) is answered from them at once, every line
    # with its source; no model, no question of the month used. A follow-up, a "Go deeper" (depth deep) or a test question goes to the written answer.
    # The coordinator's decision (22 Dec 2026): the finlit-own head-to-head asks with `cards`, so it measures what a member receives (card first).
    # The depth gate (B3's A1 finding; the coordinator's decision (B), 26 Dec 2026): under Detailed (depth "deep") the written answer is wanted, so
    # a card answers only when the written answer cannot run (no key, outside AI off for answers, the daily cap reached, no written answers on
    # the plan). The owner's M9 run was on Detailed with no writer: every question skipped the cards and got the bare data rung.
    no_writer = no_key or local or over_cap or cap <= 0
    # OWN-AI (the coordinator's decision, 24 Dec 2026; behind ASK_EXPLAIN): a chat's later questions are looked up like a first one, with the
    # subject a follow-up borrows (carryover, resolved once here and reused by the no-model answers); a question back goes out before any card,
    # a card that repeats the previous answer (a "Go deeper" asks the same question again) or opens the company explainer only on a borrowed
    # subject is not served. Switch off: a follow-up never gets a card, as before.
    carried_q, carried_back = question, None
    if kind == "question" and wn is None and body.history and explainswitch.on():
        cgw = gateway_of(request, st, ctx)
        try:
            carried_q, carried_back = await carried(request, cgw, question, body)
        finally:
            await cgw.aclose()
    cd = await card_lookup(request, st, store, ctx, body, carried_q) if kind == "question" and wn is None \
        and (not body.history or (explainswitch.on() and not carried_back)) and (not checking or body.cards) \
        and (body.depth != "deep" or no_writer) else None
    if cd is not None and body.history:
        cd = carryover.card_fits(cd, question, carried_q, body.history)
    # WRITER PR 1 (the coordinator, 26 Dec 2026): with the writer on, a card stands in for the written answer only when it answers the question:
    # never a bare price, never a card that opens with what FinLit does not hold (ask/evidence.answers). With no writer the card stays first.
    if cd is not None and not (no_writer or (kind == "question" and owndata.asks(question, body.history, wn))) \
            and not evidence.answers(cd, question):
        log.info("ask: the %s card does not answer the question; the written answer runs", cd.get("kind"))
        cd = None
    if cd is not None and kind == "question" and explainswitch.on() and not owndata.asks(question, body.history, wn):
        from . import answergeneral
        if answergeneral.card_gives_way(cd, question):              # WRITER (the coordinator, 27 Dec 2026, 16:01): the designed answer wins
            log.info("ask: the %s card gives way to the designed answer", cd.get("kind"))
            cd = None
    if cd is not None and branch:                                     # WRITER (the coordinator, 28 Dec 2026): a header never stands in line one
        from . import answergeneral
        cd = answergeneral.card_line_one(cd, question)
    if cd is not None:
        # Task #875 (22 Dec 2026, the coordinator for the owner): a delivered card is one of the month's questions on a plan that has them (Combined,
        # Gold, Platinum); Free and the one-area plans keep cards uncounted; a used-up month still gets the card, with the renew note, uncounted.
        n_c, card_counted = await count_delivered(store, ctx, question, body, cap, month, kind, checking)
        renew = used_up_note(ctx, cap, kind, month) + " This answer card did not use one.\n\n" if n_c is None else ""
        await served(store, "computed", checking, card=1, card_ms=int((time.monotonic() - started) * 1000))

        async def card_answer() -> AsyncIterator[bytes]:
            subj = cd.get("subject")
            sent = False
            try:
                yield sse("meta", {**quota.status(cap, cap if n_c is None else n_c, month), "cached": False, **({"subject": subj} if subj else {})})
                sent = True                     # from here the card's text is handed out: delivered
                yield sse("text", {"text": renew + cd["text"]})
                yield sse("done", {"disclaimer": service.disclaimer_for("company" if cd["kind"] in ("figures", "compare") else (subj or {}).get("kind")),
                                   "sources": cd.get("sources") or [], "pages": cd.get("pages") or [], "engine": cards.ENGINE, "label": cards.LABEL,
                                   "card": cd["kind"], "level": cd.get("level") or shapedcards.level_of(cd), "counted": card_counted,
                                   **({"cardTerm": cd["term"]} if cd.get("kind") == "define" and cd.get("term") else {}),
                                   # the qualitative shape (24 Dec 2026, ASK_EXPLAIN on): the follow-up chips and the parts, when the card has them
                                   **({"followups": list(cd["followups"])} if cd.get("followups") else {}), **({"parts": cd["parts"]} if cd.get("parts") else {}),
                                   # the finlit-own head-to-head (cards=true, 22 Dec 2026): a card answer is kept as engine "card" with its kind
                                   **({"check": {"style": "v2" if v2 else "v1", "engine": cards.ENGINE, "model": None, "kind": None, "card": cd["kind"],
                                                 **({"cardTerm": cd["term"]} if cd.get("kind") == "define" and cd.get("term") else {}),
                                                 **({"followups": list(cd["followups"])} if cd.get("followups") else {}),
                                                 "level": cd.get("level") or shapedcards.level_of(cd),     # the same level as the done
                                                 "stop": "card", "usage": {}, "bank": qbank.classify(question).as_dict()}} if checking else {})})
            finally:
                if card_counted and not sent:   # the member left before the card reached them: not delivered, given back
                    asyncio.get_running_loop().create_task(_give_back(store, ctx.user_id, month, kind))
        return StreamingResponse(card_answer(), media_type="text/event-stream", headers={**STREAM_HEADERS})
    # Task #771: no engine key, local mode (#1818, ai_modes) or the Free plan: the answer from FinLit's own data, without a model, not counted (the
    # guard and the advice reply above still come first). Task #767: after the answer card, so a question a card answers gets the card first, with no key or on the Free plan too.
    # WRITER W1b (24 Dec 2026): account data stays home. A question about the member's own data (their lists, alerts, past chats, saved facts,
    # account), or a chat that carries one, is answered here from FinLit's own data; it never goes to the outside writer (ask/owndata.py).
    own = kind == "question" and owndata.asks(question, body.history, wn)
    if no_key or local or over_cap or own or cap <= 0:
        n_f = await used_safe(store.pool, ctx.user_id, month, kind) if cap > 0 else 0
        # Task #875: on a plan with questions (no key, or local mode), FinLit's data answer is one of them when delivered; Free keeps it uncounted
        return data_answer(request, st, ctx, body, question, kind, cap, n_f, month,
                           "free_plan" if cap <= 0 else "local_mode" if local else "no_key" if no_key else "own_data" if own else cap_why or "budget",
                           ladder.FREE_NOTE if cap <= 0 else "", checking=checking, upgrade=cap <= 0, count=cap > 0,
                           whats_new=wn if wn and wn.get("companies") and cap > 0 else None)
    early = await since_lookup(request, st, store, ctx, body, question) if kind == "question" and wn is None else None
    since_on = bool(early and early.get("prev"))
    # Task #349 PR 4: how the member is linked to the companies the question is about (their shares, funds, ETFs, watchlists, alerts). Only for a
    # member who keeps any of these (one cheap read); the subject worked out here is reused for the answer. No link: answered exactly as before.
    rel = await relation_lookup(request, st, store, ctx, body, question, early) if kind == "question" and wn is None else None
    if wn is not None:                       # about the member's own companies: no company card, no page company, no since block
        early = {"named": [], "page": None, "topic": None, "prev": None}
    if rel is not None and early is None:
        early = {"named": rel["named"], "page": rel["page"], "topic": None, "prev": None}
    # Task #349 fix C: what the answer is about ({kind, id}), sent with meta; the company's tag, links and disclaimer only for a company question
    subject = answer_subject(kind, question, early, body.symbol, wn) if early is not None or kind == "summary" else None
    rel_on = bool(rel and rel["rel"]) and (subject or {}).get("kind") == "company"
    # Task #781 (D18): the facts the member asked FinLit AI to remember go with the question; such an answer is the member's own (never cached)
    kept_facts = await member_facts.for_answer(store.pool, ctx.user_id) if kind == "question" and not checking else []
    facts_on = bool(kept_facts)

    # A repeated first question (same words, same page, same plan, same day) is answered from the cache, at once and without using the allowance.
    # Not when "since you last asked" applies: that answer is the member's own (task #349 PR 3), like the answers about their own lists; nor when
    # the answer carries the member's own holdings (task #349 PR 4).
    key = cache_key((engines.model_of(eng, st, cfg) if eng == "claude" else f"{eng}:{engines.model_of(eng, st, cfg)}") + (":v2" if v2 else ""), ctx, body) if not body.history and wn is None and not checking else None
    if key and world_open:
        key += ":w"                         # Part 20: an answer that could read the desk is its own answer (the desk's list of tools)
    hit = None
    if key and not since_on and not rel_on and not facts_on:
        try:
            hit = await store.redis.get(key)
        except Exception:
            hit = None
    replay_counted = False
    if hit is not None and kind == "question" and not checking:
        # Task #875 (22 Dec 2026, the coordinator for the owner): a same-day replay is free for a member who already paid for this answer today,
        # and one of the month's questions when it serves another member's question; with the month used up, the used-up answer instead.
        if await repeat.paid(store.redis, repeat.key(ctx.user_id, question, body.symbol, body.history), ist_today()):
            hit_n: Optional[int] = await used_safe(store.pool, ctx.user_id, month, kind)
        else:
            hit_n, replay_counted = await count_delivered(store, ctx, question, body, cap, month, kind, checking)
        if hit_n is None:
            note = used_up_note(ctx, cap, kind, month) + " This answer comes from FinLit's own data, without a written answer, and did not use one."
            return data_answer(request, st, ctx, body, question, kind, cap, cap, month, "allowance_used", note, checking=checking)
    if hit is not None:
        n = await used_safe(store.pool, ctx.user_id, month, kind)
        cached = json.loads(hit)
        await served(store, "cached", checking)

        async def replay() -> AsyncIterator[bytes]:
            subj = cached.get("subject") if isinstance(cached.get("subject"), dict) else subject
            try:
                yield sse("meta", {**quota.status(cap, n, month), "cached": True, **({"subject": subj} if subj else {})})
            except BaseException:      # task #875: the member left before the replay's text was handed out: not delivered, given back
                if replay_counted:
                    asyncio.get_running_loop().create_task(_give_back(store, ctx.user_id, month, kind))
                raise
            yield sse("text", {"text": cached["text"]})
            if isinstance(cached.get("charts"), list) and cached["charts"]:      # task #779: the same charts, from the same figures
                yield sse("charts", {"charts": cached["charts"]})
            if isinstance(cached.get("screen"), dict) and cached["screen"].get("state"):     # task #775: the screen offer, made afresh for this member
                try:
                    yield sse("action", await actions.screen_action(store.pool, ctx.user_id, cached["screen"]))
                except Exception:
                    log.exception("ask: the save-screen offer could not be made")
            yield sse("done", {"disclaimer": service.disclaimer_for((subj or {}).get("kind")), "sources": cached.get("tools", []), "pages": cached.get("pages", []),
                               "engine": cached.get("engine") or eng, **({"level": cached["level"]} if cached.get("level") else {}),
                               **({"label": cached["label"]} if cached.get("label") else {}),
                               **({"figures": cached["figures"]} if cached.get("figures") else {}),
                               **({"figureCheck": cached["figureCheck"]} if isinstance(cached.get("figureCheck"), dict) else {}),
                               "counted": replay_counted})
            mem = cached.get("memory")              # task #349 PR 3: a replay is kept too, with the figures the first answer read
            if kind == "question" and isinstance(mem, dict) and isinstance(mem.get("topic"), list):
                memory.keep(store.pool, ctx, question=question, result={"text": cached["text"], "stop": "end_turn"}, topic=mem["topic"],
                            figures=mem.get("figures") or {})
        return StreamingResponse(replay(), media_type="text/event-stream", headers={**STREAM_HEADERS})

    # Task #404: the summary's form changed (a short stance, no scores). A member who already summarised this company today in the old form gets
    # the new form without using another summary of the month.
    free_redo = False
    if kind == "summary" and key and hit is None:
        try:
            for v in service.OLD_SUMMARY_VERSIONS:
                if await store.redis.exists(key.replace(f":{service.SUMMARY_VERSION}:", f":{v}:", 1)):
                    free_redo = True
                    break
        except Exception:
            free_redo = False
    took = not (checking or free_redo)                # a summary or question was taken from the month's allowance (given back on a failure)
    rkey, rowner = None, False                        # task #875: the repeat marks of a question (ask/repeat.py)
    if took and kind == "question":
        rkey = repeat.key(ctx.user_id, question, body.symbol, body.history)
        free_again, rowner = await repeat.claim(store.redis, rkey)
        took = not free_again                         # "Ask again" after a cut answer, or the same question still being answered: not counted again
    owed = False                                      # task #771: Postgres did not answer; the question is owed in Redis, settled later
    try:
        n = await quota.take(store.pool, ctx.user_id, cap, month, kind) if took else await quota.used(store.pool, ctx.user_id, month, kind)
        if took and n is not None:
            settled = await quota.settle(store.pool, store.redis, ctx.user_id, month, cap, kind)
            n = min(cap, n + settled)
    except Exception:
        log.warning("ask: the allowance could not be read or taken (Postgres); answering, settled later", exc_info=True)
        try:
            n = await quota.owe(store.redis, ctx.user_id, month, kind) if took else 0
            owed = took
            await ladder.count(store.redis, "db_down", "engine", checking=checking)
        except Exception:      # Redis does not answer either: nothing can be counted, so the answer comes from FinLit's data without a model
            log.warning("ask: neither store answered; answering from FinLit's data without a model")
            if rkey:
                await repeat.finished(store.redis, rkey, True, rowner)
            return data_answer(request, st, ctx, body, question, kind, cap, 0, month, "db_down", "", checking=checking)
    if n is None:
        # Task #771: the month's questions (or summaries) used up is not a dead end: the answer from FinLit's own data, without a model, not counted,
        # with when they renew (it used to be a 429).
        note = used_up_note(ctx, cap, kind, month) + " This answer comes from FinLit's own data, without a written answer, and did not use one."
        if rkey:
            await repeat.finished(store.redis, rkey, True, rowner)
        return data_answer(request, st, ctx, body, question, kind, cap, cap, month, "allowance_used", note, checking=checking)

    gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                       cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                       origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                       view_as=request.headers.get(VIEW_AS_HEADER))
    if subject is None:                      # task #349 fix C: the subject is worked out once, before meta, and reused for the answer
        named0, page0 = await subject_of(gw, body, question, kind, time.monotonic() + PREREAD_SECONDS)
        early = {"named": named0, "page": page0, "topic": None, "prev": None}
        subject = answer_subject(kind, question, early, body.symbol, wn)

    async def stance_checked(result: Dict[str, Any], messages: List[Dict[str, Any]], gw, emit) -> Dict[str, Any]:
        """Task #404: the Prism summary is a 3-4 sentence stance with no score, no band word, no list and no advice (service.stance_problems).
        An answer that is not is asked again once, with the reasons; the rewrite replaces the first text on the member's screen. If the rewrite
        is still unfit the result is marked `unfit` and the member is told, and the summary is not counted."""
        if not (result.get("text") or "").strip() or result.get("stop") not in ("end_turn", "withdrawn"):
            return result
        problems = service.stance_problems(result["text"])
        if not problems:
            return result
        log.info("ask summary: the first text was not a stance (%s); asking once more", "; ".join(problems))
        await emit("status", {"text": "Putting it in a few lines"})

        async def quiet(event: str, data: Dict[str, Any]) -> None:        # the rewrite is shown whole, once it is checked
            if event == "status":
                await emit(event, data)

        again = messages + [{"role": "assistant", "content": result["text"]}, {"role": "user", "content": service.stance_retry_note(problems) + notes.CLEAN_REWRITE}]
        try:
            r2 = await engines.answer(result.get("engine") or eng, st, cfg, gw, again, quiet, None, st.ask_effort, client_for, allow_fallback=False,
                                      redis=cap_redis, pool=store.pool, holds=holds)
        except engines.Capped:              # the daily cap: the rewrite may not start; the first text was not a stance, as on a rewrite that is not one
            log.warning("ask summary: the rewrite may not start (the daily cap)")
            await emit("replace", {"text": ""})
            return {**result, "text": "", "unfit": True}
        usage = {k: (result.get("usage") or {}).get(k, 0) + (r2.get("usage") or {}).get(k, 0) for k in set(result.get("usage") or {}) | set(r2.get("usage") or {})}
        merged = {**r2, "tools": list(result.get("tools") or []) + list(r2.get("tools") or []), "calls": list(result.get("calls") or []) + list(r2.get("calls") or []),
                  "usage": usage}
        left = service.stance_problems(r2.get("text") or "") if r2.get("stop") == "end_turn" else ["it was not finished"]
        if left:
            log.warning("ask summary: the rewrite was not a stance either (%s)", "; ".join(left))
            await emit("replace", {"text": ""})
            return {**merged, "text": "", "unfit": True}
        await emit("replace", {"text": r2["text"]})
        return merged

    async def growth_checked(result: Dict[str, Any], messages: List[Dict[str, Any]], gw, emit, question: str, want: List[str]) -> Dict[str, Any]:
        """Task #557: a growth rate (CAGR) in the finished answer is worked out again from the financials tool's own figures (ask/growth.py).
        One that is off (for example a per-share figure adjusted again for a bonus it already reflects) is asked again once, with the right
        figure and its working; the rewrite replaces the first text on the member's screen. If the rewrite is still off, or was not finished,
        the checked figure is added under the answer. Only an answer that states a CAGR is checked, so other answers cost nothing more."""
        text = result.get("text") or ""
        if not text.strip() or result.get("stop") != "end_turn":
            return result
        found = growth.claims(text, question)
        if not found:
            return result
        syms: List[str] = []
        for name, args in [*(result.get("calls") or []), *(("", {"symbol": w}) for w in want)]:
            sym = args.get("symbol") if isinstance(args, dict) else None
            if isinstance(sym, str) and sym.strip() and sym.strip().upper() not in syms:
                syms.append(sym.strip().upper())
        fin = tools.BY_NAME["get_financials"].handler

        async def one(sym: str) -> Tuple[str, Dict[str, Dict[int, float]]]:
            try:
                got = await asyncio.wait_for(fin(gw, {"symbol": sym, "period": "annual", "limit": 12}), timeout=8)
                return sym, growth.series(got.data)
            except Exception:       # a figure that cannot be read is not checked; the answer stands as written
                return sym, {}

        read = await asyncio.gather(*(one(x) for x in syms[:3]))
        wrong = growth.problems(found, {k: v for k, v in read if v})
        if not wrong:
            return result
        if time.monotonic() - started + service.DEADLINE + service.WRITE_RESERVE > REWRITE_BY:
            # task #558: after a long (heavy) answer there is no time for a rewrite inside the panel's 120 s: the checked figure goes under the answer
            log.warning("ask: a growth rate did not match the financials (%s); no time to rewrite, the checked figure is added",
                        "; ".join(growth.working(p) for p in wrong))
            fixed = text + growth.correction(wrong)
            await emit("replace", {"text": fixed})
            return {**result, "text": fixed}
        log.warning("ask: a growth rate did not match the financials (%s); asking once more", "; ".join(growth.working(p) for p in wrong))
        await emit("status", {"text": "Checking the growth figures"})

        async def quiet(event: str, data: Dict[str, Any]) -> None:        # the rewrite is shown whole, once it is checked
            if event == "status":
                await emit(event, data)

        again = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": growth.retry_note(wrong) + notes.CLEAN_REWRITE}]
        try:
            r2 = await engines.answer(result.get("engine") or eng, st, cfg, gw, again, quiet, None, st.ask_effort, client_for, allow_fallback=False,
                                    redis=cap_redis, pool=store.pool, holds=holds)
        except Exception:
            log.exception("ask: the growth rewrite failed; the checked figure is added under the first answer")
            r2 = {"text": "", "stop": "failed"}
        usage = {k: (result.get("usage") or {}).get(k, 0) + (r2.get("usage") or {}).get(k, 0) for k in set(result.get("usage") or {}) | set(r2.get("usage") or {})}
        if r2.get("stop") != "end_turn" or engines.no_answer(r2):     # task #866: a rewrite that is only a working note keeps the first answer
            fixed = text + growth.correction(wrong)
            await emit("replace", {"text": fixed})
            return {**result, "text": fixed, "usage": usage}
        merged = {**r2, "tools": list(result.get("tools") or []) + list(r2.get("tools") or []), "calls": list(result.get("calls") or []) + list(r2.get("calls") or []),
                  "usage": usage}
        still = growth.problems(growth.claims(r2["text"], question), {k: v for k, v in read if v})
        final = r2["text"] + (growth.correction(still) if still else "")
        await emit("replace", {"text": final})
        return {**merged, "text": final}

    async def disclosed_checked(result: Dict[str, Any], messages: List[Dict[str, Any]], gw, emit, question: str, want: List[str]) -> Dict[str, Any]:
        """Task #559: an answer that says a company's documents do not give a figure is checked first. The investor presentation, the results
        filing and the call transcript of the period asked are each read with every page searched for the question's key terms (pages.key_terms);
        when any of them names them, the model is asked once to answer again from those pages, and the rewrite replaces the first text. With no
        time left for a rewrite inside the panel's 120 s, a line under the answer says which pages name them. Other answers cost nothing more."""
        text = result.get("text") or ""
        if not text.strip() or result.get("stop") != "end_turn" or not disclosed.says_not_given(text):
            return result
        syms = [str(a.get("symbol")).upper() for n, a in (result.get("calls") or []) if n == "read_company_document" and isinstance(a, dict) and a.get("symbol")]
        sym = (syms or [w.upper() for w in want] or [None])[0]
        left = REWRITE_BY - (time.monotonic() - started)
        if not sym or left < 15:
            return result
        await emit("status", {"text": "Searching every page of the company's documents"})
        reads = await asyncio.gather(*(asyncio.wait_for(tools.run(gw, "read_company_document", {"symbol": sym, "document": k, "question": question[:200],
                                                                                                "max_chars": disclosed.CHECK_CHARS}), timeout=min(35.0, left - 5))
                                       for k in disclosed.DOCS), return_exceptions=True)
        got = [(k, r) for k, r in zip(disclosed.DOCS, reads) if isinstance(r, dict) and not r.get("error")]
        hits = disclosed.found([(k, d) for k, d in ((k, disclosed.parse(r["text"])) for k, r in got) if d])
        if not hits:
            return result
        kinds_hit = {k for k, _ in hits}
        log.warning("ask: an answer said a figure was not disclosed; %s name the question's key terms", ", ".join(sorted(kinds_hit)))
        if time.monotonic() - started + service.DEADLINE + service.WRITE_RESERVE > REWRITE_BY:
            fixed = text + disclosed.pointer(hits)
            await emit("replace", {"text": fixed})
            return {**result, "text": fixed}

        async def quiet(event: str, data: Dict[str, Any]) -> None:        # the rewrite is shown whole, once it is checked
            if event == "status":
                await emit(event, data)

        note = disclosed.retry_note(hits, [r["text"] for k, r in got if k in kinds_hit])
        again = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": note + notes.CLEAN_REWRITE}]
        try:
            r2 = await engines.answer(result.get("engine") or eng, st, cfg, gw, again, quiet, None, st.ask_effort, client_for, allow_fallback=False,
                                    redis=cap_redis, pool=store.pool, holds=holds)
        except Exception:
            log.exception("ask: the not-disclosed rewrite failed; the pages that name the terms are added under the first answer")
            r2 = {"text": "", "stop": "failed"}
        usage = {k: (result.get("usage") or {}).get(k, 0) + (r2.get("usage") or {}).get(k, 0) for k in set(result.get("usage") or {}) | set(r2.get("usage") or {})}
        extra = [("read_company_document", {"symbol": sym, "document": k}) for k in sorted(kinds_hit)]
        if r2.get("stop") != "end_turn" or engines.no_answer(r2):     # task #866: a rewrite that is only a working note keeps the first answer
            fixed = text + disclosed.pointer(hits)
            await emit("replace", {"text": fixed})
            return {**result, "text": fixed, "usage": usage, "calls": list(result.get("calls") or []) + extra}
        await emit("replace", {"text": r2["text"]})
        return {**r2, "tools": list(result.get("tools") or []) + list(r2.get("tools") or []),
                "calls": list(result.get("calls") or []) + extra + list(r2.get("calls") or []), "usage": usage}

    pre: Dict[str, Any] = {}               # task #771: what was read before the model, for the no-model rungs
    fails: List[str] = []                  # task #771: each engine failure's reason, in order (ask/engine.py on_failure)
    fail_engines: List[str] = []

    async def heard(engine_: str, reason: str, exc: Optional[BaseException]) -> None:
        """Task #771: an engine failed (ask/engine.py tries the next one). Kept for the count; a refused key alerts the team (gap 10)."""
        fails.append(reason)
        fail_engines.append(engine_)
        if reason == "key_refused":
            log.error("ask: the %s API key was refused", {"openai": "OpenAI", "perplexity": "Perplexity"}.get(engine_, "Anthropic"))
            asyncio.get_running_loop().create_task(ladder.alert_key_refused(store, engine_))

    def early_want() -> List[str]:
        e = early or {}
        return ([e["page"]] if e.get("page") else []) + list(e.get("named") or []) or ([body.symbol] if kind == "summary" and body.symbol else [])

    async def run() -> AsyncIterator[bytes]:
        try:
            async for chunk in run_inner():
                yield chunk
        finally:
            await gw.aclose()

    async def run_inner() -> AsyncIterator[bytes]:
        out: List[bytes] = []
        wrote = False                       # words of the answer are on the member's screen now
        first: Optional[float] = None       # task #761: seconds to the answer's first words (the scorecard's speed row)

        async def emit(event: str, data: Dict[str, Any]) -> None:
            nonlocal wrote, first
            if event in ("text", "replace") and data.get("text") and first is None:
                first = time.monotonic() - started
            if event == "text" and data.get("text"):
                wrote = True
            elif event == "replace":
                wrote = bool(data.get("text"))  # "" clears a tool round's lead-in: nothing of the answer is left on screen
            out.append(sse(event, data))

        async def prepare() -> Dict[str, Any]:
            """Everything read before the model starts, inside one budget (task #349: it used to be up to 25 s of cards and 35 s of documents,
            outside the deadline and with no keep-alive); a read not finished in time is left out and the model may read it itself."""
            until = (started if early is not None else time.monotonic()) + PREREAD_SECONDS
            world_ai.OPEN.set(world_open)    # Part 20: this answer's tool list (tools.definitions) includes the desk's only while it is open
            if early is not None:            # task #349 PR 3: already worked out to look for an earlier answer
                named, page = early["named"], early["page"]
            else:
                named, page = await subject_of(gw, body, question, kind, until)
            want = ([page] if page else []) + named
            # Task #312 (developer file 20): a summary is written from the FinLit Prism card's own figures, not the whole company page (which
            # took 6 to 7 s to read before anything was written, and the text drifted).
            card_tool = "get_finlit_prism" if kind == "summary" else "get_company_card"
            for sym in want[:READ_FIRST]:
                await emit("status", {"text": "Reading the FinLit Prism card" if kind == "summary" else tools.label("get_company_card", {"symbol": sym})})
            # Task #349 PR 3: with an earlier answer to compare, the company's filings since then are read with the cards (one call).
            prev = early.get("prev") if early else None
            subj = early["topic"][2] if prev and early["topic"][1] == "company" else None
            feed_args = {"kind": "news", "symbol": subj, "limit": 12}
            if subj:
                await emit("status", {"text": tools.label("get_news_and_filings", feed_args)})
            # WRITER PR 1 (the coordinator, 26 Dec 2026): beside each company's card, FinLit's own figures for it (ask/companyblock.py, the one
            # builder FinLit's own AI uses too): the About line, the quarter against a year earlier, the industry's registry measures with both
            # periods, filing and meaning, the last dividend, and the Glossary meaning of the terms the question names. Read with the cards.
            block_syms = want[:READ_FIRST] if kind == "question" and wn is None else []
            both = await within([tools.run(gw, card_tool, {"symbol": s}) for s in want[:READ_FIRST]] + ([tools.run(gw, "get_news_and_filings", feed_args)] if subj else [])
                                + [companyblock.read(gw, s, question, terms=i == 0, until=until) for i, s in enumerate(block_syms)], until)
            got = [g or LATE for g in both[:len(want[:READ_FIRST])]]
            feed = both[len(want[:READ_FIRST])] if subj else None
            co_blocks = [b for b in both[len(want[:READ_FIRST]) + (1 if subj else 0):] if b]
            cards = [g["text"] for g in got if not g["error"]]
            co_text = [companyblock.render(b) for b in co_blocks]
            if kind == "question" and wn is None:
                if want:              # a second company the question names that FinLit does not hold is said so by name (set 5 Q12)
                    unheld = companyblock.unheld_names(question, [b["name"] for b in co_blocks])
                    try:
                        index = await companies.load(gw) if unheld else ([], set())
                    except Exception:   # the index cannot be read: no name is said to be missing
                        index, unheld = ([], set()), []
                    for cand in unheld:     # only a name the company index does not know in any form (an alias, a short or old name)
                        if not companyblock.known_name(cand, *index) and not await companies.named_in(gw, cand, limit=1):
                            co_text.append(companyblock.not_held(cand))
                if not co_blocks:     # no company block: the Glossary meanings of the terms the question names, on their own
                    co_text.append(companyblock.render_terms(companyblock.terms_of(question)))
            card = "\n".join(cards + [t for t in co_text if t]) or None
            # the block's figures count as read for the figure check (memory.tool_results_of), like the card they sit beside
            co_reads = [("get_company_block", {"symbol": b["symbol"]}, {"text": t, "error": False}) for b, t in zip(co_blocks, co_text)] + \
                [("lookup_glossary", {}, {"text": t, "error": False}) for t in co_text[len(co_blocks):] if t]
            # Task #253: the kind of question (a company, the economy, a company's financials, daily news, a term, valuation, rules, funds, a
            # sector) decides which sources come first and which of the team's sites the web search keeps to (named in the note with the question).
            # The AI summary is about the page's company only.
            kinds = routing.classify(question, named_company=bool(named), on_company_page=bool(page)) if kind == "question" and wn is None else []
            # Task #255 / #254: a question about what a company's own document says reads that document now. Task #254 rework (the owner, 19 Nov
            # 2026): any question about a company reads its newest presentation, results filing and call transcript first, in that order, each
            # bounded to its best pages; a question about its issues, risks or health also reads FinLit Prism and the ownership changes. The
            # company the question names comes first, then the page's company; with no company there is nothing to read.
            doc_kinds = service.company_documents(question, kinds) if kind == "question" else []
            doc_sym = (named or ([page] if page else []) or [None])[0]
            # Task #349 PR 5: a follow-up carries the figures its earlier answers read. When they are about the same company and the follow-up
            # names no document ("and its margins?"), its documents are not read again before the model (it may still read one itself).
            carried = followup.note(body.history) if kind == "question" and body.history else ""
            if carried and doc_sym and followup.about(carried, doc_sym) and not service.document_intents(question):
                doc_kinds = []
            lens = question
            if doc_sym and service.bank_like(got[want.index(doc_sym)]["text"] if doc_sym in want[:READ_FIRST] and not got[want.index(doc_sym)]["error"] else None):
                lens = f"{question[:150]} {pages.BANK_TERMS}"          # a bank, an NBFC or an insurer is read for its own measures
            # WRITER PR 1: the 2nd and 3rd companies the question names get their best documents too, inside the same total (ask/evidence.doc_plan)
            doc_syms = ([doc_sym] + [s for s in named if s != doc_sym]) if doc_sym and kind == "question" else [doc_sym]
            doc_reads = [{"symbol": s, "document": k, "question": lens[:200], "max_chars": c}
                         for s, k, c in evidence.doc_plan(doc_syms, doc_kinds, service.document_shares(doc_kinds, lens != question))] if doc_sym else []
            extra: List[Any] = []
            if doc_sym and "company" in kinds and service.ISSUE_WORDS.search(question):
                extra = [("get_finlit_prism", {"symbol": doc_sym}), ("get_company_section", {"symbol": doc_sym, "section": "ownership_insights"})]
            n_q = service.quarters_asked(question) if doc_sym and kind == "question" else 0
            if n_q:          # task #560: a question over several quarters reads the filing history of each of them before the model starts
                extra.append(("search_company_filings", {"symbol": doc_sym, "query": question[:200], "quarters": n_q}))
            for d in doc_reads:
                await emit("status", {"text": tools.label("read_company_document", d)})
            asked = [("read_company_document", d) for d in doc_reads] + extra
            # Task #614: a question about the page the member asked from ("these results", "what does this page show") reads that page first.
            public_page = owndata.public_page(body.page)   # W1b: an account page (/portfolio, /watchlist ...) is never named to the writer
            pnote, here = site_pages.page_note(public_page, question) if kind == "question" else ("", None)
            # Global Desk Part 20 (D121): a question about a desk story, driver, heat map, brief or a page's global links reads that desk
            # tool first (at most two), in place of the whole desk page.
            wreads = world_ai.preread(question, public_page, named) if world_open else []
            if wreads and here and here[0].startswith("world"):
                here = None
            if here:
                asked.append(("read_finlit_page", {"page": here[0], **here[1]}))
                await emit("status", {"text": site_pages.label({"page": here[0]})})
            for wn_, wa_ in wreads:
                asked.append((wn_, wa_))
                await emit("status", {"text": tools.label(wn_, wa_)})
            # Task #868: a question about one industry with a deep report that asks its combined figures, a peer table or a KPI reads that industry's
            # Learn doc first (its Full report's parts and its KPI table), with a note to use it before the web.
            own = ownreports.preread(question, ownreports.slugs_of(learn_tree.by_slug()), want) if kind == "question" and wn is None else None
            if own and not (here and here[0] == "learn_docs"):
                asked.append(own[0])
                await emit("status", {"text": "Reading FinLit's own industry report"})
            elif not own and not here and kind == "question" and wn is None:
                theme = evidence.theme_search(question, kinds, named, False, page, followup=bool(body.history))   # WRITER PR 1: a theme question with no Learn doc
                if theme:
                    asked.append(theme)
                    await emit("status", {"text": tools.label(*theme)})
            res = await within([tools.run(gw, n, a) for n, a in asked], until) if asked else []
            reads = [(r, x) for r, x in zip(asked, res) if x is not None]          # a read not finished in time is left out
            if len(reads) < len(asked):
                log.warning("ask: %d of %d reads before the model were not finished in %ss", len(asked) - len(reads), len(asked), int(PREREAD_SECONDS))
            # WRITER W1b (24 Dec 2026): the note is built from named blocks; only those on owndata.OUTSIDE_BLOCKS go to the outside writer.
            blocks = owndata.Blocks()
            blocks.add("route", routing.note(kinds))
            blocks.add("stance", service.stance_note(question) if kind == "question" else "")   # task #270
            blocks.add("page", pnote)         # task #614: the page the member is on, and the FinLit pages the question points to
            blocks.add("own_report", own[1] if own else "")   # task #868: FinLit's own report first
            blocks.add("demerger", companies.demerger_note(question) if kind == "question" else "")   # task #867: two listed companies since a demerger
            blocks.add("world", world_ai.note(question, public_page) if world_open else "")   # Part 20: the desk's tools, citations and wording
            shape_kind = blueprints.kind_of(question, kinds, bank=lens != question) if kind == "question" and wn is None else None
            # Task #538: the team's question bank. The question is labelled like the bank's 596 (bucket, intent, data code, user type, refusal) and
            # the note says what that label needs: the intent's must and must-not, the freshness rule, the depth, the bucket's sources, an example.
            # A short follow-up ("and last year?") is labelled with the question before it. Not for a greeting or "what's new in my holdings".
            label = None
            # The owner, 7 Dec 2026: the answering level (ask/depth.py): the member's choice, else the question's words, its kind and its weight.
            level = depth.level_of(question, shape_kind, heavy=service.heavy(question, len(set(want))), chosen=body.depth) if kind == "question" else None
            if kind == "question" and wn is None and shape_kind != "greeting":
                prior = next((t.content for t in reversed(body.history) if t.role == "user"), "") if body.history and len(question.split()) < 8 else ""
                label = qbank.classify(f"{prior} {question}".strip() if prior else question)
                if not checking:     # task #814 (F6): the most-asked questions: the nearest bank question's id counted, never the member or their words
                    await ownwriter.count_hit(store.redis, label, datetime.now(service.IST).date())
                if prior:
                    label.refusal = qbank.refusal_of(question)          # a refusal is read from the new words only
                blocks.add("qbank", qbank.note(label, kinds, question, level=level or "standard"))
            if v2 and shape_kind:            # answer style v2: the shape of the answer for this kind of question (ask/blueprints.py)
                blocks.add("blueprint", blueprints.blueprint(shape_kind, level or "standard"))
            if level:                        # the level's shape and reading plan, after the cached prefix (ask/depth.py)
                blocks.add("depth", depth.note(level))
            extra_reads = [("get_news_and_filings", feed_args, feed)] if feed and not feed.get("error") else []
            if prev:
                # Task #349 PR 3: what changed since the earlier answer, worked out without a model from what was read just now (the cards, the
                # documents) and the filings since then. The facts go in the note with the question, after the cached prefix.
                now_reads = [(card_tool, {"symbol": s}, g) for s, g in zip(want[:READ_FIRST], got)] + [(n, a, x) for (n, a), x in reads]
                now = memory.tool_results_of([], now_reads)
                facts = memory.diff(prev["figures"], memory.extract_figures(now), asked_at=prev["askedAt"], subject=subj,
                                    prev_plan=prev["plan"], now_plan=plan_key(ctx), locked=memory.locked_of(now))
                items = memory.new_items(feed["text"], prev["askedAt"]) if extra_reads else []
                await emit("since", memory.since_payload(prev, facts, items, subj))   # shown to the member, from FinLit's server
                blocks.add("since", memory.since_note(prev, facts, items))   # W1b: an earlier chat; never on the outside list
            # WRITER W1b (24 Dec 2026): the member's own link to the company (task #349 PR 4, mine.note) and their saved facts (task #781,
            # member_facts.note) are never added to a request for the writer: account data stays home. The tags on the answer stay (below).
            blocks.add("followup", carried)  # task #349 PR 5: the figures the earlier answers of this chat read, with their dates
            wn_figures = None
            if wn is not None:               # task #349 PR 5: what is new in the member's own companies, worked out without a model
                await emit("status", {"text": "Reading what is new in your companies"})
                wn_asked = whatsnew.reads(wn)
                got_wn = await within([tools.run(gw, n, a) for n, a in wn_asked], until)
                entries, wn_figures = whatsnew.build(wn, [(n, a, x) for (n, a), x in zip(wn_asked, got_wn)], plan_key(ctx))
                blocks.add("whatsnew", whatsnew.note(entries))   # W1b: such a question stays home; never on the outside list
            note = blocks.text()
            if blocks.dropped:
                log.info("ask: blocks kept from the outside writer: %s", ",".join(blocks.dropped))
            # task #349 PR 5: "what's new" is about all the member's companies, the page's company among them: the page is not named
            messages = service.build_messages([t.model_dump() for t in body.history], question, body.symbol if wn is None else None, plan_key(ctx), card, note,
                                              page_is_subject=bool(page) or kind != "question")
            prefetched = [r for r, _ in reads]
            if prefetched:
                service.with_prefetches(messages, [(n, a, x) for (n, a), x in reads])
            # task #558: a heavy question (several companies or periods, a bridge, a reconciliation, a comparison, a stress test) gets more time and rounds
            budget = service.normal() if kind == "summary" else service.budget_for(question, len(set(want)))
            effort = st.ask_effort_v2 if v2 else st.ask_effort
            room = None
            if level:                        # the level's time (writing may finish past the deadline), room and thinking
                budget, room, effort = depth.budget(level, budget), depth.max_tokens(level, st), depth.effort(level, effort)
            if budget.heavy:
                log.info("ask: a heavy question: %ss and %d tool rounds", int(budget.deadline), budget.rounds)
            log.info("ask: level=%s deadline=%ss write_until=%ss room=%s effort=%s", level, int(budget.deadline), int(budget.write_until), room, effort)
            # task #771: what was read before the model, kept for the no-model rungs if every engine fails
            pre.update(messages=copy.deepcopy(messages), cards=[(card_tool, {"symbol": s}, g) for s, g in zip(want[:READ_FIRST], got)] + extra_reads + co_reads,
                       named=named, want=want, page=page)
            result = await engines.answer(eng, st, cfg, gw, messages, emit, prefetched, effort, client_for, budget=budget, spent=spent, max_tokens=room,
                                          on_failure=heard, redis=cap_redis, pool=store.pool, holds=holds)
            if kind == "summary":
                result = await stance_checked(result, messages, gw, emit)
            else:
                result = await disclosed_checked(result, messages, gw, emit, question, want)
                result = await growth_checked(result, messages, gw, emit, question, want)
            return {"result": result, "want": want, "named": named, "page": page, "kinds": kinds, "messages": messages, "shapeKind": shape_kind, "level": level,
                    "bank": label.as_dict() if label else None,
                    "cards": [(card_tool, {"symbol": s}, g) for s, g in zip(want[:READ_FIRST], got)] + extra_reads, "wnFigures": wn_figures}

        yield sse("meta", {**quota.status(cap, n, month), "cached": False, "subject": subject})
        if rel_on:                           # task #349 PR 4: the tags on the answer ("You hold this", "In 2 of your funds" ...)
            yield sse("relation", {"tags": mine.tags(rel["rel"])})
        result: Optional[Dict[str, Any]] = None
        want: List[str] = []
        done_: Dict[str, Any] = {}
        err: Optional[Dict[str, str]] = None
        why: Optional[str] = None             # task #771: the first failure's reason (ask/ladder.REASONS), when the first engine did not answer
        task = asyncio.create_task(prepare())
        try:
            quiet = time.monotonic()
            while not task.done() or out:
                while out:
                    quiet = time.monotonic()
                    yield out.pop(0)
                if not task.done():
                    await asyncio.wait({task}, timeout=0.05)
                    if time.monotonic() - quiet >= PING_SECONDS:   # task #349: questions too, while the data is read and the model thinks
                        quiet = time.monotonic()
                        yield sse("ping", {})
            done_ = task.result()
            result, want = done_["result"], done_["want"]
            state["result"] = result
        except Exception as e:                  # every engine failed (ask/engine.py tried the stand-ins): the no-model rungs answer below
            why = fails[0] if fails else ladder.reason_of(e)
            if ladder.reason_of(e) == "failed":
                log.exception("ask: failed")
            else:
                log.warning("ask: every engine failed (%s: %s)", type(e).__name__, str(getattr(e, "message", e))[:200])
            err = {"code": why}
        finally:
            if not task.done():                 # the member left (Stop, a closed panel): the work stops too, no more tokens are spent
                task.cancel()
        while out:
            yield out.pop(0)
        # Task #771 (FinLit AI B7): no answer from any engine (an error, a refusal with no text, an empty answer, a summary twice unfit) is never
        # a dead end: the answer from FinLit's own data, without a model (the figures this answer already read, else a few quick reads), else
        # what FinLit has on this. Not counted, not cached. An answer where time ran out gets the figures read added under it.
        rung: Optional[str] = None
        if err is None and result is not None:
            if result.get("unfit"):
                why = "unfit"
            elif not (result.get("text") or "").strip():
                why = engines.no_answer(result) or "empty"
                log.warning("ask: %s for %s ended with no text (stop=%s, output tokens=%s)", kind, body.symbol, result.get("stop"),
                            (result.get("usage") or {}).get("output"))
            elif engines.no_answer(result) == "working_note":
                # Task #866: every engine's reply was only a working note, a plan or a timeout message: a dead end, so FinLit's own data answers
                why = "working_note"
                log.warning("ask: %s for %s ended as a working note only (stop=%s, %s words)", kind, body.symbol, result.get("stop"),
                            len((result.get("text") or "").split()))
        if err is not None and why in engines.CAP_REASONS and kind == "question" and wn is None and not body.history:
            # The daily cap (26 Dec 2026, the coordinator): the budget passed the check above but the reservation was refused when the writer
            # would start (answers running at once filled it, or the spend became unreadable). The member gets the answer card the card gate
            # would have given, never the bare figures line; with no card, the no-model answer below. Not counted (given back), like it.
            try:
                cd_late = await card_lookup(request, st, store, ctx, body, question)
            except Exception:
                log.warning("ask: the answer card after the daily cap could not be read", exc_info=True)
                cd_late = None
            if cd_late is not None and branch:
                from . import answergeneral
                cd_late = answergeneral.card_line_one(cd_late, question)
            if cd_late is not None:
                await gw.aclose()
                await ladder.count(store.redis, why, "card", checking=checking)
                await served(store, "computed", checking, card=1, card_ms=int((time.monotonic() - started) * 1000))
                if took:
                    await give_back_safe(store, ctx.user_id, month, kind, owed)
                    state["returned"] = True
                state["delivered"] = True
                yield sse("replace", {"text": cd_late["text"]})
                yield sse("done", {"disclaimer": service.disclaimer_for("company" if cd_late["kind"] in ("figures", "compare") else
                                                                        (cd_late.get("subject") or {}).get("kind")),
                                   "sources": cd_late.get("sources") or [], "pages": cd_late.get("pages") or [], "engine": cards.ENGINE,
                                   "label": cards.LABEL, "card": cd_late["kind"], "level": cd_late.get("level") or shapedcards.level_of(cd_late),
                                   "reason": why, "counted": False,
                                   **({"followups": list(cd_late["followups"])} if cd_late.get("followups") else {}),
                                   **({"parts": cd_late["parts"]} if cd_late.get("parts") else {}),
                                   **({"check": {"style": "v2" if v2 else "v1", "engine": cards.ENGINE, "model": None, "kind": None,
                                                 "card": cd_late["kind"], "stop": "card", "usage": {}, "reason": why}} if checking else {})})
                return
        if err is not None or why in ("unfit", "declined", "slow", "empty", "working_note"):
            reads = memory.tool_results_of(pre.get("messages") or [], pre.get("cards") or [])
            who = list(pre.get("want") or early_want())
            try:
                # OWN-AI (M9/M10 C1 to C3; behind ASK_EXPLAIN): a follow-up with no subject of its own takes the member's last one
                asked, back = await carried(request, gw, question, body)
                fb = ({"rung": "clarify", "text": back, "calls": [], "tools": [], "pages": []} if back
                      else await ladder.no_model(gw, asked, named=who, reads=reads))
            finally:
                await gw.aclose()
            rung = fb["rung"]
            # B7's review of #2640: a question back is no failed answer, here as in data_answer (served "clarify", engine "clarify", never in
            # ask:failed, #873's clarify rule); given back like every other answer without written words
            asked_back = rung == "clarify"
            if asked_back:
                await served(store, "clarify", checking)
            else:
                await ladder.count(store.redis, why or "failed", rung, checking=checking)
                await ladder.count_topic(store.redis, fb, checking=checking)
                await served(store, "fallback", checking)
            fb_engine = "clarify" if asked_back else ladder.engine_of(rung)
            if took:
                await give_back_safe(store, ctx.user_id, month, kind, owed)
                state["returned"] = True
            state["delivered"] = True
            yield sse("replace", {"text": fb["text"]})
            yield sse("done", {"disclaimer": service.disclaimer_for((subject or {}).get("kind")), "sources": sorted(set(fb["tools"])), "pages": fb["pages"],
                               "engine": fb_engine, "fallback": rung, "reason": why or "failed", "counted": False,
                               **shaped_done(fb),
                               **({"check": {"style": "v2" if v2 else "v1", "engine": fb_engine, "model": None, "kind": None,
                                             "stop": "clarify" if asked_back else "fallback",
                                             "usage": {}, "fallback": rung, "reason": why, **shaped_check(fb)}} if checking else {})})
            return
        await gw.aclose()
        not_counted = False                  # task #875: an answer with no written words (only what FinLit read) does not use one of the month's
        if result is not None and (result.get("text") or "").startswith("FinLit AI ran out of time"):
            # service.ran_out(): time ran out before any word; the figures FinLit read are added under it (rung 3), never only "ran out"
            reads = memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or [])
            lines, _ = ladder.facts_of(reads)
            lines = ladder.describe_only(lines)
            if lines:
                result["text"] = result["text"] + "\n\n" + "\n".join(["What FinLit read for it:", ""] + lines)
                yield sse("replace", {"text": result["text"]})
            why, rung = "ran_out", ("data" if lines else "have")
            await ladder.count(store.redis, why, rung, checking=checking)
            if took:
                # Task #875: time ran out before any written word, so the member has only what FinLit read (the ladder's rung 3 or 4): given back,
                # as docs/ASK-AI.md says of a too-slow answer and as every other no-model answer is (it was counted)
                await give_back_safe(store, ctx.user_id, month, kind, owed)
                state["returned"] = True
                not_counted = True
        elif fails:
            # the first engine failed and another answered (or the same one, asked again): counted by the rung that answered
            why = fails[0]
            rung = "retry" if result is not None and result.get("engine") == fail_engines[0] else "standin"
            await ladder.count(store.redis, why, rung, checking=checking)
        assert result is not None
        shape_kind = done_.get("shapeKind")
        level = done_.get("level")
        if result["text"]:                   # task #610: web sources as tidy links (no brackets around them, no tracking parameters), for every answer
            linked = shape.plain_words(shape.clean_links(result["text"]))     # task #628: no "supplied excerpts", one "Sources:" line
            linked = shape.tool_names(linked, TOOL_TITLES)                     # task #867: a tool's title, never its internal name
            linked = shape.competitors(linked)                                 # task #867: never a competitor as a source
            linked = shape.one_sources(linked)                                 # task #867: one "Sources:" line, every source once
            linked = shape.one_since(linked)                                   # task #867: one "Since you last asked" line
            linked = shape.one_date_note(linked)                               # task #867: a repeated "date not given" is said on none
            linked = shape.no_stance_unmeasured(linked)                        # task #867: no stance when the measure could not be made
            linked = shape.sources_line(linked, result["tools"], TOOL_TITLES)  # task #867: FinLit's reads named when no source is
            if linked != result["text"]:
                result["text"] = linked
                yield sse("replace", {"text": linked})
        if result["text"]:                   # task #866: a plan or a timeout note left in a full answer is cut ("One last web search ...")
            cleaned, cut_n = notes.cut(result["text"])
            if cut_n and cleaned:
                log.info("ask: %d planning or working-note sentences cut from an answer", cut_n)
                result["text"] = cleaned
                yield sse("replace", {"text": cleaned})
                await ladder.count_cut(store.redis, cut_n, checking=checking)
        if result["text"] and result["stop"] not in ("withdrawn", "withheld"):  # task #867: an answer never contradicts its own figures (ask/claims.py)
            consistent, n_claims = claims.unchanged_claims(result["text"])
            consistent, sum_note = claims.parts_and_total(consistent)
            if n_claims or sum_note:
                log.info("ask: %d 'unchanged' claim(s) beside two different amounts taken off; sum note: %s", n_claims, sum_note or "-")
                result["text"] = consistent
                yield sse("replace", {"text": consistent})
        # Global Desk Part 20 (D121): an answer that read the desk passes the desk's wording checker (profile "desk") or is withheld; one that
        # passes carries D5's fixed label "AI-assisted · not reviewed" (the done event's `label`).
        world_read = world_open and world_ai.used(result["tools"])
        if world_read and result["text"] and result["stop"] != "withdrawn":
            bad = world_ai.check(result["text"])
            if bad:
                log.warning("ask: a Global Desk answer was withheld by the desk's wording check (%s)", "; ".join(bad[:4]))
                result["text"], result["stop"] = world_ai.WITHHELD, "withheld"
                yield sse("replace", {"text": world_ai.WITHHELD})
        world_label = world_ai.LABEL if world_read and result["text"] and result["stop"] not in ("withdrawn", "withheld") else None
        facts_added = False
        if result["stop"] in ("withdrawn", "withheld"):
            # Task #771 (gap 7): an answer withdrawn as advice-like (or withheld by the desk's check) keeps the facts: the figures this answer read,
            # for any subject, each with its source, every line through the same advice check. The no-advice rule stays absolute: the withdrawn
            # words are never shown.
            reads = memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or [])
            lines = ladder.describe_only(ladder.facts_of(reads)[0])
            if lines:
                result["text"] = result["text"] + "\n\n" + "\n".join([ladder.FACTS_AFTER_WITHDRAWN, ""] + lines)
                facts_added = True
                yield sse("replace", {"text": result["text"]})
            await ladder.count(store.redis, result["stop"], "data" if lines else "have", checking=checking)
        if v2 and result["text"] and result["stop"] == "end_turn":   # answer style v2: small slips mended without a model (ask/shape.py)
            tidied = shape.tidy(result["text"])
            if tidied != result["text"]:
                result["text"] = tidied
                yield sse("replace", {"text": tidied})
        if result["text"] and result["stop"] not in ("withdrawn", "withheld"):  # task #867: the member's equal-weighted portfolio said so, with no stance
            said = risk.equal_mix_said(result["text"], memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or []))
            if said != result["text"]:
                result["text"] = said
                yield sse("replace", {"text": said})
        m = shape.measure(result["text"] or "")
        log.info("ask shape: style=%s kind=%s words=%s sections=%s points=%s figures=%s cited=%s problems=%s", "v2" if v2 else "v1", shape_kind,
                 m["words"], m["sections"], m["points"], m["figures"], m["citedFigures"], "; ".join(shape.problems(m, shape_kind, level)) or "-")
        # Task #762 (B4): every figure checked against what this answer read; with the switch on, a point whose figure was not found is left out.
        fc = await figure_check(store, result, done_, checking)
        if fc and fc.get("replaced"):
            yield sse("replace", {"text": result["text"]})
        second_links: List[Dict[str, str]] = []
        if result["text"] and kind == "question" and result["stop"] not in ("withdrawn", "withheld", "refusal"):
            # task #961, fix 2: no answer says a document lacks a figure; its documents are searched once more first (ask/secondread.py)
            from . import secondread
            try:
                mended, second_links = await secondread.checked(
                    store.pool, question, result["text"], want,
                    secondread.docs_of(memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or [])))
            except Exception:                    # the documents not reached: the claim still goes, with no list of what was read
                log.warning("ask: the second search of the documents failed", exc_info=True)
                mended = secondread.settle(result["text"], [])[0] if want else result["text"]
            if mended != result["text"]:
                result["text"] = mended
                yield sse("replace", {"text": mended})
        # Task #840 part 2 (D7): with the Console switch "ask_trace" on, what this answer read is kept so it can be replayed on the same data
        trace = None
        if not checking and result.get("text") and kind == "question":
            from . import replay
            trace = await replay.keep(store, question, result["text"], memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or []),
                                      result.get("engine") or eng, result.get("model"), fc)
        if checking:                         # a test question: the text and its measures, nothing kept, nothing counted
            state["delivered"] = True
            yield sse("done", {"disclaimer": service.disclaimer_for((subject or {}).get("kind")), "sources": sorted(set(result["tools"])), "pages": [],
                               "engine": result.get("engine") or eng,
                               "check": {"style": "v2" if v2 else "v1", "engine": result.get("engine") or eng, "model": result.get("model"), "kind": shape_kind, "level": level, "measures": m, "problems": shape.problems(m, shape_kind, level),
                                         "usage": result.get("usage"), "stop": result.get("stop"), "bank": done_.get("bank"),
                                         **({"figureCheck": figcheck.public(fc)} if fc else {})}})
            return
        await record(store, result, ctx=ctx, kind=kind, qtypes=done_.get("kinds"), seconds=time.monotonic() - started, first_seconds=first)
        state["recorded"] = True
        await engines.release_holds(store.redis, holds)      # the cost is in the day's spend now: the reservations go
        await served(store, "fresh", figures=m["figures"], cited=m["citedFigures"])
        personal = any(t.startswith("get_my_") for t in result["tools"])
        # "aligned with the web pages" (task #218): the FinLit pages this answer read, as links under it; the companies read before the model started count first
        links = pages.page_links([("get_company_card", {"symbol": s}) for s in want[:READ_FIRST]] + list(result.get("calls") or []))
        if subject.get("kind") != "company":  # task #349 fix C: no company report or Prism link under an economy, sector or market answer
            links = [x for x in links if not x["to"].startswith(("/stocks/", "/prism/"))]
        links += [x for x in second_links[:4] if all(x["to"] != y["to"] for y in links)]      # task #961: the filing pages the second search found
        if wn is not None:                  # task #349 PR 5: the answer is about the member's own companies
            links = (whatsnew.NOTHING_PAGES[:1] + [x for x in links if x["to"] != "/holdings"])[:4]
        # Task #349 PR 2: question memory (ask/memory.py), written in the background from what this answer already read.
        snap = memory.after_answer(store.pool, ctx, kind=kind, question=question, result=result, named=done_["named"], page=done_["page"],
                                   kinds=done_["kinds"], messages=done_["messages"], cards=done_["cards"], figures=done_.get("wnFigures"))
        # Task #349 PR 5: the figures this answer read, with their dates, for the panel to send back with a follow-up.
        reads_ = memory.tool_results_of(done_["messages"], done_["cards"]) if kind == "question" else []
        figs = followup.summary(reads_) if kind == "question" else ""
        # Task #779 (D17): charts drawn from the figures this answer's own tools returned (never the model's words), each with its source and date
        drawn = answer_charts.build(reads_, question) if result["text"] and result["stop"] not in ("withdrawn", "withheld") else []
        if drawn:
            yield sse("charts", {"charts": drawn})
        # Task #775 (D16): an answer that ran a screen offers to save it, from the filters its own screen_stocks call used (never the model's words)
        scr = actions.screen_from_calls(result.get("calls")) if kind == "question" and result["text"] and result["stop"] not in ("withdrawn", "withheld") else None
        if scr:
            try:
                yield sse("action", await actions.screen_action(store.pool, ctx.user_id, scr))
            except Exception:
                log.exception("ask: the save-screen offer could not be made")
        if key and result["text"] and result["stop"] in ("end_turn",) and not personal and not since_on and not rel_on and not facts_on:
            try:
                await store.redis.set(key, json.dumps({"text": result["text"], "tools": result["tools"], "pages": links, "subject": subject, "engine": result.get("engine") or eng, "level": level, **({"figures": figs} if figs else {}),
                                                       **({"charts": drawn} if drawn else {}),
                                                       **({"screen": scr} if scr else {}),
                                                       **({"label": world_label} if world_label else {}),
                                                       **({"figureCheck": figcheck.public(fc)} if fc and fc.get("figures") else {}),
                                                       **({"memory": snap} if snap else {})}, default=str),
                                      ex=SUMMARY_CACHE_SECONDS if kind == "summary" else CACHE_SECONDS)
            except Exception:
                pass
        state["delivered"] = True
        yield sse("done", {"disclaimer": service.disclaimer_for(subject.get("kind")), "sources": sorted(set(result["tools"])), "pages": links,
                           "engine": result.get("engine") or eng, **({"level": level} if level else {}), **({"figures": figs} if figs else {}),
                           **({"fallback": rung, "reason": why} if rung else {}), **({"facts": True} if facts_added else {}),
                           **({"counted": False} if not_counted else {}),
                           **({"label": world_label} if world_label else {}),
                           **({"figureCheck": figcheck.public(fc)} if fc and fc.get("figures") else {}),
                           **({"trace": trace} if trace else {})})

    state: Dict[str, Any] = {"delivered": False, "returned": False, "recorded": False, "result": None}

    async def close_holds() -> None:
        """The daily cap: an answer whose cost record() did not write (not shown, a test question, the member left, an error) still cost
        money: each finished attempt's cost added to the day's spend as "extra", then its reservations given back."""
        await engines.release_holds(store.redis, holds, store.pool, unrecorded=not state["recorded"])

    async def guarded() -> AsyncIterator[bytes]:
        """Task #312: a summary the member did not receive is given back: the client left (Stop, a closed page) or the stream was cut (a deploy)
        before "done". Errors give it back inside run(); this covers the rest."""
        try:
            async for chunk in run():
                if chunk.startswith(b"event: error"):
                    state["returned"] = True
                yield chunk
        finally:
            if took and kind == "summary" and not state["delivered"] and not state["returned"]:
                asyncio.get_running_loop().create_task(_give_back(store, ctx.user_id, month, kind, owed))
            if rkey:      # task #875: a question not received in full (and not given back) can be asked again without using another
                asyncio.get_running_loop().create_task(repeat.finished(store.redis, rkey, state["delivered"] or state["returned"], rowner))
            if rkey and state["delivered"] and not state["returned"]:     # task #875: a same-day replay of this answer is free for this member
                asyncio.get_running_loop().create_task(repeat.mark_paid(store.redis, rkey, ist_today()))
            if holds:
                asyncio.get_running_loop().create_task(close_holds())

    return StreamingResponse(guarded(), media_type="text/event-stream", headers={**STREAM_HEADERS})


MINE = {"kind": "mine", "id": "-"}


def used_up_note(ctx: Ctx, cap: int, kind: str, month) -> str:
    """The month's questions (or summaries) are used up: how many, and when they renew (task #771); a Combined member hears Gold's figure."""
    what = "AI summaries" if kind == "summary" else "FinLit AI questions"
    more = f" Gold includes {AI_QUESTIONS_BY_PLAN['gold']:,} a month." if ctx.plan == "silver" and kind == "question" else ""   # task #875: the enforced figure
    return f"You have used all {cap:,} {what} of your plan this month; they renew on {day_text(quota.next_month(month))}.{more}"


def ist_today():
    return datetime.now(quota.IST).date()


def _led_by(resp: Any, symbol: str, refusal_text: str, refusal_done: Dict[str, Any],
            settle: Optional[Callable[[bool], Awaitable[Dict[str, Any]]]] = None) -> Any:
    """The facts answer to an advice question, with the one not-advice line first (ask/nearest.with_not_advice), in its text and
    in every "replace" event (a fallback or a figure check rewrites the whole bubble: B7's review, point 1). When the facts could not be read (a
    have reply: FinLit holds no figure on it, or an error) the fixed refusal is given instead, as before this change, with the refusal's own
    done.check. `settle(refused)` gives back a question the inner answer took and returns the quota for the meta event.
    The answer is read whole before anything is sent: a no-model answer comes in one piece anyway; a written answer (the writer, W1) to an
    advice question is shown when complete, not streamed, which is accepted for this one path (B7's review, point 5). Any other response as
    it is."""
    if not isinstance(resp, StreamingResponse):
        return resp
    inner = resp.body_iterator

    async def led() -> AsyncIterator[bytes]:
        from .nearest import with_not_advice
        chunks: List[bytes] = []
        async for chunk in inner:
            chunks.append(chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode())
        events = events_in(b"".join(chunks))
        meta = next((d for e, d in events if e == "meta"), None) or {}
        done = next((d for e, d in events if e == "done"), {})
        refused = bool(done.get("fallback") == "have" or done.get("error") or not any(e == "text" for e, _ in events))
        status = (await settle(refused)) if settle else {}
        if refused:
            yield sse("meta", {**meta, **status, "cached": False})
            yield sse("text", {"text": refusal_text})
            yield sse("done", refusal_done)
            return
        whole = with_not_advice("".join(str(d.get("text") or "") for e, d in events if e == "text"), symbol)
        said = False
        for e, d in events:                       # the events in order, the text given once, where it first came
            if e == "meta":
                yield sse(e, {**d, **status})
            elif e == "text":
                if not said:
                    yield sse("text", {**d, "text": whole})
                    said = True
            elif e == "replace" and isinstance(d.get("text"), str):
                yield sse(e, {**d, "text": with_not_advice(d["text"], symbol)})
            elif e == "done":
                yield sse(e, {**d, "counted": False})
            else:
                yield sse(e, d)
    return StreamingResponse(led(), media_type="text/event-stream", headers={**STREAM_HEADERS})


def events_in(body: bytes) -> List[Tuple[str, Dict[str, Any]]]:
    """The server-sent events of a stream's body, as (event, data). Pure."""
    out: List[Tuple[str, Dict[str, Any]]] = []
    for block in body.decode("utf-8", "replace").split("\n\n"):
        head = dict(x.split(": ", 1) for x in block.split("\n") if ": " in x)
        if "event" in head and "data" in head:
            try:
                out.append((head["event"], json.loads(head["data"])))
            except ValueError:
                continue
    return out


async def count_delivered(store, ctx: Ctx, question: str, body: "AskIn", cap: int, month, kind: str = "question",
                          checking: bool = False) -> Tuple[Optional[int], bool]:
    """Task #875 (22 Dec 2026, the coordinator for the owner): one of the month's questions for an answer delivered now without the written-answer
    path: an answer card, FinLit's data answer, a quoted answer (OWN-AI's F5: call this at delivery) or a cache replay for a member who had not
    paid for it. Returns (used now, counted).
    Not counted: a test question, an AI summary, a plan with no allowance (cap 0: Free and the one-area plans keep these answers uncounted, task
    #621), a repeat (ask/repeat.py: the same request within a minute, or while it is still being answered), and the month used up: then
    (None, False), and the answer is still given with the renew note (used_up_note). Postgres down: owed in Redis, as the written answers are;
    both down: not counted (never a failed answer)."""
    if checking or kind != "question" or cap <= 0:
        return (await used_safe(store.pool, ctx.user_id, month, kind) if cap > 0 else 0), False
    k = repeat.key(ctx.user_id, question, body.symbol, body.history)
    free, owner = await repeat.claim(store.redis, k)
    try:
        if free:
            return await used_safe(store.pool, ctx.user_id, month, kind), False
        try:
            n = await quota.take(store.pool, ctx.user_id, cap, month, kind)
            if n is not None:
                n = min(cap, n + await quota.settle(store.pool, store.redis, ctx.user_id, month, cap, kind))
        except Exception:
            log.warning("ask: the allowance could not be taken for a delivered answer (Postgres); owed", exc_info=True)
            try:
                n = await quota.owe(store.redis, ctx.user_id, month, kind)
            except Exception:
                return 0, False
        if n is None:
            return None, False
        await repeat.mark_paid(store.redis, k, ist_today())
        return n, True
    finally:
        await repeat.finished(store.redis, k, True, owner)


async def used_safe(pool, user_id: str, month, kind: str) -> int:
    """Task #771: the month's count for the meta event; 0 when Postgres does not answer (a count shown is never worth a failed answer)."""
    try:
        return await quota.used(pool, user_id, month, kind)
    except Exception:
        log.warning("ask: the allowance could not be read (Postgres); shown as 0")
        return 0


def gateway_of(request: Request, st, ctx: Ctx) -> MemberGateway:
    return MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                         cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                         origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                         view_as=request.headers.get(VIEW_AS_HEADER))


DATA_NAMED_SECONDS = 3.0      # task #771: finding the companies a question names, for an answer without a model


def data_answer(request: Request, st, ctx: Ctx, body: "AskIn", question: str, kind: str, cap: int, n_used: int, month, reason: str, note: str,
                checking: bool = False, upgrade: bool = False, count: bool = False, whats_new: Optional[Dict[str, Any]] = None) -> StreamingResponse:
    """Task #771 (FinLit AI B7, ask/ladder.py rungs 3 and 4): an answer from FinLit's own data, without any model, for a member who cannot have a
    written answer now (no engine key, the Free plan, the month's questions used, both stores down). Read as the member (their plan, as on the
    website); `note` (why, and when the questions renew) comes first; not cached, not kept in the question memory.
    Counted (task #875, the coordinator for the owner, 22 Dec 2026) only with `count` (a plan with questions, answered without a key or in local
    mode) and only when it carries FinLit's figures (rung "data"): the links-only "what FinLit has" (rung "have") is never counted; a used-up month
    still gets the answer, with the renew note, uncounted.
    WRITER W1b: `whats_new` (whatsnew.lookup's plan, with companies) answers "anything new in my holdings?" from the member's own companies, worked
    out here without a model (whatsnew.build, whatsnew.answer), as the writer used to be told: account data stays home. It is kept in the
    question memory as before, so the next one starts from it."""
    store = request.app.state.store

    async def gen() -> AsyncIterator[bytes]:
        wn_figures: Dict[str, Any] = {}
        yield sse("meta", {**quota.status(cap, n_used, month), "cached": False, **({"subject": dict(MINE)} if whats_new else {})})
        yield sse("status", {"text": "Reading what is new in your companies" if whats_new else "Reading FinLit's data"})
        gw = gateway_of(request, st, ctx)
        try:
            back = None
            if whats_new:
                named = []
                wn_asked = whatsnew.reads(whats_new)
                got_wn = await within([tools.run(gw, n, a) for n, a in wn_asked], time.monotonic() + PREREAD_SECONDS)
                entries, wn_figures = whatsnew.build(whats_new, [(n, a, x) for (n, a), x in zip(wn_asked, got_wn)], plan_key(ctx))
                fb = {"rung": "data", "text": whatsnew.answer(entries), "tools": [n for n, _ in wn_asked], "pages": whatsnew.NOTHING_PAGES}
            elif kind == "summary":
                named = [body.symbol] if body.symbol else []
            else:
                # OWN-AI (M9/M10 C1 to C3; behind ASK_EXPLAIN): a follow-up with no subject of its own takes the member's last one, in brackets
                asked, back = await carried(request, gw, question, body) if kind == "question" else (question, None)
                try:
                    # every company named, up to the ladder's card reads (OWN-AI, #873 M6-04: 2 left the third of three out)
                    named = list(await asyncio.wait_for(companies.named_in(gw, asked, ladder.CARD_READS), DATA_NAMED_SECONDS))
                except Exception:
                    named = []
                if not named and body.symbol and not routing.off_company(question):
                    named = [body.symbol]
            phrase = clarify.unanchored(question, named, body.symbol) if kind == "question" and not body.history and not whats_new else None
            asked_on_page = None
            if phrase and await clarify.a_page_asks_it(store.pool, question):   # run 7 (COM-39): a page answers it as asked
                asked_on_page, phrase = phrase, None
            if whats_new:
                pass        # answered above, from the member's own companies
            elif back:      # two companies the member's last question named, and "its": asked back once, never guessed
                fb = {"rung": "clarify", "text": back, "pages": [], "tools": []}
            elif phrase:    # COM-31: "this stock" with no company named and no company's page: ask which, never guess (no model, not counted)
                fb = {"rung": "clarify", **clarify.which_one(phrase, question), "tools": []}
            else:
                fb = await ladder.no_model(gw, question if kind == "summary" else asked, named=named, intro=ladder.DATA_INTRO_NO_MODEL)
                if asked_on_page and fb.get("rung") == "have":     # run 8 (ESG-02): the page's FAQ did not answer here: which company, as before
                    fb = {"rung": "clarify", **clarify.which_one(asked_on_page, question), "tools": []}
                if kind == "question" and fb.get("rung") == "data" and fb.get("pieces") and not named:   # the general document (with_document):
                    # never for a question naming a company: that one is ANSWER-FORMAT's document, or the text (COM-01, COM-07)
                    request.state.general_reply = {"question": fb.get("asked_as") or asked, "pieces": fb["pieces"],   # asked-as: the row's
                                                   "followups": fb.get("followups") or []}                          # own question (#2900 A)
                elif kind == "question" and fb.get("rung") == "have" and not named and explain_on():     # the honest reply: its document
                    request.state.general_reply = {"question": asked, "honest": True, "links": list(fb.get("pages") or []),
                                                   "followups": list(fb.get("followups") or [])}   # the nearest held questions (point 2)
        finally:
            await gw.aclose()
        if fb["rung"] == "clarify":
            await served(store, "clarify", checking)          # a question back is no failed answer: never in ask:failed
        else:
            await ladder.count(store.redis, reason, fb["rung"], checking=checking)
            await ladder.count_topic(store.redis, fb, checking=checking)
            await served(store, "fallback", checking)
        counted, lead = False, note
        if count and fb["rung"] == "data":
            n, counted = await count_delivered(store, ctx, question, body, cap, month, kind, checking)
            if n is None:
                lead = used_up_note(ctx, cap, kind, month) + " This answer did not use one."
        # nothing waits between the count and the text: once counted, the next step hands the text out (delivered)
        yield sse("text", {"text": (lead + "\n\n" if lead else "") + fb["text"]})
        if whats_new and not checking:   # task #349 PR 5: the figures compared are kept, so the next "what's new" starts from them (as before W1b)
            memory.after_answer(store.pool, ctx, kind="question", question=question, result={"text": fb["text"], "stop": "end_turn"}, named=[],
                                page=None, kinds=[], messages=[], figures=wn_figures)
        yield sse("done", {"disclaimer": service.disclaimer_for("mine" if whats_new else "company" if named else "general"), "sources": sorted(set(fb["tools"])),
                           "pages": fb["pages"], "engine": "clarify" if fb["rung"] == "clarify" else ladder.engine_of(fb["rung"]),
                           "fallback": fb["rung"], "reason": reason, "counted": counted,
                           **shaped_done(fb),
                           # the Answer check reads the engine from done.check, as on every other path (the clarify rule needs it, #873)
                           **({"check": {"engine": "clarify" if fb["rung"] == "clarify" else ladder.engine_of(fb["rung"]), "model": None,
                                         "kind": None, "stop": "clarify" if fb["rung"] == "clarify" else "fallback", "usage": {},
                                         "fallback": fb["rung"], "reason": reason, **shaped_check(fb)}} if checking else {}),
                           **({"upgrade": True} if upgrade else {})})
    resp = StreamingResponse(gen(), media_type="text/event-stream", headers={**STREAM_HEADERS})
    resp.finlit_data = True                         # with_document: this reply may carry the general document, built from its own pieces
    return resp


def shaped_done(fb: Dict[str, Any]) -> Dict[str, Any]:
    """The explained shape's extras on a FinLit-data answer (ask/explain.py, ASK_EXPLAIN on): done.followups for the panel's chips (#2584) and
    done.parts for the panel and the graders, exactly as the card answers send them. Empty when the answer was not shaped. Pure: tested."""
    return {**({"followups": list(fb["followups"])} if fb.get("followups") else {}), **({"parts": fb["parts"]} if fb.get("parts") else {}),
            **({"level": fb["level"]} if fb.get("level") else {})}      # the company explainer's own level (a full answer, judged as one)


def shaped_check(fb: Dict[str, Any]) -> Dict[str, Any]:
    """done.check's copy of the follow-ups, which the graders' explains check reads (the shape library's followups_of). Pure: tested."""
    return {**({"followups": list(fb["followups"])} if fb.get("followups") else {}), **({"level": fb["level"]} if fb.get("level") else {})}


def answer_subject(kind: str, question: str, early: Optional[Dict[str, Any]], symbol: Optional[str], wn: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """Task #349 fix C: {kind, id} of what the answer is about, from what was already worked out (memory.topic_of over the companies named, the
    page's company when the question is about it, and routing.classify): company | economy | sector | market | fund | etf | mine | concept | general."""
    if kind == "summary":
        return {"kind": "company", "id": symbol or ""}
    if wn is not None:
        return dict(MINE)
    named, page = list((early or {}).get("named") or []), (early or {}).get("page")
    kinds = routing.classify(question, named_company=bool(named), on_company_page=bool(page))
    _, sk, sid, _ = memory.topic_of(question, named, page, None, kinds)
    return {"kind": sk, "id": sid}


async def since_lookup(request: Request, st, store, ctx: Ctx, body: AskIn, question: str) -> Optional[Dict[str, Any]]:
    """Task #349 PR 3: the earlier answer this question repeats, or None. Only for a member with a question kept between 1 hour and 30 days ago
    (one cheap read); then the subject (the companies named, the page's company) is worked out once, here, and reused for the answer. Every miss
    is counted (`ask:memory:miss:<day>`, by reason). Never fails an answer: any error means no since block."""
    try:
        if memory._viewing_as(ctx) or quota.allowance(ctx) <= 0:
            return None
        if body.history or body.fresh:
            await memory.count_since(store.redis, "followup" if body.history else "fresh")
            return None
        if not await memory.has_recent(store.pool, ctx.user_id):
            await memory.count_since(store.redis, "no_rows")
            return None
        gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                           cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                           origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                           view_as=request.headers.get(VIEW_AS_HEADER))
        try:
            named, page = await subject_of(gw, body, question, "question", time.monotonic() + PREREAD_SECONDS)
        finally:
            await gw.aclose()
        kinds = routing.classify(question, named_company=bool(named), on_company_page=bool(page))
        topic = memory.topic_of(question, named, page, None, kinds)
        out: Dict[str, Any] = {"named": named, "page": page, "topic": topic, "prev": None}
        why = memory.since_miss_reason("question", body.history, body.fresh, topic)
        if why is None:
            out["prev"], why = await memory.match(store.pool, ctx.user_id, topic, question)
        await memory.count_since(store.redis, why, hit=out["prev"] is not None)
        return out
    except Exception:
        log.warning("ask: the earlier answer could not be looked for", exc_info=True)
        return None


async def swot_lookup(app, ctx: Ctx, question: str, history: List[Any]) -> Optional[Dict[str, Any]]:
    """Task #551: the portfolio summary answer for a SWOT question (or the polite decline of an advice question after it); None otherwise, for an
    administrator's "view as" preview, or when it could not be read (then the question is answered as before)."""
    from ..swot import ask as swot_ask
    if not (swot_ask.asks_swot(question) or swot_ask.asks_advice_after(question, history)) or memory._viewing_as(ctx):
        return None
    try:
        return await swot_ask.lookup(app, ctx, question, history)
    except Exception:
        log.warning("ask: the portfolio summary could not be read", exc_info=True)
        return None


async def local_summary(request: Request, st, store, ctx: Ctx, symbol: str, cap: int, month) -> Optional[StreamingResponse]:
    """The FinLit Prism summary without a model (plan F3): the card read as this member, the stance by rules (prism_local.summary). None when the
    card could not be read or gives no summary (the caller then answers from FinLit's own data, task #771)."""
    from . import prism_local
    gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                       cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                       origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                       view_as=request.headers.get(VIEW_AS_HEADER))
    try:
        card = await asyncio.wait_for(tools._prism(gw, symbol), 15)
    except Exception:
        card = None
    text = prism_local.summary(card)
    if not text:
        return None
    n = await quota.used(store.pool, ctx.user_id, month, "summary")
    await served(store, "computed", False)

    async def out() -> AsyncIterator[bytes]:
        yield sse("meta", {**quota.status(cap, n, month), "cached": False, "subject": {"kind": "company", "id": symbol}})
        yield sse("text", {"text": text})
        yield sse("done", {"disclaimer": service.disclaimer_for("company"), "sources": ["get_finlit_prism"], "pages": [{"to": f"/prism/{symbol}", "label": f"FinLit Prism report: {symbol}"}],
                           "engine": prism_local.ENGINE, "label": prism_local.LABEL, "counted": False})
    return StreamingResponse(out(), media_type="text/event-stream", headers={**STREAM_HEADERS})


async def carried(request: Request, gw: Any, question: str, body: "AskIn") -> Tuple[str, Optional[str]]:
    """carryover.carry_in for this request, resolved once: the card lookup and the no-model answers reuse the same result."""
    hit = getattr(request.state, "ownai_carried", None)
    if hit is not None and hit[0] == question:
        return hit[1]
    got = await carryover.carry_in(gw, question, body.history)
    request.state.ownai_carried = (question, got)
    return got


async def card_lookup(request: Request, st, store, ctx: Ctx, body: AskIn, question: str) -> Optional[Dict[str, Any]]:
    """Task #767: the answer card for this question (ask/cards.py), read as this member (their plan's Learn tier and their view of the company
    routes), within cards.LOOKUP_SECONDS; None means the written answer runs as before. Never breaks an answer."""
    if not cards.enabled():
        return None
    from ..learn.access import doc_plan
    from ..learn.search import access_levels
    gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                       cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                       origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                       view_as=request.headers.get(VIEW_AS_HEADER))
    try:
        from ..sector_api import opens_sectors      # B3 (23 Dec 2026): the breadth card behind Sector Pulse's plan gate, not the old page's switch
        return await asyncio.wait_for(cards.card_for(store, gw, question, access_levels(doc_plan(ctx)), body.symbol, sector_ok=opens_sectors(ctx)),
                                      cards.LOOKUP_SECONDS)
    except asyncio.TimeoutError:
        log.info("ask: no answer card within %ss; the written answer runs", cards.LOOKUP_SECONDS)
    except Exception:
        log.warning("ask: the answer card failed; the written answer runs", exc_info=True)
    return None


async def whatsnew_lookup(store, ctx: Ctx, question: str) -> Optional[Dict[str, Any]]:
    """Task #349 PR 5: for "anything new in my holdings?" from a Silver or Gold member, {companies: [...]} (whatsnew.lookup; empty when they keep
    no company); None for any other question, an administrator's "view as" preview, or when it could not be read (then answered as before)."""
    if not memory.asks_whatsnew(question) or memory._viewing_as(ctx) or quota.allowance(ctx) <= 0:
        return None
    try:
        return await whatsnew.lookup(store.pool, ctx.user_id, redis=store.redis)
    except Exception:
        log.warning("ask: the member's companies could not be read for what is new", exc_info=True)
        return None


async def relation_lookup(request: Request, st, store, ctx: Ctx, body: AskIn, question: str, early: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Task #349 PR 4: {"named", "page", "rel"} for a member who keeps shares, funds, ETFs, watchlists or alerts, else None. `rel` is mine.relation
    for the companies the question is about (the page's company when it is the subject, then the companies named), {} when none is linked. The
    subject is the one since_lookup worked out when it did; otherwise it is worked out here, once, and reused for the answer. Never fails an answer."""
    try:
        if memory._viewing_as(ctx) or quota.allowance(ctx) <= 0:
            return None
        if not await mine.linked_any(store.pool, ctx.user_id):
            return None
        if early is not None:
            named, page = early["named"], early["page"]
        else:
            gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                               cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                               origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                               view_as=request.headers.get(VIEW_AS_HEADER))
            try:
                named, page = await subject_of(gw, body, question, "question", time.monotonic() + PREREAD_SECONDS)
            finally:
                await gw.aclose()
        want = (([page] if page else []) + list(named))[:2]
        rel = await mine.relation(store.pool, ctx.user_id, want, redis=store.redis) if want else {}
        return {"named": named, "page": page, "rel": rel}
    except Exception:
        log.warning("ask: the member's holdings could not be read", exc_info=True)
        return None


async def _give_back(store, user_id: str, month, kind: str, owed: bool = False) -> None:
    try:
        if owed:                 # task #771: taken while Postgres was down: taken back off what is owed
            await quota.unowe(store.redis, user_id, month, kind)
        else:
            await quota.give_back(store.pool, user_id, month, kind)
    except Exception:
        log.exception("ask: could not give the summary back")


async def give_back_safe(store, user_id: str, month, kind: str, owed: bool = False) -> None:
    """Task #771: a question answered without a model (the ladder's rungs 3 and 4) does not use one of the month's."""
    await _give_back(store, user_id, month, kind, owed)


async def world_desk_open(request: Request) -> bool:
    """Global Desk Part 20: whether the desk is open to this caller (the world_desk switch on, or an administrator); False on any fault."""
    try:
        from ..world.api import desk_for
        return await desk_for(request) is not None
    except Exception:
        return False


def any_key(st) -> bool:
    """FinLit AI writes answers when any engine has its key (Claude, ChatGPT or Perplexity; ask/engine.py)."""
    return any(engines.keys(st).values())


def _page_of(name: str, args: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """The FinLit page of one read (the first "Read on FinLit" link it gives), for a figure found in it."""
    got = pages.page_links([(name, args or {})])
    return got[0] if got else None


async def figure_check(store, result: Dict[str, Any], done_: Dict[str, Any], checking: bool) -> Optional[Dict[str, Any]]:
    """Task #762 (FinLit AI B4, ask/figcheck.py): the answer's figures against the tool results it read (the cards read first and every tool round).
    With the switch "ask_figure_check_hold" on, the points whose figure was not found are left out (result["text"] changes; "replaced" says so).
    Counted for the scorecard unless it is a test question. Never breaks an answer. When the check cannot be done: with the switch off, None (as
    before); with it on (or unreadable), fail closed: the answer ends with figcheck.NOT_CHECKED, so unchecked figures never read as checked."""
    if not result.get("text") or result.get("stop") in ("withdrawn", "withheld", "refusal"):
        return None
    try:
        reads = memory.tool_results_of(done_.get("messages") or [], done_.get("cards") or [])
        model_gaps = figcheck.basis_gaps(result["text"])   # measured on the model's own words, before any mend: noBasis counts the model
        slipped, slips = figcheck.scale_slips(result["text"], reads)         # task #867: one amount at two scales ("₹19.5 billion", "₹195.1 billion")
        if slips:
            log.warning("ask: %d money figure(s) at the wrong scale mended: %s", len(slips), "; ".join(f"{x['was']} -> {x['now']}" for x in slips[:4]))
            result["text"] = slipped
        based, labelled = figcheck.profit_basis(result["text"], reads)        # task #867: every profit figure names its basis when the reads give it
        if labelled:
            result["text"] = based
        fc = figcheck.check(result["text"], reads, link_of=_page_of)
        if slips or labelled:
            fc = {**fc, "replaced": True, "slips": len(slips), "labelled": labelled}
        cut = 0
        held = None
        # task #961, fix 2: an answer that read a company's documents shows no figure without a source, whatever the switch says; a figure worked
        # out from two sourced figures of the same line (a growth rate, a difference) has its source beside it and stays
        from_docs = any(n in figcheck.DOC_READS for n, _, _ in reads)
        if from_docs:
            fc = {**fc, "lines": figcheck.unsourced_lines(result["text"], reads)}
        if fc["lines"] and not checking and (from_docs or await figcheck.hold_on(store.pool)):
            held = None if from_docs else True
            text, cut = figcheck.cut(result["text"], fc)
            if cut:
                result["text"] = text
                fc = {**figcheck.check(text, reads, link_of=_page_of), "replaced": True, "cut": cut}
        # the upgrade plan's "0 mixed-basis figures": every profit / EPS figure names its basis, every P/E its period. Counted on the model's own
        # words (model_gaps); then mended: profit_basis labels inline above, and with the switch on, one line says the basis for what is still
        # open (an EPS line, a figure found in no read) when all FinLit read was one basis (figcheck.basis_gaps, say_basis)
        n_gaps = len(model_gaps["profit"]) + len(model_gaps["pe"])
        if n_gaps:
            fc = {**fc, "noBasis": n_gaps}
        gaps = figcheck.basis_gaps(result["text"])
        switch_on = False
        if gaps["profit"] and not checking:
            switch_on = held if held is not None else await figcheck.hold_on(store.pool)
        # task #867 5(c): one place decides the basis line; with both bases read, the other basis's figure for the same period (always on)
        text, said = figcheck.basis_line(result["text"], gaps, reads, switch_on)
        if said:
            result["text"] = text
            fc = {**fc, "replaced": True, **({"basisSaid": True} if said == "one" else {"bothBases": True})}
        if not checking:
            await figcheck.count(store.redis, fc, cut, service.IST)
        return fc
    except Exception:
        log.warning("ask: the figure check could not be done", exc_info=True)
        if checking or not await figcheck.hold_on(store.pool):
            return None
        if figcheck.NOT_CHECKED not in result["text"]:
            result["text"] = result["text"].rstrip() + "\n\n" + figcheck.NOT_CHECKED
        return {"replaced": True, "unchecked": True}


async def served(store, path: str, checking: bool = False, **counts: int) -> None:
    """Task #761 (the FinLit AI scorecard): one count a day (India time) of how each answer was served: written fresh by a model ("fresh"), repeated
    from the cache ("cached"), worked out from FinLit's own data ("computed"), the guard's reply ("guard") or the advice reply ("refusal"); for
    fresh answers also the lines with a figure ("figures") and those carrying a source mark ("cited"). Test questions are not counted. Kept 120
    days in ask:served:<day>; never breaks an answer."""
    if checking:
        return
    try:
        k = f"ask:served:{datetime.now(service.IST).date().isoformat()}"
        async with store.redis.pipeline(transaction=False) as p:
            p.hincrby(k, path, 1)
            for f, v in counts.items():
                if v:
                    p.hincrby(k, f, int(v))
            p.expire(k, 120 * 86400)
            await p.execute()
    except Exception:   # nosec B110 - a counter must never break an answer
        pass


async def record(store, result: Dict[str, Any], ctx: Any = None, kind: str = "question", qtypes: Optional[List[str]] = None,
                 seconds: Optional[float] = None, first_seconds: Optional[float] = None) -> None:
    """Daily totals for the Console (questions, tokens, dollars): the cost of FinLit AI can be watched without the providers' dashboards. Kept in
    all and per engine (ask:usage:<day>:claude / :openai / :perplexity, with the model that answered; spent_micro is the day's cost in millionths
    of a dollar, which the daily budgets read), and one row per answer in ask_cost_log (Console > FinLit AI > Cost)."""
    # the daily cap (the coordinator, 26 Dec 2026): the durable row first, then the Redis counter, so a Redis restart between the two makes a
    # restore from ask_cost_log (engines.seed) count this answer twice at most, never miss it
    if ctx is not None and getattr(store, "pool", None) is not None:
        await engines.log_cost(store.pool, result, str(ctx.user_id) if getattr(ctx, "user_id", None) else None, getattr(ctx, "plan", None), kind,
                               qtypes, seconds, first_seconds)
    try:
        day = datetime.now(service.IST).date().isoformat()
        u = result["usage"]
        eng = result.get("engine") or "claude"
        spent = int(round(engines.cost(str(result.get("model") or ""), u) * 1e6))
        async with store.redis.pipeline(transaction=False) as p:
            for k in (f"ask:usage:{day}", f"ask:usage:{day}:{eng}"):
                p.hincrby(k, "questions", 1)
                for f in ("input", "output", "cache_read", "cache_write", "web_searches", "cost_micro"):
                    p.hincrby(k, f, int(u.get(f, 0)))
                p.hincrby(k, "spent_micro", spent)
                p.expire(k, 120 * 86400)
            if result.get("model"):
                p.hincrby(f"ask:usage:{day}:{eng}", f"model:{result['model']}", 1)
            if result.get("fellBack"):
                p.hincrby(f"ask:usage:{day}:{eng}", "fell_back", 1)
            await p.execute()
        counted = True
    except Exception:   # nosec B110 - a counter must never break an answer
        counted = False
    if not counted:
        # the daily cap (26 Dec 2026): the day's spend in Redis missed this answer, so its marks go and the next check restores the spend from
        # ask_cost_log (engines.seed); if Redis cannot even do this, the next check cannot read it either and nothing outside starts
        try:
            for k in (f"ask:usage:{day}:{e}" for e in engines.ENGINES):
                await store.redis.hdel(k, engines.SEED_FIELD)
        except Exception:   # nosec B110 - see above
            log.warning("ask: today's spend could not be marked for a restore after a failed counter write")



# ------------------------------------------------------------------------------------------------ task #781 (D18): the member's facts from the chat
async def facts_reply(request: Request, store, ctx: Ctx, ask_: Dict[str, str], cap: int, month) -> StreamingResponse:
    """Keeps, deletes or lists the member's facts and says so in plain words, with the way to see and edit them (Account > FinLit AI)."""
    await limit(request, "ask:min", f"u:{ctx.user_id}", 6, 60)
    pool, op = store.pool, ask_["op"]
    page = [{"to": "/account/ai", "label": "See and edit what FinLit AI keeps"}]
    remember_on = await memory.remembers(pool, ctx.user_id)
    if op == "remember" and not remember_on:
        text = ("Remembering is switched off, so this was not kept. Switch \"Remember my FinLit AI questions\" on in Account > FinLit AI to let "
                "FinLit AI keep facts you give it.")
    elif op == "remember":
        try:
            f = await member_facts.add(pool, ctx.user_id, ask_["fact"], None, "chat")
            text = (f"Kept: \u201c{f['text']}\u201d ({f['label'].lower()}). FinLit AI uses it in your own answers where it helps describe, never to "
                    "advise. You can see, edit or delete it any time.")
        except member_facts.Full:
            text = f"FinLit AI already keeps {member_facts.MAX_FACTS} facts about you, the most it keeps. Delete one in Account, then ask again."
    elif op == "forget_all":
        n = await member_facts.clear(pool, ctx.user_id)
        text = "Deleted every fact FinLit AI kept about you." if n else "FinLit AI keeps no facts about you."
    elif op == "forget":
        gone = await member_facts.forget(pool, ctx.user_id, ask_["fact"])
        text = ("Deleted: " + "; ".join(f"\u201c{g}\u201d" for g in gone) + ".") if gone else \
            f"FinLit AI keeps no fact with \u201c{ask_['fact'][:80]}\u201d. Your kept facts are listed in Account > FinLit AI."
    else:
        kept = await member_facts.list(pool, ctx.user_id)
        text = ("FinLit AI keeps these facts you gave it:\n" + "\n".join(f"- {f['text']} ({f['label'].lower()})" for f in kept)
                + ("" if remember_on else "\n\nRemembering is switched off, so they are not used in answers now.")) if kept else \
            ("FinLit AI keeps no facts about you. Say \u201cremember that ...\u201d to keep one (your goal, how long you invest for, what you "
             "avoid), or add it in Account > FinLit AI. Your past questions are in Chat History.")
    n = await quota.used(pool, ctx.user_id, month, "question")
    await served(store, "facts")

    async def stream() -> AsyncIterator[bytes]:
        yield sse("meta", {**quota.status(cap, n, month), "cached": False, "subject": dict(MINE)})
        yield sse("text", {"text": text})
        yield sse("done", {"disclaimer": service.disclaimer_for("mine"), "sources": [], "pages": page, "engine": "facts", "counted": False})
    return StreamingResponse(stream(), media_type="text/event-stream", headers={**STREAM_HEADERS})


# ------------------------------------------------------------------------------------------------ task #775 (D16): actions and asking back
CLARIFY_SECONDS = 1.5    # asking back is a help, never a wait: past this the question is answered as before


def _gateway(request: Request, st, ctx: Ctx) -> MemberGateway:
    return MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                         cookie=request.cookies.get(cookie_name(st), ""), csrf=ctx.csrf or "",
                         origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                         view_as=request.headers.get(VIEW_AS_HEADER))


async def chat_action_or_clarify(request: Request, st, store, ctx: Ctx, body: "AskIn", question: str, cap: int, month) -> Optional[StreamingResponse]:
    """An action proposal or a clarifying question, streamed like an answer (meta, text, action | clarify, done), or None: the question is answered
    exactly as before. Nothing here is counted, cached or kept in the question memory, and no model runs."""
    intent = actions.detect(question)
    asking_back = intent is None and cap > 0 and not body.history and not body.clarified
    if intent is None and not asking_back:
        return None
    gw = _gateway(request, st, ctx)
    try:
        if intent is not None:
            await limit(request, "ask:min", f"u:{ctx.user_id}", 6, 60)
            got = await asyncio.wait_for(actions.propose(intent, gw=gw, pool=store.pool, ctx=ctx, question=question, page_symbol=body.symbol), 12.0)
            path = "action"
        else:
            today = datetime.now(service.IST).date()
            if not clarify.worth_a_look(question, today):
                return None
            c = await asyncio.wait_for(clarify.ask_back(gw, store.pool, question, body.symbol, today), CLARIFY_SECONDS)
            if c is None:
                return None
            await limit(request, "ask:min", f"u:{ctx.user_id}", 6, 60)
            got = actions.reply(c.get("text") or c["question"], clarify=c)
            path = "clarify"
    except asyncio.TimeoutError:
        if intent is None:
            return None                       # asking back is a help, never a wait: the question is answered as before
        got = actions.reply("FinLit AI could not get this ready just now. You can do it on the page itself, or ask again in a moment.",
                            pages=[{"to": "/watchlist" if intent.kind.startswith("watch") else "/alerts" if intent.kind == "alert_set" else "/screener",
                                    "label": "Open the page"}])
        path = "action"
    finally:
        await gw.aclose()
    n = await quota.used(store.pool, ctx.user_id, month, "question") if cap > 0 else 0
    await served(store, path)
    subject = {"kind": "company", "id": got["symbol"]} if got.get("symbol") else None

    async def stream() -> AsyncIterator[bytes]:
        yield sse("meta", {**quota.status(cap, n, month), "cached": False, **({"subject": subject} if subject else {})})
        yield sse("text", {"text": got["text"]})
        if got.get("action"):
            yield sse("action", got["action"])
        if got.get("clarify"):
            yield sse("clarify", got["clarify"])
        yield sse("done", {"disclaimer": service.disclaimer_for((subject or {}).get("kind")), "sources": [], "pages": got.get("pages") or [],
                           "engine": path, "counted": False})
    return StreamingResponse(stream(), media_type="text/event-stream", headers={**STREAM_HEADERS})


class ActionOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["done", "cancelled", "failed", "undone"]
    code: Optional[str] = Field(default=None, max_length=40, pattern=r"^[a-z_]{1,40}$")


@router.post("/actions/{aid}")
async def action_outcome(request: Request, aid: str, body: ActionOutcome, ctx: Ctx = Depends(secure_ctx)):
    """Task #775: what the member did with a proposed action (pressed it and the site's route took it, cancelled it, the route refused it, undid
    it). Only the member's own proposals; the action itself was done by the site's own route."""
    if not re.fullmatch(r"[0-9a-f]{32}", aid):
        raise fail(404, "not_found")
    await limit(request, "ask:act", f"u:{ctx.user_id}", 60, 60)
    if not await actions.outcome(request.app.state.store.pool, ctx.user_id, aid, body.outcome, body.code):
        raise fail(404, "not_found")
    return JSONResponse({"status": "kept"}, headers=NO_STORE)


@router.get("/actions/summary")
async def actions_summary(request: Request, days: int = 30, ctx: Ctx = Depends(admin_ctx)) -> JSONResponse:
    """Task #775: actions from chat over the last `days`, by kind and outcome (no member, no question)."""
    days = max(1, min(int(days), 180))
    return JSONResponse(await actions.summary(request.app.state.store.pool, days), headers=NO_STORE)
