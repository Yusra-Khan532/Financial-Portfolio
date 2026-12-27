"""The tools Ask FinLit AI may use: the FinLit MCP tools (finlit/mcp/tools.py: quotes, financials, ratios, shareholding, results, screener, flows, IPOs,
funds, ETFs, data freshness), plus three that read the member's own lists. Each one asks the website's routes as the member (ask/gateway.py), so a plan
sees here exactly what it sees on the website. One fixed list for every plan keeps the prompt cache warm; the plan is enforced by the routes."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List, Optional

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import SYMBOL_SCHEMA, ArgError, clean_symbol, validate
from ..mcp.server import envelope
from ..mcp.tools import TOOLS as MCP_TOOLS, Out, Tool
from . import pages as P
from . import filings as F    # task #560: a company's filing history, by period
from . import prism_meaning   # task #382: what each FinLit Prism figure means
from . import sectors as S   # task #349 PR 5: Sector Pulse and Sector Rotation
from . import holdings as H   # task #561: an index screened by shareholding change
from . import risk as R   # task #563: index and USD/INR series, portfolio risk
from . import passages as DP     # task #615: every kept company document searched by keywords and meaning (search_documents)
from . import site_pages as SP   # task #614: every other FinLit page, read as the member (read_finlit_page)
from . import world as W         # Global Desk Part 20 (task #649): the desk's tools, offered only while the desk is open to the member
from . import unlisted as U      # task #806 (FinLit AI A12b): unlisted companies and their reported figures (get_unlisted_company)
from . import briefs as BR       # task #883 (A8 gap): the company brief, the About section, with its sources
from . import companies as C     # task #867: names for the codes a member saved
from . import myexposure as MX   # task #769 (plan D1): the member's holdings joined with results, disclosed exposures and filings
from . import insider as IT      # task #842 (FinLit AI A10): insider and SAST trades as filed (get_insider_trades)
from . import altdata as AD      # task #842 (FinLit AI A9): official monthly data, GST, vehicles, fund flows (get_official_monthly_data)
from . import tradepolicy as TP  # task #884 (plan A8): DGFT's trade-policy notices, each with its number, date and official link
from . import concalls as CC     # task #882 (plan A8): a company's earnings calls, their filings and the call summary FinLit stored

# A tool result is kept under about 3,000 tokens (the MCP server allows 100 KB): smaller is faster and cheaper, and the biggest list is cut with a note.
RESULT_CAP = 12_000
SOURCE_MINE = "The member's own saved lists on FinLit, read with FinLit's figures for each company"

# The MCP descriptions speak of what "a visitor" or "the free website" sees; for a member the routes return their plan's view, so say that instead.
DESCRIBE = {
    "get_ratios": "Margins, returns (ROE, ROCE), valuation and the other ratios the FinLit website shows on this member's plan, with the period each one is for, plus a short history.",
    "get_finlit_score": "FinLit Prism, FinLit's only company score (0 to 100, with its label and four parts), where this member's plan includes it. If the plan does not include it, the result says so.",
    "get_quarter_results": "Companies that announced results for a quarter or on a date, with status and the figures this member's plan shows.",
    "screen_stocks": "Filter listed companies on the FinLit screener metrics (market cap, price, P/E, ROE, ROCE, margins, growth, debt, returns). Each filter is {min, max} in the metric's unit.",
}


# The MCP notes speak to an anonymous visitor; here the routes answered as the member, so the same notes are said for the member's plan.
FOR_MEMBER = (("Only the ratios the website shows to a visitor without an account are included.", "Only the ratios this member's plan includes are shown."),
              (" and is not available through this free server", ", which this member's plan does not include"),
              (" It is not available through this free server.", " It is not included in this member's plan."))


async def _my_holdings(gw: Gateway) -> List[Dict[str, Any]]:
    state = await gw.json("/api/me/state", subject="Your saved lists")
    rows = ((state or {}).get("portfolio") or {}).get("holdings") or []
    out: Dict[str, Dict[str, Any]] = {}
    for h in rows:
        sym = str(h.get("symbol") or "").upper()
        if not sym:
            continue
        cur = out.setdefault(sym, {"symbol": sym, "quantity": None})
        if h.get("owned") and (h.get("qty") or 0) > 0:
            cur["quantity"] = (cur["quantity"] or 0) + h["qty"]
    return list(out.values())


async def get_my_portfolio(gw: Gateway, a: Dict[str, Any]) -> Out:
    held = await _my_holdings(gw)
    if not held:
        return Out({"holdings": [], "count": 0}, source=SOURCE_MINE, routes=["/api/me/state"],
                   notes=["The member has no shares in their Equity portfolio on FinLit yet (Workspace > Equity portfolio)."])
    ov = await gw.json("/api/portfolio/overview", method="POST", body={"symbols": [h["symbol"] for h in held]}, subject="Your Equity portfolio")
    by = {r.get("symbol"): r for r in (ov or {}).get("holdings") or []}
    rows = [{**h, "figures": by.get(h["symbol"])} for h in held]
    notes = [] if any(h["quantity"] for h in held) else ["No quantities are saved, so the list is read as names only (no amounts or weights)."]
    return Out({"model": (ov or {}).get("model"), "holdings": rows, "count": len(rows)}, source=SOURCE_MINE, routes=["/api/me/state", "/api/portfolio/overview"], notes=notes)


async def get_my_funds(gw: Gateway, a: Dict[str, Any]) -> Out:
    data = await gw.json("/api/me/mf-portfolio", subject="Your mutual fund portfolio")
    return Out(data, source=SOURCE_MINE, routes=["/api/me/mf-portfolio"])


async def get_my_watchlists(gw: Gateway, a: Dict[str, Any]) -> Out:
    state = await gw.json("/api/me/state", subject="Your saved lists")
    wl = (state or {}).get("watchlist") or {}
    lists = [{"name": x.get("name"), "symbols": x.get("symbols") or x.get("items") or []} for x in wl.get("lists") or []]
    if not lists:
        return Out({"lists": lists}, source=SOURCE_MINE, routes=["/api/me/state"], notes=["The member has no watchlists on FinLit yet."])
    # Task #867 (point 3, the owner's member run of 20 Dec 2026): a saved BSE code reached the answer as "532124 (a BSE code)". Each saved code now
    # comes with its company's symbol and name from FinLit's company list, so an answer names the company, never the code.
    codes = list(dict.fromkeys(str(s) for x in lists for s in x["symbols"] if s))
    try:
        named = await C.names_of(gw, codes)
    except Exception:
        named = {}
    for x in lists:
        x["companies"] = [{"code": str(s), **({"symbol": named[str(s)][0], "name": named[str(s)][1]} if str(s) in named else {})} for s in x["symbols"] if s]
    notes = ["Name each company by its name (companies[].name), never by its code."]
    unknown = [c for c in codes if c not in named]
    if unknown:
        notes.append(f"FinLit's company list does not know {', '.join(unknown[:5])}: say it is a saved code FinLit could not match to a listed company.")
    return Out({"lists": lists}, source=SOURCE_MINE, routes=["/api/me/state", "/api/stocks/search-index"], notes=notes)


PAST_WORDS = 3   # a phrase that matches nothing is tried word by word, the longest words first


async def get_my_past_chats(gw: Gateway, a: Dict[str, Any]) -> Out:
    """Task #867 point 7: FinLit AI said it cannot search the member's past chats, though Chat History can (task #781, D18). This reads the same
    search (GET /api/ask/history?q=): only the member's own kept questions, their subjects and the key lines of the answers."""
    q = " ".join(str(a.get("query") or "").split())[:100]
    n = max(1, min(int(a.get("limit") or 8), 20))
    body = await gw.json("/api/ask/history", {"q": q, "limit": n} if q else {"limit": n}, subject="Your FinLit AI chat history")
    tried = [q] if q else []
    items = list((body or {}).get("items") or [])
    if q and not items and len(q.split()) > 1:     # the search matches the words as written: "HDFC Bank margins" finds nothing, "HDFC" may
        for w in sorted({w.strip(".,?!'\"") for w in q.split() if len(w.strip(".,?!'\"")) >= 3}, key=lambda w: (-len(w), w))[:PAST_WORDS]:
            more = await gw.json("/api/ask/history", {"q": w, "limit": n}, subject="Your FinLit AI chat history")
            tried.append(w)
            seen = {x.get("id") for x in items}
            items += [x for x in (more or {}).get("items") or [] if x.get("id") not in seen]
        items = sorted(items, key=lambda x: str(x.get("askedAt") or ""), reverse=True)[:n]
    rows = [{"askedAt": x.get("askedAt"), "question": x.get("question"), "subject": x.get("subjectId"),
             **({"keyLine": x["match"]} if x.get("match") else {})} for x in items]
    notes = ["The member's own past FinLit AI questions, newest first: what was asked, when, its subject and, for a search, the answer's key line that "
             "matched. Questions are kept for " + str((body or {}).get("retentionDays") or 180) + " days. Say when each was asked."]
    if (body or {}).get("remember") is False:
        notes.append("The member has turned FinLit AI memory off (Account > FinLit AI), so new questions are not kept.")
    if not rows:
        notes.append(f"Nothing in the member's kept questions matches {', '.join(repr(t) for t in tried)}." if q else "The member has no kept FinLit AI questions.")
    return Out({"query": q or None, "searched": tried, "count": len(rows), "kept": (body or {}).get("count"), "chats": rows},
               source="The member's own FinLit AI chat history (Chat History), only their own questions", routes=["/api/ask/history"], notes=notes)


# ------------------------------------------------------------------ the company page, as the member sees it (task #211 rework, 18 Nov 2026)
# The MCP tools were made for an anonymous visitor: they have no FinLit Prism and none of the company page's own sections (peer rank, NSE's four
# levels, F&O and margin trading, company brief, ownership insights, dividends ...). These read the same routes the company page reads, as the member.
SYM = {"symbol": dict(SYMBOL_SCHEMA)}
SOURCE_PAGE = "FinLit's company page: the same figures, ratings and texts the member sees on finlitventures.com/stocks/<symbol> on their plan"


async def _try(coro) -> Any:
    """One part of a card: its data, or {"unavailable": reason} (a plan the member does not have, a part not built for this company ...)."""
    try:
        return await coro
    except ToolError as e:
        return {"unavailable": str(e)}


def _prism_card(p: Any) -> Any:
    s = (p or {}).get("summary") if isinstance(p, dict) else None
    if not s:
        return p if isinstance(p, dict) and p.get("unavailable") else {"unavailable": "No FinLit Prism report is stored for this company yet."}
    tech = s.get("technical") or {}
    return {"score": s.get("final"), "label": s.get("label"), "status": s.get("status"), "confidence": s.get("confidence"), "parts": s.get("parts"),
            "technical": {k: tech.get(k) for k in ("shortTerm", "longTerm", "alignment", "asOf") if k in tech} or tech or None,
            "topPros": s.get("topPros"), "topCons": s.get("topCons"), "calculatedAt": s.get("generatedAt"), "freshness": s.get("freshness")}


async def _prism(gw: Gateway, sym: str) -> Any:
    return _prism_card(await _try(gw.json("/api/prism/reports/latest", {"symbol": sym, "view": "summary"}, subject=f"FinLit Prism for {sym}")))


async def get_company_card(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    summary, tax, lead, trading, prism = await asyncio.gather(
        gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}"), _try(gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")),
        _try(gw.json(f"/api/stocks/{sym}/leadership", subject="The peer comparison")), _try(gw.json(f"/api/stocks/{sym}/trading", subject="F&O and margin trading")),
        _prism(gw, sym))
    prof = dict(summary.get("profile") or {})
    if isinstance(prof.get("description"), str) and len(prof["description"]) > 500:
        prof["description"] = prof["description"][:500] + "…"
    card = {"symbol": sym, "profile": prof, "classification": tax, "quote": summary.get("quote"), "range52": summary.get("range52"),
            "finlitPrism": prism, "keyMetrics": summary.get("keyMetrics"), "returns": summary.get("returns"),
            "strengths": summary.get("strengths"), "watchouts": summary.get("watchouts"),
            "vsPeers": lead, "tradingFacts": trading, "statementBasis": (summary.get("meta") or {}).get("statement")}
    return Out(card, as_of=(summary.get("meta") or {}).get("generatedAt"), source=SOURCE_PAGE,
               routes=[f"/api/stocks/{sym}", f"/api/taxonomy/company/{sym}", f"/api/stocks/{sym}/leadership", f"/api/stocks/{sym}/trading", "/api/prism/reports/latest"],
               notes=["finlitPrism is FinLit's only company score (0 to 100), shown at the top of the company page on a plan that has it. "
                      "A part marked unavailable says why (for example, not included in the member's plan)."])


async def get_finlit_prism(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    card = await _prism(gw, sym)
    # Task #382: what each figure means, read off the method's own bands and words (ask/prism_meaning), so an explanation is never made up.
    sheet = prism_meaning.meaning(card)
    return Out({"symbol": sym, "finlitPrism": card, **({"whatEachFigureMeans": sheet} if sheet else {})},
               as_of=card.get("calculatedAt") if isinstance(card, dict) else None, source=SOURCE_PAGE, routes=["/api/prism/reports/latest"])


SECTIONS = {   # name -> (route, what it is)
    "peers": ("/api/stocks/{s}/peers", "the companies FinLit compares it with, and their figures"),
    "vs_peers": ("/api/stocks/{s}/leadership", "its rank among its NSE peers and against the sector index over 12 months"),
    "dividends_and_actions": ("/api/stocks/{s}/events", "dividends by year, dividend yield, splits, bonuses and other corporate actions, announcements"),
    "segments": ("/api/stocks/{s}/segments", "revenue and profit by business segment"),
    "ownership_insights": ("/api/stocks/{s}/ownership-insights", "what changed in promoter, FII, DII and public holdings, and pledges"),
    "prism_history": ("/api/prism/history?symbol={s}", "how the FinLit Prism score and its parts have moved over time (Gold)"),
    "forecast": ("/api/outlook/{s}", "FinLit's profit and revenue forecasting for the company (Platinum)"),
    "macro_outlook": ("/api/stocks/{s}/macro-outlook", "how the economy's signals bear on the company's sector"),
    "trading_facts": ("/api/stocks/{s}/trading", "F&O lot size, margin trading eligibility, circuit limits, surveillance"),
    "promises": ("/api/stocks/{s}/promises", "what management said in its calls (guidance, margins), each quoted with its page and date, beside what the company "
                 "reported next: in line, above, below, not reported yet or not measured (task #839)"),
}


async def get_company_section(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    # Task #628: the query is split before the symbol goes in ("symbol=M&M" split on "&" failed for M&M); the symbol is a parameter value, encoded
    path, _, q = SECTIONS[a["section"]][0].partition("?")
    path = path.format(s=sym)
    params = {k: v.format(s=sym) for k, v in (x.split("=", 1) for x in q.split("&"))} if q else None
    data = await gw.json(path, params, subject=f"The {a['section'].replace('_', ' ')} section for {sym}")
    if a["section"] == "prism_history" and isinstance(data, dict) and isinstance(data.get("points"), list):
        data = {**data, "points": data["points"][-60:]}                 # the latest 60 readings are plenty for a chat answer
    return Out({"symbol": sym, "section": a["section"], "data": data}, source=SOURCE_PAGE, routes=[path])


PAGE = [
    Tool("get_company_card", "Company card", "Everything at the top of a company's FinLit page in one call: name, NSE classification (macro sector, sector, industry, basic "
         "industry), market cap, price and day change, 52-week range, FinLit Prism (Gold rating, 0 to 100, with its parts and short- and long-term technical "
         "view), key ratios, returns, strengths and watch-outs, rank against NSE peers, F&O and margin trading. "
         "Use it first for almost any question about one company.", SYM, get_company_card, ["symbol"]),
    Tool("get_finlit_prism", "FinLit Prism", "FinLit Prism for one company: the score (0 to 100) and its label (for example Strong), the four parts (fundamental "
         "and growth, valuation, quality, risk), the short- and long-term technical view, the main positives and negatives, and when it was calculated. "
         "Also called the Prism score, Prism rating or the advanced model. Gold plan; other plans get a message saying so.", SYM, get_finlit_prism, ["symbol"]),
    Tool("get_company_section", "Company page section", "One section of a company's FinLit page: " + "; ".join(f"{k}: {v}" for k, v in SECTIONS.items()) + ".",
         {**SYM, "section": {"type": "string", "enum": list(SECTIONS), "description": "Which section"}}, get_company_section, ["symbol", "section"]),
    BR.tool(),       # task #883: the brief has its own tool (it was the company_brief section, which the A8 coverage check could not see)
]

MINE = [
    Tool("get_my_portfolio", "My equity portfolio", "The shares in this member's own FinLit Equity portfolio, with the quantity they saved (if any) and FinLit's figures for each "
         "(price, day change, size, sector, score on their plan). Use it for any question about 'my portfolio', 'my shares' or 'my holdings'.", {}, get_my_portfolio),
    Tool("get_my_funds", "My mutual funds", "This member's own mutual fund portfolio on FinLit: the funds, units, value, and how the funds are spread and overlap, as their plan shows it.", {}, get_my_funds),
    Tool("get_my_watchlists", "My watchlists", "The names of this member's watchlists on FinLit and the companies in each.", {}, get_my_watchlists),
    Tool("get_my_past_chats", "My past chats", "This member's own past FinLit AI questions (Chat History): searched by words in the question, its "
         "company or subject, or the answer's key lines; with no words, the latest ones. Each with when it was asked.",
         {"query": {"type": "string", "maxLength": 100, "description": "Words to find, for example a company or a topic; empty for the latest questions."},
          "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8}}, get_my_past_chats),
    MX.tool(),       # task #769: exposure answers ("how much of my money is in companies whose profit fell", "which of my holdings depend on US sales")
]
# WRITER W1b (24 Dec 2026): the member's account tools. An outside writer never gets them (definitions(account=False)) and run_outside()
# refuses them: account data stays on FinLit's own server (ask/owndata.py).
ACCOUNT = frozenset(t.name for t in MINE)
# Fail closed (the coordinator, 24 Dec 2026): every tool is classed here by name, public or account. Only PUBLIC is offered to or run for an
# outside writer; a tool in neither class is neither offered nor run, and tests/test_writer_w1b.py fails until it is classed. Public means it
# reads only FinLit's shared data: what it returns is the same for every member on the same plan (the gateway reads as the member only for the
# plan's limits), never their lists, saved screens, alerts, notes, history or account. Checked route by route on 24 Dec 2026.
PUBLIC = frozenset({
    "get_batch_quotes", "get_bulk_block_deals", "get_company_brief", "get_company_card", "get_company_profile", "get_company_section",
    "get_data_freshness", "get_discovery", "get_earnings_calls", "get_etf", "get_fii_dii_flows", "get_finance_framework", "get_financials",
    "get_finlit_prism", "get_finlit_score", "get_fund_details", "get_global_links", "get_government_schemes", "get_india_economy",
    "get_insider_trades", "get_insights_and_blogs", "get_ipo_calendar", "get_market_overview", "get_market_series", "get_news_and_filings",
    "get_official_monthly_data", "get_price_history", "get_quarter_results", "get_ratios", "get_results_calendar", "get_sector_heat",
    "get_sector_history", "get_sector_pulse", "get_sector_rotation", "get_shareholding", "get_stock_quote", "get_superinvestors", "get_trade_policy",
    "get_unlisted_company", "get_world_analogs", "get_world_brief", "get_world_driver", "get_world_stories", "get_world_story", "list_etfs",
    "lookup_glossary", "portfolio_risk", "read_company_document", "read_finlit_page", "screen_by_finlit_score", "screen_shareholding",
    "screen_stocks", "search_company_filings", "search_documents", "search_funds", "search_stocks",
})
ACCOUNT_ARGS = {"portfolio_risk": "use_my_portfolio"}   # a tool's argument that reads the member's own lists: dropped and refused the same way
ACCOUNT_WORDS = {"portfolio_risk": ", or the member's own portfolio (use_my_portfolio: its saved quantities x latest prices)"}   # and its words
TOOLS: List[Tool] = [*PAGE, *P.TOOLS, *S.TOOLS, *H.TOOLS, *MCP_TOOLS, *MINE, TP.tool(), *R.TOOLS, SP.tool()]   # TP: trade policy (task #884; before the risk tools, whose place at the end is pinned); P: the other FinLit pages (task #218); S: Sector Pulse and Rotation (task #349); H: task #561; R: risk (task #563)
TOOLS.insert(TOOLS.index(S.TOOLS[-1]) + 1, F.TOOL)   # task #560: a company's filing history by period
TOOLS.insert(TOOLS.index(F.TOOL), DP.tool())          # task #615: search every kept document, before the filing history and the whole-document read
TOOLS.insert(TOOLS.index(F.TOOL) + 1, U.TOOL)         # task #806: unlisted companies, with the company tools (after the filing history)
TOOLS.insert(TOOLS.index(R.TOOLS[0]), __import__("finlit.schemes", fromlist=["tool"]).tool())   # task #825 (plan A6): central government schemes from official releases
TOOLS.insert(TOOLS.index(U.TOOL) + 1, IT.TOOL)        # task #842: insider and SAST trades, with the company tools (after the unlisted companies)
TOOLS.insert(TOOLS.index(IT.TOOL) + 1, AD.TOOL)       # task #842: official monthly data (GST, vehicles, fund flows), after them
TOOLS.insert(TOOLS.index(AD.TOOL) + 1, CC.tool())         # task #882: a company's earnings calls and their stored summaries, after the company tools (merged over main: after #842's insider and official-data tools)
BY_NAME: Dict[str, Tool] = {t.name: t for t in TOOLS}
BY_NAME.update(W.BY_NAME)        # Part 20: callable by name (a closed desk answers with its closed line); listed only while the desk is open
# What the panel says while a tool runs ("Reading RELIANCE's ratios…")
DOING = {"search_documents": "Searching the company documents", "search_stocks": "Finding the company", "get_stock_quote": "Reading the latest price", "get_batch_quotes": "Reading the latest prices",
         "get_company_profile": "Reading the company profile", "get_financials": "Reading the financial statements", "get_ratios": "Reading the ratios",
         "get_shareholding": "Reading the shareholding", "get_price_history": "Reading the price history", "get_finlit_score": "Reading FinLit Prism",
         "get_quarter_results": "Reading the results", "get_results_calendar": "Reading the results calendar", "screen_stocks": "Running the screener",
         "get_market_overview": "Reading the market overview", "get_fii_dii_flows": "Reading FII and DII flows", "get_ipo_calendar": "Reading the IPO calendar", "get_bulk_block_deals": "Reading NSE's bulk and block deals",
         "search_funds": "Finding the fund", "get_fund_details": "Reading the fund details", "list_etfs": "Reading the ETF list", "get_etf": "Reading the ETF",
         "get_data_freshness": "Checking how fresh the data is", "get_my_portfolio": "Reading your portfolio", "get_my_funds": "Reading your mutual funds",
         "get_my_watchlists": "Reading your watchlists", "get_my_past_chats": "Searching your past chats", "get_my_exposure": "Joining your holdings with FinLit's data", "get_company_card": "Reading the company page", "get_finlit_prism": "Reading FinLit Prism",
         "get_company_section": "Reading the company page", "get_company_brief": "Reading the company brief", **P.DOING, **S.DOING, **H.DOING, **R.DOING,
         "search_company_filings": "Reading the filing history", "get_government_schemes": "Reading the government schemes", "get_trade_policy": "Reading DGFT's trade-policy notices", CC.NAME: "Reading the earnings calls", **W.DOING, **U.DOING, **IT.DOING, **AD.DOING}   # task #560; task #882; Part 20: the Global Desk's tools


# The web, for what FinLit's data does not hold (founder, 18 Nov 2026: answer every question, as Claude does, in a few simple lines). Run by the provider;
# at most two searches an answer keeps it fast and its cost small, and the location makes results Indian first.
# Task #867 (point 4, the owner's member run of 20 Dec 2026): an answer cited "UltraTech presentation, via Multibagg". FinLit never takes a text, a
# table or a figure from a competitor, and never cites one: the web search never reads a competitor's site (one fixed list, so the tool list stays
# byte for byte the same for every question), and shape.competitors() takes any competitor credit or link out of every answer, whichever engine
# wrote it. Add a domain here (and its name to shape.COMPETITOR_NAMES) to keep another competitor out.
COMPETITOR_DOMAINS = ["multibagg.ai", "multibagg.com", "multibagg.in"]
# WRITER PR 2 (the coordinator, 26 Dec 2026): web search OFF for every outside writer. FinLit's Privacy notice tells the member that answers are
# built from FinLit's own data, filings and reports; a web search would also send the member's question to a search provider. Off in all three
# engines' tool lists (the other two engine modules); tests/test_writer_safety.py proves no web tool is ever offered.
WEB_ON = False
WEB_SEARCH = {"type": "web_search_20250305", "name": "web_search", "max_uses": 2,
              "user_location": {"type": "approximate", "country": "IN", "timezone": "Asia/Kolkata"}, "blocked_domains": COMPETITOR_DOMAINS}


def definitions(world: Optional[bool] = None, account: bool = True) -> List[Dict[str, Any]]:
    """The tool list sent to Claude: byte for byte the same for every question, member and plan, so the cached prompt prefix (tools come before
    the instructions) is one entry for all. FinLit's tools first, the web last. Task #349: the web search used to carry the question type's
    `allowed_domains` (task #253), which made one cache entry per type and re-sent the whole prefix uncached; the type's sites now go in the note
    with the question (routing.note), after the cached part.
    Global Desk Part 20 (task #649, D121): while the desk is open to the member (`world`, else the ask route's W.OPEN for this answer) the desk's
    seven tools come after FinLit's own and before the web; while it is closed they are not offered at all. Two fixed lists, two cache entries.
    WRITER W1b: `account=False` (every outside writer) offers only the PUBLIC tools (never ACCOUNT, never one not classed yet); still one fixed
    list for every member."""
    out: List[Dict[str, Any]] = []
    for t in TOOLS + (W.TOOLS if (W.OPEN.get() if world is None else world) else []):
        if not account and t.name not in PUBLIC:     # an account tool, or one not classed yet: never offered to the outside writer
            continue
        schema = t.listing()["inputSchema"]
        if not account and t.name in ACCOUNT_ARGS:
            schema = {**schema, "properties": {k: v for k, v in schema.get("properties", {}).items() if k != ACCOUNT_ARGS[t.name]}}
        words = DESCRIBE.get(t.name, t.description)
        if not account and t.name in ACCOUNT_WORDS:
            words = words.replace(ACCOUNT_WORDS[t.name], "")
        out.append({"name": t.name, "description": words, "input_schema": schema})
    if WEB_ON:
        out.append(dict(WEB_SEARCH))
    return out


def label(name: str, args: Dict[str, Any]) -> str:
    if name == "read_finlit_page":                       # task #614: which page
        return SP.label(args if isinstance(args, dict) else {})
    what = DOING.get(name, "Reading FinLit data")
    if name == "read_company_document" and isinstance(args, dict) and args.get("document") in P.DOC_KINDS:   # task #254: which document
        what = f"Reading the {P.DOC_KINDS[args['document']].lower()}"
    sym = args.get("symbol") if isinstance(args, dict) else None
    return f"{what} ({str(sym).upper()[:20]})" if isinstance(sym, str) and sym else what


REFUSED_OUTSIDE = {"text": "The member's own lists are not read for this answer.", "error": True}


async def run_outside(gw: Gateway, name: str, args: Any) -> Dict[str, Any]:
    """WRITER W1b: a tool call an outside writer asked for. Anything but a PUBLIC tool (and an argument that reads the member's lists) is refused
    without any read, as a second guard behind the list (definitions(account=False)); anything else is run() as usual."""
    if name not in PUBLIC or (name in ACCOUNT_ARGS and isinstance(args, dict) and args.get(ACCOUNT_ARGS[name])):
        return dict(REFUSED_OUTSIDE)
    return await run(gw, name, args)


async def run(gw: Gateway, name: str, args: Any) -> Dict[str, Any]:
    """One tool call -> the tool_result content for Claude: the figures with their source and date, or a plain-words error (is_error)."""
    tool = BY_NAME.get(name)
    if tool is None:
        return {"text": f"There is no tool called {name[:60]}.", "error": True}
    if not isinstance(args, dict):
        return {"text": "The arguments must be an object.", "error": True}
    try:
        clean, notes = validate(args, tool.listing()["inputSchema"])
        out = await asyncio.wait_for(tool.handler(gw, clean), timeout=P.TIMEOUTS.get(name, 20))
        env = envelope(name, out, notes, RESULT_CAP)
    except ArgError as e:
        return {"text": f"Invalid arguments: {e}", "error": True}
    except ToolError as e:
        return {"text": str(e), "error": True}
    except asyncio.TimeoutError:
        return {"text": "The data service took too long to answer.", "error": True}
    except Exception:      # a fault inside one route must not end the answer: the model is told, and says it could not read it
        import logging
        logging.getLogger("finlit.ask").exception("ask tool %s failed", name)
        return {"text": "This data could not be read just now.", "error": True}
    env.pop("disclaimer", None)      # the answer carries the disclaimer once; it need not be repeated in every tool result
    text = json.dumps(env, separators=(",", ":"), ensure_ascii=False, default=str)
    for a, b in FOR_MEMBER:
        text = text.replace(a, b)
    return {"text": text, "error": False}
