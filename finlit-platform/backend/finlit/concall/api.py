"""/api/concalls: the Concall Monitor page (task #278).

GET  /api/concalls                 the calls, newest first ("latest") or the scheduled ones soonest first ("upcoming"); scope all / portfolio / watchlist;
                                   search by company name or symbol. Open to everyone (the filings are public); Portfolio and Watchlist need a sign-in.
GET  /api/concalls/transcript      the full text of a call's transcript, page by page (kept by the job, else read once from the exchange).
GET  /api/concalls/file            the PDF of a call's presentation or transcript, served from this site so the page can show it in place (the exchange's
                                   archive refuses to be shown inside another site). Only files listed on the page.
POST /api/concalls/summary         the AI summary of a call, written once from its transcript (or its presentation) and kept: the first member to ask for
                                   it uses one of the plan's AI summaries (Silver and Gold, counted with the FinLit Prism summaries); after that it opens free.
                                   Task #432: headings the model chooses, points with page references (checked); one kept in the old short form is written
                                   again once in the new form without using anyone's summaries.
GET  /api/concalls/company/{symbol}  task #882: one company's calls (the same cards), each with its stored AI summary where one is kept and the
                                   member's plan opens AI summaries. Reads only: it never writes a summary and never uses one of anyone's summaries.
                                   FinLit AI's get_earnings_calls tool reads it as the member.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import base64
import hashlib
import json
import logging
import re
import secrets
import time
from typing import Any, Dict, List, Optional, Sequence

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, fail, ip_of, limit, secure_ctx
from ..auth.service import Ctx, current
from . import service
from ..report_format import day_text   # task #542: the house date, "4 Dec 2026"

log = logging.getLogger("finlit.concall.api")
router = APIRouter(prefix="/api/concalls")
CACHE_KEY = "concall:cards:v2"     # v2 (task #938): each card says whether it is its quarter's results call
CACHE_SECONDS = 300
PAGE_MAX = 60
DISCLAIMER = "Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice."
SUMMARY_CHARS = 60000


# Task #466: Cloudflare, in front of this server, puts its own page in place of any 502 or 504 the server sends ("The origin web server returned an
# invalid or incomplete response to Cloudflare..."), so a member never read the reason below and the Concall Monitor showed Cloudflare's words. A
# failure of the moment (the exchange did not give the file, the summary could not be written) is answered 503 with Retry-After, which reaches the page.
AGAIN = 503
RETRY_AFTER = "120"


def _again(code: str, detail: str) -> Exception:
    e = fail(AGAIN, code, detail)
    e.headers = {**NO_STORE, "Retry-After": RETRY_AFTER}
    return e


def _json(body: Any, status: int = 200, headers: Optional[Dict[str, str]] = None) -> Response:
    return Response(content=json.dumps(body, separators=(",", ":"), default=str), status_code=status, media_type="application/json",
                    headers=headers or {**NO_STORE, "Vary": "Cookie"})


async def _cards(request: Request) -> Dict[str, Any]:
    store = request.app.state.store
    try:
        hit = await store.redis.get(CACHE_KEY)
        if hit:
            return json.loads(hit)
    except Exception:
        hit = None
    async with store.pool.acquire() as conn:
        stats: Dict[str, Any] = {}
        cards, last = await service.calls(conn, stats=stats)
    body = {"cards": cards, "readAt": last, "resultsCalls": stats}
    try:
        await store.redis.set(CACHE_KEY, json.dumps(body, default=str), ex=CACHE_SECONDS)
    except Exception:
        pass
    return body


async def _member_lists(request: Request, ctx: Ctx) -> Dict[str, List[str]]:
    """The member's equity portfolio and watchlist companies: {"portfolio": [...], "watchlist": [...]}."""
    from ..filingalerts import lists_of
    async with request.app.state.store.pool.acquire() as conn:
        st = await conn.fetchrow("SELECT watchlist, portfolio FROM user_state WHERE user_id = $1", ctx.user_id)
    lists = lists_of(st["watchlist"] if st else None, st["portfolio"] if st else None)
    pick = lambda ref: next((x["symbols"] for x in lists if x["ref"] == ref), [])  # noqa: E731
    return {"portfolio": pick("equity"), "watchlist": pick("watch")}


def _match(card: Dict[str, Any], q: str) -> bool:
    words = [w for w in re.split(r"\s+", q.lower().strip()) if w]
    hay = f"{card['symbol']} {card['name']}".lower()
    return all(w in hay for w in words)


# Task #306: the toolbar's Has, Quarter and Type filters work over every call (not only the ones loaded), and each dropdown's counts are worked out
# with the other filters applied. "listen" means a recording link or file the company filed; "summary" means a transcript or presentation to write from.
HAS = ("listen", "transcript", "ppt", "summary")
NO_QUARTER = "none"


def has_it(card: Dict[str, Any], h: str) -> bool:
    if h == "listen":
        return not card["listen"].get("why")
    if h == "summary":
        return bool(card["summary"].get("link"))
    return bool(card[h].get("doc"))


def passes(card: Dict[str, Any], *, has: Sequence[str] = (), quarter: str = "", kind: str = "", syms: Optional[set] = None) -> bool:
    if syms is not None and card["symbol"] not in syms:
        return False
    if quarter and (card.get("quarter") or NO_QUARTER) != quarter:
        return False
    if kind and card.get("kind") != kind:
        return False
    return all(has_it(card, h) for h in has)


def _quarter_order(q: str) -> tuple:
    """The newest quarter first ("Q2 FY27", "Q1 FY27", "Q4 FY26" ...), "Not stated in the filing" last."""
    m = re.fullmatch(r"Q([1-4]) FY(\d{2})", q or "")
    return (1, 0, 0, q) if not m else (0, -int(m.group(2)), -int(m.group(1)), q)


def facets(cards: List[Dict[str, Any]], *, has: Sequence[str], quarter: str, kind: str, syms: Optional[set], lists: Optional[Dict[str, set]]) -> Dict[str, Any]:
    """Counts for every dropdown, each with the other filters applied (the dropdown's own filter left out)."""
    f = dict(has=has, quarter=quarter, kind=kind, syms=syms)
    def n(**patch) -> int:
        g = {**f, **patch}
        return sum(1 for c in cards if passes(c, **g))
    quarters = sorted({c.get("quarter") or NO_QUARTER for c in cards}, key=_quarter_order)
    kinds = sorted({c.get("kind") for c in cards if c.get("kind")})
    return {
        "scope": {"all": n(syms=None), "portfolio": n(syms=lists["portfolio"]) if lists else None, "watchlist": n(syms=lists["watchlist"]) if lists else None},
        "has": {h: n(has=sorted(set(has) | {h})) for h in HAS},
        "quarter": [{"v": q, "n": n(quarter=q)} for q in quarters],
        "kind": [{"v": k, "n": n(kind=k)} for k in kinds],
    }


def sort_cards(cards: List[Dict[str, Any]], tab: str, sort: str) -> List[Dict[str, Any]]:
    if sort == "az":
        return sorted(cards, key=lambda c: (c["name"].lower(), c["sortKey"]))
    soonest = sorted(cards, key=lambda c: c["sortKey"])                         # upcoming: soonest first; latest: oldest first
    newest = list(reversed(soonest))
    if tab == "upcoming":
        return newest if sort == "old" else soonest                            # on Upcoming "newest first" means the soonest call first
    return soonest if sort == "old" else newest


@router.get("")
async def list_calls(request: Request, scope: str = Query("all", pattern="^(all|portfolio|watchlist)$"), tab: str = Query("latest", pattern="^(latest|upcoming)$"),
                     q: str = Query("", max_length=60), offset: int = Query(0, ge=0, le=5000), limit_: int = Query(30, ge=1, le=PAGE_MAX, alias="limit"),
                     has: str = Query("", max_length=60, pattern=r"^[a-z,]*$"), quarter: str = Query("", max_length=20), kind: str = Query("", max_length=30),
                     sort: str = Query("new", pattern="^(new|old|az)$")):
    ctx = await current(request)
    data = await _cards(request)
    cards: List[Dict[str, Any]] = data["cards"]
    want = [h for h in dict.fromkeys(x.strip() for x in has.split(",")) if h in HAS]
    lists: Optional[Dict[str, set]] = None
    if ctx.authed:
        lists = {k: set(v) for k, v in (await _member_lists(request, ctx)).items()}
    scope_note = None
    if scope != "all":
        if not ctx.authed:
            return _json({"items": [], "total": 0, "counts": {"latest": 0, "upcoming": 0}, "scope": scope, "signIn": True, "readAt": data["readAt"],
                          "source": service.SOURCE, "disclaimer": DISCLAIMER, "facets": None, "have": None, "days": {},
                          "scopeNote": f"Sign in to see the calls of the companies in your {'equity portfolio' if scope == 'portfolio' else 'watchlists'}."})
        if not lists[scope]:
            scope_note = ("Your equity portfolio has no companies yet: add them on the Portfolio page." if scope == "portfolio"
                          else "Your watchlists have no companies yet: add them on the Watchlists page.")
    if q.strip():
        cards = [c for c in cards if _match(c, q)]
    syms = lists[scope] if (scope != "all" and lists) else None
    scoped = [c for c in cards if syms is None or c["symbol"] in syms]
    latest = [c for c in scoped if not c["upcoming"]]
    upcoming = [c for c in scoped if c["upcoming"]]
    in_tab = [c for c in cards if bool(c["upcoming"]) == (tab == "upcoming")]          # the tab's calls before the Companies / Has / Quarter / Type filters
    pick = sort_cards([c for c in in_tab if passes(c, has=want, quarter=quarter, kind=kind, syms=syms)], tab, sort)

    def tag(c: Dict[str, Any]) -> Optional[str]:
        if not lists:
            return None
        return "portfolio" if c["symbol"] in lists["portfolio"] else "watchlist" if c["symbol"] in lists["watchlist"] else None

    items = [{**{k: v for k, v in c.items() if k != "sortKey"}, "mine": tag(c)} for c in pick[offset:offset + limit_]]
    days: Dict[str, int] = {}
    for c in pick:
        days[c.get("date") or ""] = days.get(c.get("date") or "", 0) + 1
    have = {h: sum(1 for c in pick if has_it(c, h)) for h in HAS}
    return _json({"items": items, "total": len(pick), "offset": offset, "counts": {"latest": len(latest), "upcoming": len(upcoming)}, "scope": scope, "tab": tab,
                  "readAt": data["readAt"], "source": service.SOURCE, "disclaimer": DISCLAIMER, "scopeNote": scope_note, "signIn": False,
                  "facets": facets(in_tab, has=want, quarter=quarter, kind=kind, syms=syms, lists=lists), "have": have, "days": days,
                  "filters": {"has": want, "quarter": quarter, "kind": kind, "sort": sort}, "resultsCalls": data.get("resultsCalls")})


async def _doc_row(request: Request, link: str, kinds: tuple) -> Dict[str, Any]:
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT link, symbol, kind, title, filed, pages FROM concall_docs WHERE link = $1", link)
    if r is None or r["kind"] not in kinds:
        raise fail(404, "not_found", "This file is not one of the call filings on the Concall Monitor.")
    return dict(r)


@router.get("/transcript")
async def transcript(request: Request, link: str = Query(..., max_length=600)):
    from ..ask import docstore
    from ..ask.pages import _read_pages, DamagedFile, ToolError
    row = await _doc_row(request, link, ("transcript",))
    store = request.app.state.store
    pages = await docstore.get_pages(store, link)
    if not pages:
        await limit(request, "concall:read", f"ip:{ip_of(request)}", 12, 600)
        try:
            pages, _ = await _read_pages(store, {"link": link, "title": row["title"], "date": row["filed"]}, row["symbol"], "Call transcript")
        except (DamagedFile, ToolError, TimeoutError) as e:
            return _json({"symbol": row["symbol"], "link": link, "filed": row["filed"].isoformat(), "pages": [],
                          "why": f"The exchange did not give the transcript just now ({str(e)[:120] or 'no answer'}). Open the original PDF instead."})
    if not any(p.strip() for p in pages or []):
        return _json({"symbol": row["symbol"], "link": link, "filed": row["filed"].isoformat(), "pages": [],
                      "why": "The transcript is a scanned file with no text to show; open the original PDF."})
    return _json({"symbol": row["symbol"], "link": link, "title": row["title"], "filed": row["filed"].isoformat(), "pages": [p.strip() for p in pages],
                  "source": "The transcript the company filed with NSE"})


# The frame page's one style, allowed by its hash in the page's Content-Security-Policy (no other style or script can run there).
FRAME_STYLE = "body{margin:20px;font:15px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif}a{color:inherit;text-underline-offset:2px}"
FRAME_CSP = ("default-src 'none'; style-src 'sha256-" + base64.b64encode(hashlib.sha256(FRAME_STYLE.encode()).digest()).decode()
             + "'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")


def _not_given_page(link: str, why: str) -> str:
    """The page the presentation's frame shows when the exchange did not give the file: the reason and the exchange's own link (opens in a new tab)."""
    from html import escape
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"color-scheme\" content=\"light dark\">"
            f"<title>File not available just now</title><style>{FRAME_STYLE}</style></head><body><p>The exchange did not give this file to FinLit just now"
            f"{' (' + escape(why[:160]) + ')' if why else ''}. Try again in a few minutes, or "
            f"<a href=\"{escape(link, quote=True)}\" target=\"_blank\" rel=\"noopener noreferrer\">open it from the exchange</a>.</p></body></html>")


def _plain_reason(e: Exception) -> str:
    """FinLit's own words for why the exchange did not give a file. The fetcher's message (a status line, a host, a robots.txt path, a network
    error's class name) stays in the server log only: the reader sees one of these fixed sentences, never text that came from the exception."""
    from ..earnings.transcripts import Blocked
    if isinstance(e, Blocked):
        return "the exchange's site turned the request away"
    msg = str(e)
    if msg == "HTTP 404":
        return "the exchange's site says the file is not there"
    if msg.startswith("HTTP "):
        return "the exchange's site answered with an error"
    if msg == "not a PDF":
        return "the exchange's site sent a page instead of the PDF"
    if "larger than the cap" in msg:
        return "the file is larger than FinLit opens"
    return "the exchange's site did not answer"

@router.get("/file")
async def file(request: Request, link: str = Query(..., max_length=600)):
    from ..earnings.transcripts import DOC_PDF_BYTES, Blocked, FetchFailed, Fetcher
    await _doc_row(request, link, ("presentation", "transcript"))
    await limit(request, "concall:file", f"ip:{ip_of(request)}", 20, 600)
    f = Fetcher(budget=4, pause=0.0)
    try:
        pdf = await f.pdf(link, DOC_PDF_BYTES)
    except (Blocked, FetchFailed) as e:
        # Shown inside the page's frame, so a short page that says why and links the exchange's own copy (never Cloudflare's 502 page, see AGAIN).
        log.info("concall file not given for %s: %s", link[-60:].replace("\r", " ").replace("\n", " "), str(e)[:200].replace("\r", " ").replace("\n", " "))
        return Response(content=_not_given_page(link, _plain_reason(e)), status_code=AGAIN, media_type="text/html; charset=utf-8", headers={
            **NO_STORE, "Retry-After": RETRY_AFTER, "X-Frame-Options": "SAMEORIGIN", "Content-Security-Policy": FRAME_CSP})
    finally:
        await f.aclose()
    # Shown inside this site's own page only: this response may be framed by the same site (the API's default refuses every frame).
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": "inline", "Cache-Control": "public, max-age=86400", "X-Frame-Options": "SAMEORIGIN",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"})


# ------------------------------------------------------------------------------------------------ one company's calls, for FinLit AI (task #882)
# FinLit AI had no tool for the calls and their summaries (plan A8's coverage check, family "concalls"). The tool asks the website as the member
# (ask/gateway.py), so the plan rule lives here, the same as the AI Summary button's: a stored summary's text is given only to a plan that opens AI
# summaries (quota.allowance(ctx, "summary") > 0: every paid plan; an administrator counts as Gold). A visitor or the Free plan gets the reason, never a
# word of the text, and is not told whether one is stored. Nothing is written: no summary is made, no member's summaries are used, the member's own
# list of summaries (concall_summary_mine) is not touched. A summary is read from the call's transcript link first, then its presentation's (one written
# before the transcript was filed is kept under the presentation's link); its text is shown as the page shows it (trim_cut: a point cut off mid-word and
# any line that reads as advice are left out; the stored row is not changed).
COMPANY_CALLS = 8
NOT_OPEN = "AI summaries of calls are part of every paid plan, which this member's plan does not include."
NOT_KEPT = ("No AI summary of this call is stored on FinLit yet. One is written once, when a member on a paid plan presses AI Summary on the call's "
            "card on the Concall Monitor (finlitventures.com/concalls); it is not written here.")


def summary_links(card: Dict[str, Any]) -> List[str]:
    """The documents a call's stored summary may be kept under: its transcript, then its presentation. Pure: tested."""
    out = [((card.get("transcript") or {}).get("doc") or {}).get("link"), ((card.get("ppt") or {}).get("doc") or {}).get("link")]
    return [x for x in dict.fromkeys(out) if x]


def with_summary(card: Dict[str, Any], opens: bool, kept: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """One card for the company route: the page's card (without its sort key) and its summary as this plan may see it. Pure: tested."""
    out = {k: v for k, v in card.items() if k != "sortKey"}
    links = summary_links(card)
    if not links:
        out["summary"] = {"why": (card.get("summary") or {}).get("why") or "Neither a transcript nor a presentation is filed for this call."}
    elif not opens:
        out["summary"] = {"why": NOT_OPEN, "plan": "silver"}
    else:
        row = next((kept[x] for x in links if x in kept), None)
        if row is None:
            out["summary"] = {"why": NOT_KEPT}
        else:
            text = row["text"] or ""
            shown = trim_cut(text) if is_sectioned(text) else clean_summary(text)
            written = row.get("created_at")
            out["summary"] = {"source": row["source_kind"], "link": row["link"], "text": shown or text,
                              "written": written.isoformat() if hasattr(written, "isoformat") else written}
    return out


@router.get("/company/{symbol}")
async def company_calls(request: Request, symbol: str, limit_: int = Query(6, ge=1, le=COMPANY_CALLS, alias="limit")):
    from ..aliases import canonical
    from ..ask import quota
    sym = canonical(symbol)
    if not re.fullmatch(r"[A-Z0-9&.\-]{1,20}", sym):
        raise fail(404, "not_found", "No such company.")
    ctx = await current(request)
    data = await _cards(request)
    mine = [c for c in data["cards"] if c["symbol"] == sym]          # the page's order: upcoming calls first, then the newest held call
    pick = mine[:limit_]
    opens = quota.allowance(ctx, "summary") > 0
    kept: Dict[str, Dict[str, Any]] = {}
    links = [x for c in pick for x in summary_links(c)]
    if opens and links:
        async with request.app.state.store.pool.acquire() as conn:
            kept = {r["link"]: dict(r) for r in await conn.fetch(
                "SELECT link, source_kind, text, created_at FROM concall_summaries WHERE link = ANY($1::text[]) AND symbol = $2", links, sym)}
    return _json({"symbol": sym, "name": mine[0]["name"] if mine else None, "calls": [with_summary(c, opens, kept) for c in pick], "total": len(mine),
                  "summariesOpen": opens, "readAt": data["readAt"], "source": service.SOURCE, "disclaimer": DISCLAIMER,
                  "why": None if mine else (f"No call filings of {sym} from the last {service.LOOKBACK_DAYS} days, and no scheduled call, are stored on "
                                            "FinLit's Concall Monitor.")})


class SummaryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    link: str = Field(..., max_length=600)
    again: bool = False   # task #510: "Write it again" (the member is not satisfied): a new summary, one of the month's, replacing the stored one


class ShownIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    link: str = Field(..., max_length=600)
    shown: bool


async def _mine(store, user_id: Optional[str], link: str) -> None:
    """Task #510: the member has this call's summary; on every login its row shows it at once (never written again unless asked)."""
    if not user_id:
        return
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO concall_summary_mine (user_id, link) VALUES ($1, $2) ON CONFLICT (user_id, link) DO NOTHING", user_id, link)


PROMPT = ("You are reading the {what} of {name} ({symbol}), filed with the exchange on {filed}. Write a detailed, well-organised summary for an "
          "investor who did not attend the call, from this document only.\n"
          "Format: Markdown lines only, no paragraphs.\n"
          "- 4 to 8 main headings, each a line starting with \"## \". Choose them yourself from what this document actually covers (for example the "
          "quarter's figures, a business segment, orders, capacity, costs, a new product or market, plans, risks, what management expects, what "
          "analysts asked); do not use a fixed list, and name each heading after its content.\n"
          "- Optional subheadings, lines starting with \"### \", when a heading has distinct parts.\n"
          "- Under each heading or subheading, 2 to 6 lines starting with \"- \": one point each.\n"
          "- Each point gives the figure exactly as the document states it, what it means or what the document compares it with (the quarter or year "
          "before, the plan, the guidance), and ends with the page in brackets, e.g. (p. 5) or (pp. 5, 7).\n"
          "Cover, where the document has them: the important financial figures, business developments, management's commentary, growth plans as "
          "management described them, risks and challenges, and the outlook as management stated it. Leave out what the document does not cover.\n"
          "Rules: describe, never advise; never say buy, sell, hold, accumulate, target price, top pick or 'best'; no opinion or forecast of your own; "
          "nothing that is not in the document, and no figure the document does not state; no repetition, no generic lines; name who said a thing "
          "when the page names the speaker. Between 350 and 900 words.")
SUMMARY_TOKENS = 2600   # task #432: 4-8 headings of points (was 900 tokens for a 220-word summary)
# Task #432 rework: added to the instructions for the one retry after an answer was cut off by its length (kept at 2,600 tokens: a summary that fits
# is asked for instead of a bigger allowance, so the cost of a summary does not rise; the retry costs one more call only when a cut happens).
SHORTER = ("\nYour previous answer was too long and was cut off. Write a shorter summary that fits: 4 or 5 headings, 2 to 4 points under each, "
           "at most 600 words, every point finished and ending with its page reference.")


LOCAL_NOTE = ("Written by FinLit's own rules from the company's own sentences, each checked on the page it cites; no AI model wrote this summary, "
              "and it does not count against your summaries.")


def local_summary(kind: str, pages: Sequence[Any], article: Optional[Dict[str, Any]] = None) -> str:
    """OWN-AI (NO-API.md F3): the summary of a call or presentation with no model: the local article (ask/articles_local.py, the company's own
    sentences picked by rules and checked on their pages; the one the doc-articles-local job stored, else written now) under the same "## "
    headings as a model's summary, each point "(p. N)". Checked again like a model's summary; fewer than two headings is no summary (""). Pure: tested."""
    from ..ask import articles, articles_local
    label = "Call transcript" if kind == "transcript" else "Investor presentation"
    if article is None:
        if not any(str(p or "").strip() for p in pages or []):
            return ""
        article, _ = articles_local.write(label, list(pages))
    lines: List[str] = []
    for key, desc in articles.SECTIONS[label]:
        pts = [p for p in ((article or {}).get("sections") or {}).get(key) or [] if isinstance(p, dict) and str(p.get("point") or "").strip()]
        if not pts:
            continue
        lines.append("## " + desc.split(":", 1)[0].strip())
        lines.extend(f"- {' '.join(str(p['point']).split())} (p. {int(p.get('page') or 0)})" for p in pts if int(p.get("page") or 0) > 0)
    sent = {i: str(p or "") for i, p in enumerate(pages or [], start=1) if str(p or "").strip()}
    text = clean_summary("\n".join(lines), sent if sent else None)
    return text if sum(ln.startswith("## ") for ln in text.splitlines()) >= 2 else ""


async def _outside_summary(request: Request) -> bool:
    """True when a model may write the summary now: an outside key is set and the concall summary is in outside mode (Console > AI modes)."""
    from .. import ai_modes
    if not request.app.state.settings.anthropic_api_key:
        return False
    await ai_modes.load(request.app.state.store.pool)
    return ai_modes.outside("concall_summary")


async def _local_answer(request: Request, ctx: Ctx, row, link: str, cap: int, month) -> Response:
    """OWN-AI (F3): no outside model, so the summary FinLit's own rules write: the stored local article when the job made one by today's rules, else
    from the file's pages read now. Not counted, not stored. Nothing checkable in the file: 422 with the reason (never a 503: trying again gives the same)."""
    from ..ask import articles_local, docstore, quota
    from ..ask.pages import _read_pages, DamagedFile, ToolError
    store = request.app.state.store
    await limit(request, "concall:sum", f"u:{ctx.user_id}", 4, 60)
    async with store.pool.acquire() as conn:
        got = await conn.fetchval("SELECT article FROM doc_articles_local WHERE link = $1 AND rules = $2", link, articles_local.RULES)
    text = ""
    if got:
        text = local_summary(row["kind"], [], article=got if isinstance(got, dict) else json.loads(got))
    if not text:
        pages = await docstore.get_pages(store, link)
        if not pages:
            try:
                pages, _ = await _read_pages(store, {"link": link, "title": row["title"], "date": row["filed"]}, row["symbol"],
                                             "Call transcript" if row["kind"] == "transcript" else "Investor presentation")
            except (DamagedFile, ToolError, TimeoutError) as e:
                log.info("concall local summary: file not given for %s: %s", link[-60:].replace("\r", " ").replace("\n", " "),
                         str(e)[:200].replace("\r", " ").replace("\n", " "))
                raise _again("not_given", "The exchange did not give the file to FinLit just now, so no summary was written and none of your summaries "
                             "was used. Try again in a few minutes.") from None
        if not any(p.strip() for p in pages or []):
            raise fail(422, "no_text", "The file is a scan with no text, so FinLit cannot summarise it; none of your summaries was used.")
        text = local_summary(row["kind"], pages)
    if not text:
        raise fail(422, "too_thin", "This file has too few statements FinLit can check on their page to make a summary from, so none was made and "
                   "none of your summaries was used. You can still read the file itself.")
    n = await quota.used(store.pool, ctx.user_id, month, "summary")
    return _json({"text": text, "source": row["kind"], "link": link, "written": None, "cached": False, "local": True, "note": LOCAL_NOTE,
                  **quota.status(cap, n, month), "disclaimer": DISCLAIMER})


def is_sectioned(text: str) -> bool:
    """Task #432: a summary in the current form has "## " headings the model chose; one written before (fixed "**Heading**" lines) does not."""
    return any(ln.startswith("## ") for ln in (text or "").splitlines())


async def _model(request: Request) -> str:
    """The Claude model that writes summaries: the one FinLit AI answers with (Console > FinLit AI > Engine, else ASK_MODEL)."""
    from ..ask.engine import claude_model_now
    return await claude_model_now(request)


@_ai_feature("concall_summary")   # task #794 (F2): its outside AI calls follow this feature's mode
async def _write_summary(request: Request, row: Dict[str, Any], pages: List[str], name: str) -> str:
    from ..ask.api import client_for
    st = request.app.state.settings
    model = await _model(request)
    body, used, sent = [], 0, {}
    for i, p in enumerate(pages, start=1):
        t = (p or "").strip()
        if not t:
            continue
        if used + len(t) > SUMMARY_CHARS:
            break
        body.append(f"[page {i}]\n{t}")
        sent[i] = t
        used += len(t)
    what = "earnings-call transcript" if row["kind"] == "transcript" else "investor presentation"
    system = PROMPT.format(what=what, name=name, symbol=row["symbol"], filed=day_text(row["filed"]))

    async def ask(extra: str = "") -> tuple:
        msg = await client_for(st.anthropic_api_key).messages.create(
            # effort medium: Haiku's own default, kept on Sonnet and Opus too so the thinking does not take the summary's room
            model=model, max_tokens=SUMMARY_TOKENS, system=system + extra, output_config={"effort": "medium"},
            messages=[{"role": "user", "content": "\n\n".join(body)}])
        from ..ai import costlog   # 12 Dec 2026: what the summary cost, from the tokens the reply reports (it was not kept anywhere)
        await costlog.log_call("concall-summary", "claude", model, costlog.anthropic_usage(msg), getattr(getattr(request.app.state, "store", None), "pool", None))
        raw = "".join(getattr(b, "text", "") for b in msg.content)
        checked = clean_summary(raw, sent)
        text = trim_cut(checked)
        from ..ai import pairs     # task #782 (plan F1): the public document's pages and the reply kept as a training pair (no member data in either)
        pairs.keep("concall-summary", model, f"{system + extra}\n\n" + "\n\n".join(body), raw, "passed" if text else "failed",
                   {"rawChars": len(raw), "keptChars": len(text)}, {"symbol": row.get("symbol"), "kind": row.get("kind"), "link": row.get("link"), "pages": len(sent)})
        # task #432 rework: an answer stopped by its length ends mid-point ("... costs and SA"); that point is dropped, never stored or shown
        return text, getattr(msg, "stop_reason", None) == "max_tokens" or text != checked

    text, cut = await ask()
    if cut:   # the headings after the cut were never written: ask once more for a shorter summary that fits (one extra call, only when this happens)
        again, cut2 = await ask(SHORTER)
        if again and (not cut2 or not text):
            text = again
    return text


# Task #432 rework (29 Nov 2026): a reference may repeat "p." for each page, "(p. 5, p. 10)" or "(p. 10 and p. 47)"; the old pattern allowed one
# "p." only, so such a point was treated as having no reference (its figures went unchecked) and the page showed it as plain text. The website's
# chips and PDF (frontend/src/lib/pageRefs.ts) read the same forms.
_PITEM = r"(?:pp?\.\s*)?\d+(?:\s*[-–]\s*\d+)?"
PAGE_REF = re.compile(r"\((pp?\.\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*(?:,|and|&)\s*" + _PITEM + r")*)\)")
FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _refs(line: str) -> List[int]:
    """The pages a point cites: "(p. 5)", "(pp. 5, 7)", "(pp. 5-7)", "(p. 5, p. 10)" -> [5], [5, 7], [5, 6, 7], [5, 10]."""
    out: List[int] = []
    for grp in PAGE_REF.findall(line):
        for lo, hi, one in re.findall(r"(\d+)\s*[-–]\s*(\d+)|(\d+)", grp):
            if one:
                out.append(int(one))
            else:
                out.extend(range(int(lo), min(int(hi), int(lo) + 30) + 1))
    return out


def _figures(text: str) -> List[str]:
    """The figures of a line that a reader could check: two or more digits, commas dropped ("1,234.5" -> "1234.5")."""
    return [f.replace(",", "") for f in FIGURE.findall(text) if len(f.replace(",", "").replace(".", "")) >= 2]


def _cited_ok(line: str, sent: Dict[int, str]) -> bool:
    """Task #432, citations checked: a point's page references must be pages the model was given, and when it carries figures at least one of them
    must be printed on a page it cites (commas ignored). A point that fails is dropped, never shown. A point with no reference is kept."""
    refs = _refs(line)
    if not refs:
        return True
    if any(r not in sent for r in refs):
        return False
    figs = _figures(PAGE_REF.sub("", line))
    if not figs:
        return True
    pages = " ".join(sent[r].replace(",", "") for r in refs)
    return any(f in pages for f in figs)


def _is_heading(ln: str) -> bool:
    s = ln.strip()
    return s.startswith("#") or (s.startswith("**") and s.rstrip(":").endswith("**"))


_ENDS = (".", "!", "?", ")", "”", '"', "’", "'", "%")


def _complete(ln: str) -> bool:
    """Task #432 rework: a point is finished when it ends like a sentence or with its page reference. One cut off by the answer's length ends
    mid-word ("... High logistics costs and SA", the founder's check of 29 Nov 2026) and is never shown."""
    return ln.rstrip().rstrip("*").rstrip().endswith(_ENDS)


def trim_cut(text: str) -> str:
    """A summary whose last point stops mid-sentence loses that point, and any heading left with no point under it. Used on a fresh answer and on a
    summary already stored (those written before this check, e.g. RELIANCE Q2 FY27): only the trailing point can be cut, so only it is looked at."""
    lines = [ln.rstrip() for ln in (text or "").strip().splitlines() if ln.strip()]
    while lines and not _is_heading(lines[-1]) and not _complete(lines[-1]):
        lines.pop()
    return clean_summary("\n".join(lines))


def clean_summary(text: str, sent: Optional[Dict[int, str]] = None) -> str:
    """A line that reads as advice (buy / sell / hold, a target, 'best' ...) is dropped, never shown; so is a point whose citation does not check out
    (when the pages it was written from are given), and then any heading or subheading left with no point under it. Prose lines the model wrote
    outside the headings are dropped too (task #432: points, not paragraphs)."""
    from ..ask.service import reads_like_advice
    lines = [ln.rstrip() for ln in (text or "").strip().splitlines() if ln.strip() and not reads_like_advice(ln)]
    lines = [ln for ln in lines if _is_heading(ln) or ln.lstrip().startswith(("-", "•", "*"))]
    if sent is not None:
        lines = [ln for ln in lines if _is_heading(ln) or _cited_ok(ln, sent)]
    def level(ln: str) -> int:   # 2 a heading, 3 a subheading, 9 a point
        return 3 if ln.lstrip().startswith("### ") else (2 if _is_heading(ln) else 9)
    # from the end: a heading stays only when a point, or a kept subheading for a heading, sits under it
    final: List[str] = []
    for ln in reversed(lines):
        lv = level(ln)
        if lv < 9:
            nxt = level(final[0]) if final else 0
            if not (nxt == 9 or (lv == 2 and nxt == 3)):
                continue
        final.insert(0, ln)
    return "\n".join(final).strip()


UPGRADE_BACKOFF = 24 * 3600   # task #432: after a failed rewrite of an old summary, that call is not tried again for a day
UPGRADE_LOCK = 180            # one rewrite of a call at a time (longer than a summary takes to write)
_local: Dict[str, float] = {}  # the same two marks in this process, used when Redis cannot be reached


def _ukey(kind: str, link: str) -> str:
    return f"concall:upgrade:{kind}:{hashlib.sha256(link.encode()).hexdigest()[:32]}"


def _local_live(key: str) -> bool:
    until = _local.get(key)
    if until is None:
        return False
    if until > time.monotonic():
        return True
    _local.pop(key, None)
    return False


async def _upgrade_blocked(store: Any, link: str) -> bool:
    """True while a failed rewrite of this call is less than a day old."""
    key = _ukey("failed", link)
    try:
        if await store.redis.exists(key):
            return True
    except Exception:
        log.warning("redis unreachable for the concall rewrite backoff; using this process's memory")
    return _local_live(key)


async def _upgrade_failed(store: Any, link: str) -> None:
    key = _ukey("failed", link)
    _local[key] = time.monotonic() + UPGRADE_BACKOFF
    try:
        await store.redis.set(key, "1", ex=UPGRADE_BACKOFF)
    except Exception:
        log.warning("redis unreachable: the concall rewrite backoff is kept in this process only")


async def _upgrade_lock(store: Any, link: str) -> Optional[str]:
    """A token when this request may rewrite the call; None when another request is rewriting it now."""
    key, token = _ukey("lock", link), secrets.token_hex(8)
    try:
        return token if await store.redis.set(key, token, nx=True, ex=UPGRADE_LOCK) else None
    except Exception:
        log.warning("redis unreachable for the concall rewrite lock; using this process's memory")
    if _local_live(key):
        return None
    _local[key] = time.monotonic() + UPGRADE_LOCK
    return token


async def _upgrade_unlock(store: Any, link: str, token: str) -> None:
    key = _ukey("lock", link)
    _local.pop(key, None)
    try:
        if (await store.redis.get(key)) in (token, token.encode()):
            await store.redis.delete(key)
    except Exception:
        pass


async def _within_rate(request: Request, user_id: Any) -> bool:
    """The member's summary rate (4 a minute, the same budget as writing a new one). Over it, or the limiter unreachable: no rewrite now (the old
    summary is shown, never an error), so one member cannot set off many paid rewrites across different calls in a burst."""
    try:
        allowed, _ = await request.app.state.limiter.hit("concall:sum", f"u:{user_id}", 4, 60)
        return bool(allowed)
    except Exception:
        return False


async def _rewrite_old(request: Request, row: Dict[str, Any], kept: Any, name: str, user_id: Any) -> Optional[str]:
    """Task #432: an old short summary written again in the new form, at FinLit's cost (nobody's summaries are used). Guarded so that a call can
    never trigger repeated paid writes: one rewrite of a call at a time (a 3-minute lock), and after one that fails (the file not given, no text,
    the model failing or every point dropped) the call is not tried again for 24 hours; the old summary is shown meanwhile. None: keep the old one."""
    from ..ask import docstore
    from ..ask.pages import _read_pages
    store, st, link = request.app.state.store, request.app.state.settings, row["link"]
    if await _upgrade_blocked(store, link) or not await _within_rate(request, user_id):
        return None
    token = await _upgrade_lock(store, link)
    if token is None:
        return None
    try:
        text, pages = "", []
        try:
            pages = await docstore.get_pages(store, link)
            if not pages:
                pages, _ = await _read_pages(store, {"link": link, "title": row["title"], "date": row["filed"]}, row["symbol"],
                                             "Call transcript" if row["kind"] == "transcript" else "Investor presentation")
            if any((p or "").strip() for p in pages or []):
                text = await _write_summary(request, row, pages, name)
        except Exception:
            log.warning("concall summary rewrite failed for %s", link[-60:], exc_info=True)
        if not text or not is_sectioned(text):
            await _upgrade_failed(store, link)
            return None
        async with store.pool.acquire() as conn:   # only over the old text
            await conn.execute("UPDATE concall_summaries SET text = $2, source_kind = $3, pages = $4, model = $5, created_at = now() "
                               "WHERE link = $1 AND text = $6", link, text, row["kind"], len(pages), await _model(request), kept["text"])
        return text
    finally:
        await _upgrade_unlock(store, link, token)


@router.post("/summary")
async def summary(request: Request, body: SummaryIn, ctx: Ctx = Depends(secure_ctx)):
    from ..ask import docstore, quota
    from ..ask.pages import _read_pages, DamagedFile, ToolError
    store, st = request.app.state.store, request.app.state.settings
    row = await _doc_row(request, body.link, ("transcript", "presentation"))
    cap = quota.allowance(ctx, "summary")
    if cap <= 0:
        raise fail(403, "plan_required", "AI summaries are part of every paid plan (10 a month, counted with the FinLit Prism summaries).", plan="silver")
    async with store.pool.acquire() as conn:
        kept = await conn.fetchrow("SELECT text, source_kind, created_at FROM concall_summaries WHERE link = $1", body.link)
        name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", row["symbol"]) or row["symbol"]
    month = quota.month_of()
    if kept and body.again:   # task #510: the member is not satisfied with the stored summary and asks for a new one
        return await _write_again(request, ctx, row, kept, name, cap, month)
    if kept:      # written before: opens free, for everyone on the plan
        await _mine(store, ctx.user_id, body.link)
        n = await quota.used(store.pool, ctx.user_id, month, "summary")
        shown, rewrite = kept["text"], not is_sectioned(kept["text"])
        if not rewrite:   # task #432 rework: one stored with its last point cut off mid-word never shows that point
            fixed = trim_cut(kept["text"])
            if fixed != kept["text"]:
                shown = fixed or kept["text"]
                # nothing complete left, or one heading only (RELIANCE Q2 FY27 keeps 3 points under one heading): written again once at FinLit's cost,
                # like an old summary (guarded, see _rewrite_old: one at a time, 24 h back-off after a failure); the trimmed one is shown meanwhile
                rewrite = sum(ln.startswith("## ") for ln in fixed.splitlines()) < 2
                if not rewrite:   # trimmed for good, only over the cut text so a newer write is never overwritten
                    async with store.pool.acquire() as conn:
                        await conn.execute("UPDATE concall_summaries SET text = $2 WHERE link = $1 AND text = $3", body.link, fixed, kept["text"])
        if rewrite and st.anthropic_api_key:   # task #432: the old short form (or a cut one too thin to keep), rewritten once (guarded, see _rewrite_old)
            text = await _rewrite_old(request, row, kept, name, ctx.user_id)
            if text:
                return _json({"text": text, "source": row["kind"], "link": body.link, "written": None, "cached": True, "rewritten": True,
                              **quota.status(cap, n, month), "disclaimer": DISCLAIMER})
        return _json({"text": shown, "source": kept["source_kind"], "link": body.link, "written": kept["created_at"].isoformat(), "cached": True,
                      **quota.status(cap, n, month), "disclaimer": DISCLAIMER})
    if not await _outside_summary(request):   # OWN-AI (F3): no outside model: FinLit's own rules write it (was 503 "not switched on yet")
        return await _local_answer(request, ctx, row, body.link, cap, month)
    await limit(request, "concall:sum", f"u:{ctx.user_id}", 4, 60)
    pages = await docstore.get_pages(store, body.link)
    if not pages:
        try:
            pages, _ = await _read_pages(store, {"link": body.link, "title": row["title"], "date": row["filed"]}, row["symbol"],
                                         "Call transcript" if row["kind"] == "transcript" else "Investor presentation")
        except (DamagedFile, ToolError, TimeoutError) as e:
            log.info("concall summary: file not given for %s: %s", body.link[-60:].replace("\r", " ").replace("\n", " "),
                     str(e)[:200].replace("\r", " ").replace("\n", " "))
            raise _again("not_given", "The exchange did not give the file to FinLit just now, so no summary was written and none of your summaries "
                         "was used. Try again in a few minutes.") from None
    if not any(p.strip() for p in pages or []):
        raise fail(422, "no_text", "The file is a scan with no text, so FinLit cannot summarise it; none of your summaries was used.")
    n = await quota.take(store.pool, ctx.user_id, cap, month, "summary")
    if n is None:
        nxt = day_text(quota.next_month(month))
        raise fail(429, "quota_used", f"You have used all {cap} AI summaries of this month. They renew on {nxt}. Summaries other members already opened "
                   "stay free.", **quota.status(cap, cap, month))
    try:
        text = await _write_summary(request, row, pages, name)
    except Exception:
        log.warning("concall summary failed for %s", body.link[-60:], exc_info=True)
        text = ""
    if not text:
        await quota.give_back(store.pool, ctx.user_id, month, "summary")
        raise _again("not_written", "The summary could not be written just now; none of your summaries was used. Try again in a few minutes.")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO concall_summaries (link, symbol, source_kind, text, pages, model) VALUES ($1,$2,$3,$4,$5,$6) "
                           "ON CONFLICT (link) DO NOTHING", body.link, row["symbol"], row["kind"], text, len(pages), await _model(request))
    await _mine(store, ctx.user_id, body.link)
    return _json({"text": text, "source": row["kind"], "link": body.link, "written": None, "cached": False, **quota.status(cap, n, month), "disclaimer": DISCLAIMER})


async def _write_again(request: Request, ctx: Ctx, row, kept, name: str, cap: int, month) -> Response:
    """Task #510: "Write it again". One of the member's month's summaries; the new one replaces the stored one only when it is complete (sectioned).
    If it cannot be written, or comes out worse, the stored summary stays and the summary is given back."""
    from ..ask import docstore, quota
    store, st = request.app.state.store, request.app.state.settings
    if not st.anthropic_api_key:
        raise fail(503, "not_enabled", "AI summaries are not switched on yet.")
    await limit(request, "concall:sum", f"u:{ctx.user_id}", 4, 60)
    pages = await docstore.get_pages(store, row["link"])
    if not pages or not any(p.strip() for p in pages):
        raise _again("not_given", "The file is not at hand just now, so no new summary was written and none of your summaries was used. Your summary is unchanged.")
    n = await quota.take(store.pool, ctx.user_id, cap, month, "summary")
    if n is None:
        nxt = day_text(quota.next_month(month))
        raise fail(429, "quota_used", f"You have used all {cap} AI summaries of this month, so it cannot be written again until {nxt}. Your summary is unchanged.",
                   **quota.status(cap, cap, month))
    try:
        text = await _write_summary(request, row, pages, name)
    except Exception:
        log.warning("concall summary rewrite (asked) failed for %s", row["link"][-60:], exc_info=True)
        text = ""
    if not text or not is_sectioned(text):
        await quota.give_back(store.pool, ctx.user_id, month, "summary")
        raise _again("not_written", "A new summary could not be written just now; none of your summaries was used. Your summary is unchanged.")
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE concall_summaries SET text = $2, source_kind = $3, pages = $4, model = $5, created_at = now() WHERE link = $1",
                           row["link"], text, row["kind"], len(pages), await _model(request))
    await _mine(store, ctx.user_id, row["link"])
    return _json({"text": text, "source": row["kind"], "link": row["link"], "written": None, "cached": False, "again": True, **quota.status(cap, n, month),
                  "disclaimer": DISCLAIMER})


@router.get("/summary/mine")
async def summary_mine(request: Request):
    """Task #510: the calls whose AI summary this member has, and whether they left each shown or hidden. A visitor has none."""
    ctx = await current(request)
    if not ctx.authed:
        return _json({"items": []})
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT link, shown FROM concall_summary_mine WHERE user_id = $1 ORDER BY opened_at DESC LIMIT 500", ctx.user_id)
    return _json({"items": [{"link": r["link"], "shown": r["shown"]} for r in rows]})


@router.post("/summary/shown")
async def summary_shown(request: Request, body: ShownIn, ctx: Ctx = Depends(secure_ctx)):
    """Task #510: the member shows or hides a summary they have; kept with the account, so the next login opens it the same way."""
    async with request.app.state.store.pool.acquire() as conn:
        done = await conn.execute("UPDATE concall_summary_mine SET shown = $3 WHERE user_id = $1 AND link = $2", ctx.user_id, body.link, body.shown)
    return _json({"ok": done.endswith(" 1"), "shown": body.shown})
