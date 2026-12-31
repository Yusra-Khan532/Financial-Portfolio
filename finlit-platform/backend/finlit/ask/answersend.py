"""Sends the answer document beside the text (ANSWER-PRESENTATION.md, 5.7): one `doc` event just before `done`, on whichever path the answer
took (the writer, an answer card, FinLit's own data, a same-day replay), because it is added to the stream and not to each path. Behind the
switch of the new answers (ask/explainswitch.py): off, the response is handed back untouched, so every byte is as it was.

The document is filled while the text is written, from the member's own reads (their plan applies). It never delays an answer by more than
WAIT_SECONDS, and a document that cannot be filled or has a fault is simply not sent: the text stands alone, as today."""
from __future__ import annotations

import asyncio
import contextvars
import copy
import json
import logging
import re
from typing import (
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Dict,
    FrozenSet,
    List,
    Optional,
    Sequence,
    Tuple,
)

from starlette.responses import StreamingResponse

from . import (
    answerabout,
    answeradvice,
    answercalc,
    answercompare,
    answerconcept,
    answerdebt,
    answerdoc,
    answeremissions,
    answerfacts,
    answerfill,
    answerfund,
    answergate,
    answerheld,
    answerholders,
    answerlenders,
    answermeasure,
    answermix,
    answermove,
    answernone,
    answerpass,
    answerpeers,
    answerplan,
    answerrank,
    answerseries,
    answerreport,
    answerrsi,
    answersaid,
    answersector,
    answersplit,
    answertopic,
    answervalue,
    answerwhy,
    companies,
    nodata,
    companywords,
    explainswitch,
    reasons,
    routing,
)

log = logging.getLogger("finlit.ask")
FILLED = ("report", "management", "measure", "advice", "concept", "results", "comparison", "overview", "change", "lately", "move", "valuation", "holders", "sector", "held", "peers")
# held (27 Dec 2026, the coordinator): "why did it move" waits until its Nifty line is proven on the stored index. Off, the text answers alone.
MOVE_ON = False
READ_SECONDS = 8.0         # the document's reads, from the start of the answer
WAIT_SECONDS = 1.5         # the longest a finished answer waits for its document
# answers that are no answer to the question: a question back, a fixed refusal, the guard's reply, facts about the member
NO_DOC = frozenset({"guard", "refusal", "fixed", "clarify", "facts"})


KIND_OF = {"Banks": "bank", "Finance": "nbfc"}     # NSE industries whose results are read as a lender's (ask/cards.LENDER_INDUSTRIES)


# The company's own words, on since the reader passed the coordinator's tests (27 Dec 2026): quoted only when FinLit's own figure went the same
# way against the same quarter (answerfill.own_words).
QUOTES_ON = True


async def next_results(pool: Any, sym: str) -> Optional[str]:
    """The company's next results date on the exchange's calendar, or None (none given yet, or not readable)."""
    from ..calendars import SOURCE_RESULTS, today_ist
    if pool is None:
        return None
    try:
        async with pool.acquire() as conn:
            d = await conn.fetchval("SELECT min(item_date) FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 AND item_date >= $3",
                                    sym, SOURCE_RESULTS, today_ist())
        return d.isoformat() if d else None
    except Exception as e:                                 # noqa: BLE001 (the date is an extra: the document stands without it)
        log.info("ask: no next results date for %s (%s)", sym, type(e).__name__)
        return None


async def build(gw: Any, question: str, page_symbol: Optional[str] = None, pool: Any = None, levels: Sequence[str] = ("free",),
                tier: str = "gold", showcase: Sequence[str] = (), page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The question's document (_build), with an old name the question uses named once beside the company's own."""
    return _renamed(await _build(gw, question, page_symbol, pool, levels, tier, showcase, page), question)


def _row_first(question: str) -> bool:
    from .askedas import row_first
    from .ladder import branch_rules
    return branch_rules() and row_first(question)


def _renamed(doc: Optional[Dict[str, Any]], question: str) -> Optional[Dict[str, Any]]:
    """"Eternal, the former Zomato, trades at ...": the old name asked about stands in line one, once; before a possessive as a sentence of its own,
    and in the scope where line one has no room or uses the old name for something it still means (its app)."""
    olds = companies.former(question)
    if not doc or not olds:
        return doc
    blocks, sym = [dict(b) for b in doc.get("blocks") or []], next(iter(olds))
    line = next((b for b in blocks if b.get("kind") == "verdict"), None)
    scope = next((b for b in blocks if b.get("kind") == "scope"), None)
    now, old = _name(None, sym, sym), olds[sym]
    if not line or not scope or now not in str(line.get("text")):
        return doc
    text = str(line["text"])
    if old not in text:
        put = re.sub(rf"\b{now}(?= [a-z])", f"{now}, the former {old},", text, count=1) if re.search(rf"\b{now}(?= [a-z])", text) else f"{old} is now called {now}. {text}"
        if answerdoc.words_in(put, doc.get("cells") or {}) <= answerfill.VERDICT_WORDS:
            line["text"] = put
            return {**doc, "blocks": blocks}
    told = f"{now} is the company that was called {old}. {scope['text']}"
    if answerdoc.words_in(told, doc.get("cells") or {}) <= answerfill.VERDICT_WORDS:
        scope["text"] = told
    return {**doc, "blocks": blocks}


async def _build(gw: Any, question: str, page_symbol: Optional[str] = None, pool: Any = None, levels: Sequence[str] = ("free",),
                 tier: str = "gold", showcase: Sequence[str] = (), page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The question's document, or None: its type has no filler yet, it names no company on FinLit's list or more than three, or a read failed.
    `tier`, `showcase`: the member's access tier and the companies open to everyone, for the line on what the plan leaves out (answergate); what the
    plan leaves out is already gone from every read."""
    seen: List[Dict[str, Any]] = []
    whole = tier in ("gold", "all")                        # the access tier (auth/entitlements.TIER_OF), or "all" for an administrator who sees every plan's

    async def one(*a: Any, **k: Any) -> Dict[str, Any]:
        c = await _company(*a, **k)
        c["shut"], c["more"] = not whole and c["symbol"] not in showcase, not whole and bool(c.get("more"))
        c["reasoned"] = c["more"] and bool(c.get("reasoned"))          # the words go only where the line on the plan stands in their place
        if c["shut"] and _store(gw) is not None and k.get("ratios") and k.get("more") in ("valuation", "advice", "dividends"):          # what a plan line may promise of this company
            c["kept"], c["paid_years"] = await _kept_ratios(gw, c)
        seen.append(c)
        return c
    named = [s.upper() for s in await companies.named_in(gw, question, answercompare.MOST + 1)]
    if not named and not page_symbol and _row_first(question):
        return None                                        # a held row's own question or a listed wording: the row's document, made later
    split = ""
    if companies.demerger_note(question):                  # one name, two listed companies since a demerger: both, whichever the list matched
        _, listed = await companies.load(gw)
        both = [s for name in companies.DEMERGED if f" {name} " in f" {companies.norm(question)} " for s in companies.alias_symbols(companies.ALIASES[name])]
        named += [s for s in both if s in listed and s not in named]
        split = "Tata Motors split in two: cars and Jaguar Land Rover (Tata Motors PV) and trucks (Tata Motors CV)."
        if "TMCV" in named and set(named) <= set(both) and not re.search(r"\b(?:compar\w+|both|versus|vs|two)\b", question, re.I):
            # the name alone is the company that carries it, and its scope names the other: asked again by the name that says so, it is one company
            doc = await build(gw, re.sub(r"\btata motors\b", MEANT["TMCV"], question, flags=re.I), page_symbol, pool, levels, tier, showcase)
            if doc:
                return doc
    # a fund, two funds' overlap, the funds that hold the page's stock, an ETF's price: before the company routes, which read "HDFC Flexi Cap"
    # as HDFC Bank. No document from it: none at all, never a company's
    # `page`: the page the member asks from, so "this fund" on /funds/<code> is that fund; "which funds hold Titan" is Titan's, named or the page's
    ask = answerfund.asked(question, named[0] if len(named) == 1 else page_symbol, page)
    if ask:
        doc = await answerfund.build(gw, pool, ask, question, page_symbol, levels, page=page)
        return _sent(doc, "fund document")
    if not named:                                          # a sum, or a figure read again and again: no company is in it
        doc = await _worked(gw, question, page_symbol)
        if doc:
            return doc
    if len(named) == 1 and answercalc.valued(question):    # "build a DCF for X": the sum on made-up figures, never a value for X
        doc = answercalc.document(question, _name(None, named[0], await _listed(gw, named[0])))
        return _sent(doc, "worked document")
    if len(named) >= 2 and answermix.kind(question):        # the member's own mix (C3.1 to C3.3, B3): a private document, never to the word writer
        doc = await _mix(gw, named, question, levels, whole)
        return _sent(doc, "mix document")
    # the one company named may be a REIT itself, on the list like any other: "what is a REIT, and how do Embassy's payouts compare?"
    trust = len(named) == 1 and answertopic.asked(question) == "reit" and re.search(r"\bREIT\b|\btrust\b", str(await _listed(gw, named[0]) or ""), re.I)
    if answertopic.asked(question) and (not named or trust):          # crude oil, small companies' risks, a REIT: FinLit's own Learn pages answer it
        if answertopic.asked(question) == "rural":
            doc = answertopic.rural(await _calls(pool, [s for s, _ in answertopic.RURAL]), tuple(levels))
        else:
            series = await _series(gw, answertopic.asked(question))
            doc = await asyncio.to_thread(answertopic.topic, question, tuple(levels), series)
            if doc and not whole and "paid" not in levels:
                doc = answergate.beside(doc, await asyncio.to_thread(answertopic.topic, question, ("free", "paid"), series))
        return _sent(doc, "market document")
    if not named and answersector.asked(question):         # "explain the defence sector": FinLit's own deep report on it
        doc = await asyncio.to_thread(answersector.sector, question, tuple(levels))
        if doc and not whole and "paid" not in levels:
            doc = answergate.beside(doc, await asyncio.to_thread(answersector.sector, question, ("free", "paid")))
        return _sent(doc, "sector document")
    if not named and answerdebt.asked(question):           # "which Nifty 50 companies cut their debt the most over three years?"
        return await _debts(gw, pool, question)
    if not named and answerrank.asked(question):           # "the five largest private banks and how their latest results compare"
        return await _ranked(gw, pool, question)
    held = answerholders.asked(question) if len(named) < 2 else None
    plan = answerplan.plan(question, ["company"] if named or page_symbol else [], named=len(named))
    if held and (named or page_symbol) and (plan is None or plan["type"] in ("measure", "change", "figure", "overview")):
        plan = {"type": "holders", "blocks": (), "sides": ("", "")}
    if plan and plan["type"] == "comparison" and len(named) == 1 and _PEERS.search(question) and answercompare.asked_topics(question) == [answercompare.GROUPS[3]]:
        plan = {**plan, "type": "valuation"}               # "is it expensive beside its peers": one company, its price
    if len(named) < 2 and answernone.asks_estimates(question) and (named or (page_symbol and answerfacts.page_meant(question))):          # not held, with what is: the newest quarter and its own guidance
        sym = named[0] if named else await _page_company(gw, page_symbol)
        doc = None
        if sym:
            c, claims = await asyncio.gather(one(gw, sym, pool, levels=levels), _claims(gw, sym))
            doc = answernone.estimates({**c, "claims": claims}, question)
        return _sent(answergate.closed(answersplit.told(doc, sym), answergate.parts("figure", seen)), f"estimates document for {sym}")
    if len(named) < 2 and (named or page_symbol) and answeremissions.asked(question) and (named or answerfacts.page_meant(question)):          # Scope 1 and 2, from its own annual report
        sym = named[0] if named else await _page_company(gw, page_symbol)
        rows = await _emitted(pool, sym) if sym else []
        doc = answeremissions.emissions(sym, _name(None, sym, await _listed(gw, sym)), rows, question) if rows else None
        if doc:
            return _sent(answersplit.told(doc, sym), f"emissions document for {sym}")
    if (named or page_symbol) and answerplan.not_held(question, len(named)):
        return None
    if len(named) < 2 and (named or page_symbol) and answerrsi.asked(question) and (named or answerfacts.page_meant(question)):          # "what is the RSI of X": the figure its report holds
        sym = named[0] if named else await _page_company(gw, page_symbol)
        if sym:
            prices, stock = await asyncio.gather(_read(gw, f"/api/stocks/{sym}/price-1Y", "The price history"), _read(gw, f"/api/stocks/{sym}", f"The company {sym}"))
            name = _name(stock, sym, await _listed(gw, sym))
            doc = answerrsi.rsi_of(sym, name, prices)
            if doc is None and not whole and sym not in showcase and (_store(gw) is None or await _kept_rsi(gw, sym)):          # another plan's only where its report has one
                doc = answerrsi.shut(sym, name, prices)
            return _sent(doc, f"RSI document for {sym}", listed=False)
    if len(named) < 2 and (named or page_symbol) and answerpass.asked(question) and (named or answerfacts.page_meant(question)):          # how a metal's price reaches its margin
        sym = named[0] if named else await _page_company(gw, page_symbol)
        if sym:
            c, macro, parts = await asyncio.gather(one(gw, sym, pool, levels=levels), _read(gw, "/api/macro", "The India economy page"), _read(gw, f"/api/company-mix/{sym}", f"The revenue mix of {sym}"))
            doc = answerpass.tell(c, question, macro, answerfacts.main_part(parts))
            doc = answergate.closed(answersplit.told(doc, sym), answergate.parts("measure", seen)) if doc else None
            if doc:
                return _sent(doc, f"material price document for {sym}")
    beside = answerpeers.asked(question) if len(named) < 2 and (named or page_symbol) else None
    if beside:                                             # the growth its price counts on; whether it gains on its peers
        plan = {"type": "peers", "blocks": (), "sides": ("", "")}
    behind = answerheld.asked(question) if not beside and len(named) < 2 and (named or page_symbol) else None
    if behind and plan and plan["type"] not in ("figure", "change", *(("comparison", "measure") if behind == "turned" else ())):
        behind = None
    if behind and not answerplan.elsewhere(question):      # what makes its ROE, how long customers take to pay, its cash, how it earns
        plan = {"type": "held", "blocks": (), "sides": ("", "")}
    # what the management said (ask/answersaid.py, task #938): asked() widens the planner's "management" to capex funding, volume or price, share;
    # a question the plan gives to results, overview, advice or measure stays theirs
    if len(named) < 2 and (named or page_symbol) and (plan is None or plan["type"] == "management") and answersaid.asked(question):
        plan = {"type": "management", "blocks": (), "sides": ("", "")}
    fact = answerfacts.asked(question) if len(named) == 1 or (not named and page_symbol and answerfacts.page_meant(question)) else None
    if fact:                                               # one company's facts (its segments, dates, risks, auditor ...): their own document
        doc = await _facts(gw, pool, named, page_symbol, question, fact, levels, tier, one)
        if doc:
            return doc
    if plan is None or len(named) > answercompare.MOST or plan["type"] not in FILLED or (plan["type"] == "move" and not (MOVE_ON and named)):
        return None
    page = ""
    if page_symbol and not (named and plan["type"] != "comparison") and len(named) < 2 and (beside or _PAGE_S.search(question) or _THE_ONE.search(question) or not routing.off_company(question)):
        # the page's company as FinLit's own list writes it: what the browser sent never becomes part of an address
        page = await _page_company(gw, page_symbol)
    syms = [page] * bool(page and page not in named) + named
    if plan["type"] == "concept":
        doc = await _bases(gw, named[0], question) if len(named) == 1 else (await _earns(gw, question, levels) if answerplan.earns(question) else await _idea(gw, question)) if not named else None
    elif plan["type"] == "move":
        doc = await _moved(gw, syms[0], question) if len(syms) == 1 else None
    elif plan["type"] == "report":
        doc = None
        if len(syms) == 1:
            c = await one(gw, syms[0], pool, levels=levels)
            if (answerreport.topic(question) or ("",))[0] == "us":          # the rupees a dollar brought: checked against the published rate
                c["fx"] = ((await _read(gw, "/api/macro/usdinr/daily", "The rupee's daily rate", {"years": 2})) or {}).get("rows")
            doc = answerreport.company(c, question)
            if doc is None and "paid" not in levels:       # a Gold member gets it: this one gets what is open to them, and the line on what Gold adds
                whole = await asyncio.to_thread(_words, syms[0], ("free", "paid"))
                doc = answerreport.open_part(c, question) if answerreport.company({**c, "words": whole}, question) else None
    elif plan["type"] == "management":                     # what the management said (ask/answersaid.py, task #938)
        doc = await answersaid.build(gw, pool, syms[0], question, levels, one) if len(syms) == 1 else None
    elif plan["type"] == "held":
        doc = answerheld.make(behind or "", await one(gw, syms[0], pool, ratios=True, levels=levels), levels, question) if len(syms) == 1 else None
    elif plan["type"] == "holders":
        doc = None
        if len(syms) == 1:
            c = await one(gw, syms[0], pool, ratios=held == "dividends", more=held or "", levels=levels)
            doc = answerholders.dividends(c, question) if held == "dividends" else answerholders.holders(c, question)
    elif plan["type"] == "valuation":
        doc = None
        if len(syms) == 1:
            c = await one(gw, syms[0], pool, ratios=True, more="valuation", levels=levels)
            c["names"] = await _near(gw, c["peers"])
            doc = answervalue.value(c, question)
    elif plan["type"] == "peers":
        doc = None
        if len(syms) == 1:
            c = await one(gw, syms[0], pool, ratios=beside == "priced", more="peers" if beside == "gaining" else "", levels=levels)
            c["names"] = await _near(gw, c["peers"])
            doc = answerpeers.priced(c) if beside == "priced" else answerpeers.gaining(c)
    elif plan["type"] == "measure" and syms:
        by_peers = len(syms) == 1 and bool(_PEERS.search(question))
        who = await asyncio.gather(*(one(gw, s, pool, ratios=True, more="peers" if by_peers else "", levels=levels) for s in syms))
        if by_peers:                                       # "how does its margin compare with its peers": theirs, each from its own page
            near = await _near(gw, who[0]["peers"])
            near = {s: n for s, n in list(near.items())[:answerpeers.MOST] if s != syms[0]}
            got = await asyncio.gather(*(_read(gw, f"/api/stocks/{s}/ratios", "The ratios") for s in near))
            who[0]["near"] = {s: (n, r) for (s, n), r in zip(near.items(), got, strict=True)}
        # a lender's margin is another measure: two companies then get the whole comparison, one keeps its plain answer
        doc = answermeasure.measure(who, question) or (answercompare.compare(who, question, {w["symbol"]: w["next"] for w in who if w["next"]}, split) if len(who) > 1 else None)
    elif len(syms) > 1 and (plan["type"] in ("results", "comparison") or split):
        who = await asyncio.gather(*(one(gw, s, pool, ratios=True, levels=levels) for s in syms))
        # beside another company, members mean the carmaker: the truck maker is told in one part under the table
        aside = next((w for w in who if w["symbol"] == "TMCV"), None) if split and len(who) > 2 else None
        who = [w for w in who if w is not aside]
        doc = answercompare.compare(who, question, {w["symbol"]: w["next"] for w in who if w["next"]}, split, aside)
    elif len(syms) == 1 and plan["type"] in ("overview", "change", "lately", "advice"):
        c = await one(gw, syms[0], pool, ratios=True, more=plan["type"], levels=levels)
        if plan["type"] == "overview" and answerabout.asks_source(question):
            path = f"/api/company-mix/{syms[0]}"
            c["main"] = {**answerfacts.main_part(await _read(gw, path, f"The revenue mix of {syms[0]}")), "broke": _broke(path)}
        doc = answeradvice.advice(c, question) if plan["type"] == "advice" else answerabout.change(c) if plan["type"] == "change" else answerabout.overview(c, plan["sides"]) if plan["type"] == "overview" else \
            answerabout.lately(c, _today().isoformat(), question, c["prices"])
    elif len(syms) == 1 and plan["type"] == "results":
        c = await one(gw, syms[0], pool, quote=question, levels=levels)
        doc = answerfill.results(c["symbol"], c["name"], c["fin"], c["registry"], question, c["lender"], plan["sides"], c["next"], c["said"], c["words"], inside=True)
    else:
        return None
    if doc and len(syms) == 1:
        doc = answersplit.told(doc, syms[0])
    doc = answergate.closed(answergate.unsaid(doc, [w for w in seen if w["symbol"] in syms]), answergate.parts(plan["type"], sorted(seen, key=lambda w: syms.index(w["symbol"]) if w["symbol"] in syms else len(syms)),          # the question's order, whichever was read first
                                               dividends=held == "dividends" and plan["type"] == "holders" and not answergate.payout_shown(doc)))
    return _sent(doc, f"{plan['type']} document for {', '.join(syms)}")


_PAGE_S = re.compile(r"^what (?:is|are) the (?:dividend yield|dividend history|payout history)\b(?!.*\b(?:companies|stocks|index|nifty|average|good)\b)", re.I)          # on a company's page, that company's
_THE_ONE = re.compile(r"\bthe (?:bank|company|lender|insurer|firm|stock)(?:'s|\u2019s)\s", re.I)          # "the bank's credit cost trend": the page's bank
_PEERS = re.compile(r"\b(?:peers?|rivals?|competitors?|its (?:sector|industry))\b", re.I)


def _sent(doc: Optional[Dict[str, Any]], what: str, listed: bool = True) -> Optional[Dict[str, Any]]:
    """The one way a document leaves: within its length (answerdoc.fitted: never dropped for a word too many), checked, with its sources; None,
    and why in the log, when a check fails."""
    if not doc:
        return None
    doc = answerdoc.fitted(doc)
    answerdoc.short_claims(doc.get("blocks") or [], doc.get("cells") or {})          # a long name in a point: parted, not a document lost
    faults = answerdoc.validate(doc)
    if faults:
        log.warning("ask: the %s is not sent: %s", what, "; ".join(faults[:3]))
        return None
    return answerdoc.with_sources(doc) if listed else doc


async def _page_company(gw: Any, page_symbol: Optional[str]) -> str:
    """The page's company as FinLit's own list writes it, "" when it is not on it: what the browser sent never becomes part of an address."""
    _, known = await companies.load(gw)
    sent = str(page_symbol or "").upper()
    return next((s for s in known if s.upper() == sent), "")


async def _near(gw: Any, peers: Any) -> Dict[str, str]:
    """The names of the companies its report compares it with, as FinLit's list writes them."""
    near = [str(s) for s in ((peers or {}).get("figures") or {})]
    return {s: _name(None, s, n) for s, (_, n) in (await companies.names_of(gw, near)).items()} if near else {}


async def _debts(gw: Any, pool: Any, question: str) -> Optional[Dict[str, Any]]:
    ask = answerdebt.asked(question) or {}
    try:
        doc = answerdebt.ranked(ask, *await answerdebt.read(gw, pool, ask))
    except Exception as e:                                 # noqa: BLE001 (the question then keeps its plain answer)
        log.info("ask: the ranking by borrowings is not made (%s)", type(e).__name__)
        return None
    return _sent(doc, "ranking by borrowings", listed=False)


async def _ranked(gw: Any, pool: Any, question: str) -> Optional[Dict[str, Any]]:
    ask = answerrank.asked(question)
    try:
        rows, end = await answerrank.read(gw, pool, ask or {})
        more: Dict[str, Dict[str, Any]] = {}
        if rows and (ask or {}).get("also"):               # the ratios asked beside the results, each from the company's own page
            syms = [str(r["symbol"]).upper() for r in sorted((r for r in rows if str(r.get("periodEnd"))[:10] == end), key=lambda r: -(r.get("marketCap") or 0))[:(ask or {})["n"]]]
            got = await asyncio.gather(*(_read(gw, f"/api/stocks/{s}/ratios", "The ratios") for s in syms), *(_read(gw, f"/api/kpi-registry/company/{s}", "The KPI registry") for s in syms))
            more = {s: {"ratios": got[i], "registry": answerlenders.checked(s, got[len(syms) + i])} for i, s in enumerate(syms)}
        doc = answerrank.rank(ask or {}, rows, end, more) if rows else None
    except Exception as e:                                 # noqa: BLE001 (the question then keeps its plain answer)
        log.info("ask: the ranked answer is not made (%s)", type(e).__name__)
        return None
    return _sent(doc, "ranked document", listed=False)


async def _placed(gw: Any, sym: str, report: str) -> Dict[str, Any]:
    """The NSE levels of a company whose classification was not read: from its page's profile, then from NSE's own list by symbol, with the industry
    report FinLit lists it in as the finest level where that sits inside its NSE industry (finlit/taxonomy.py checks that)."""
    from ..taxonomy import classify
    p = ((await _read(gw, f"/api/stocks/{sym}", f"The company {sym}")) or {}).get("profile") or {}
    got = classify(sym, p.get("subIndustry"), p.get("industry"), p.get("sector"))
    return got if got.get("basic_industry") or not report else classify(sym, report, p.get("industry"), p.get("sector"))


async def _mix(gw: Any, named: Sequence[str], question: str, levels: Sequence[str], whole: bool = True) -> Optional[Dict[str, Any]]:
    """Each company of the member's mix as answermix reads it: its name on FinLit's list, its NSE classification and its ratios (market value,
    return on equity, debt against equity); a company whose ratios are not read is left out. `whole`: whether the plan opens every section."""
    await companies.load(gw)

    async def one(sym: str) -> Optional[Dict[str, Any]]:
        cls, rat = await asyncio.gather(_read(gw, f"/api/taxonomy/company/{sym}", "The classification"), _read(gw, f"/api/stocks/{sym}/ratios", "The ratios"))
        if not isinstance(rat, dict):
            return None
        latest = rat.get("latest") or {}
        num = lambda k: (latest.get(k) or {}).get("value") if isinstance((latest.get(k) or {}).get("value"), (int, float)) else None   # noqa: E731
        said = (await asyncio.to_thread(_words, sym, ("free", "paid"))).get("does") or {}
        c = cls if isinstance(cls, dict) and cls.get("sector") else await _placed(gw, sym, str(said.get("report") or ""))
        words = await asyncio.to_thread(_words, sym, levels)
        does = words.get("does") or words.get("makes") or await asyncio.to_thread(companywords.one_of_several, sym, levels)
        return {"symbol": sym, "name": _name(None, sym, await _listed(gw, sym)), "does": does, "sector": c.get("sector"), "industry": c.get("industry"),
                "basic_industry": c.get("basic_industry"), "market_cap": num("market_cap"), "roe": num("roe"), "debt_to_equity": num("debt_to_equity"),
                "report": str((rat.get("meta") or {}).get("generatedAt") or "")[:10] or None}
    held = [h for h in await asyncio.gather(*(one(s) for s in named[:answermix.MOST])) if h]
    doc = answermix.mix(question, held, levels)
    return answergate.beside(doc, answermix.mix(question, held, ("free", "paid"))) if doc and not whole and "paid" not in levels else doc


def _today() -> Any:
    from ..calendars import today_ist
    return today_ist()


# what became of each read while this answer was made: "held", "none" (FinLit has nothing there, or the plan closes it) or "broke". "Doesn't hold"
# and "couldn't read" are said only of what was looked for (answernone)
READS: "contextvars.ContextVar[Optional[Dict[str, str]]]" = contextvars.ContextVar("ask_answer_reads", default=None)
_FOUND_NOTHING = re.compile(r"was not found in FinLit's data|not included in this member's plan|part of a paid FinLit plan|not accepted", re.I)


def _note(what: str, got: Any) -> None:
    """`got`: what the read gave, or the exception that ended it."""
    held = READS.get()
    if held is not None:
        held[what] = ("none" if _FOUND_NOTHING.search(str(got)) else "broke") if isinstance(got, BaseException) else "held" if got else "none"


def _broke(what: str) -> bool:
    return (READS.get() or {}).get(what) == "broke"


async def _read(gw: Any, path: str, subject: str, params: Optional[Dict[str, Any]] = None) -> Any:
    """One of FinLit's own reads, or None: a part not read is left out."""
    try:
        got = await (gw.json(path, params, subject=subject) if params else gw.json(path, subject=subject))
        _note(path, got)
        return got
    except Exception as e:                                 # noqa: BLE001
        _note(path, e)
        return None


_STORE_ASKS = frozenset({"dates", "pay", "risks", "redflags", *answerfacts.ASKS})       # what needs FinLit's own documents and filings, not a route


async def _kpi_block(pool: Any, sym: str) -> Optional[Dict[str, Any]]:
    """The company's block of FinLit's KPI registry (kpireg.service.company_table), or None when it cannot be read: the plain path answers."""
    from ..kpireg import service as KS
    if pool is None:
        return None
    try:
        async with pool.acquire() as conn:
            got = await KS.company_table(conn, sym)
            _note("kpi", None)                             # looked for; each measure it holds is noted by its own name
            for k, cells in (((got or {}).get("company") or {}).get("kpis") or {}).items():
                if cells:
                    _note(f"kpi:{k}", cells)
            return got
    except Exception as e:                                 # noqa: BLE001 (the plain path answers)
        _note("kpi", e)
        log.warning("ask: the KPI registry block of %s is not read", sym, exc_info=True)
        return None


async def _facts_store(pool: Any, sym: str, fact: str) -> Optional[Dict[str, Any]]:
    """The company's documents and filings an answer of answerfacts reads: its newest checked annual report, results filing and call (each
    with its pages' text), its exchange filings of the last two years, the first day FinLit holds a filing of it, the last day filings were
    read, and its results calendar. None when they cannot be read: the answer is then left to the plain path, never "not read"."""
    from datetime import timedelta

    from ..calendars import SOURCE_RESULTS, today_ist
    from ..myinvest.week import FILING_SOURCE
    if pool is None:
        return None

    def js(v: Any, empty: Any) -> Any:
        return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))
    today, out = today_ist(), {}
    try:
        async with pool.acquire() as conn:
            for key, kind in (("annual", "Annual report"), ("results", "Results filing"), ("call", "Call transcript")):
                r = await conn.fetchrow("SELECT a.link, a.filed, a.article, d.pages FROM doc_articles a JOIN document_pages d ON d.link = a.link "
                                        "WHERE a.symbol = $1 AND a.kind = $2 AND a.status = 'ok' AND a.filed IS NOT NULL ORDER BY a.filed DESC LIMIT 1", sym, kind)
                out[key] = {"kind": kind, "filed": r["filed"].isoformat(), "link": r["link"], "article": js(r["article"], {}), "pages": js(r["pages"], [])} if r else None
            rows = await conn.fetch("SELECT item_date, title, line, category, lead, link FROM feed_items WHERE symbol = $1 AND source = $2 AND item_date BETWEEN $3 AND $4 "
                                    "ORDER BY item_date DESC, id DESC LIMIT 400", sym, FILING_SOURCE, today - timedelta(days=730), today)
            out["filings"] = [dict(x) for x in rows]
            out["filings_since"] = await conn.fetchval("SELECT min(item_date) FROM feed_items WHERE symbol = $1 AND source = $2", sym, FILING_SOURCE)
            out["filed_to"] = await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE auto AND source = $1 AND item_date BETWEEN $2 AND $3",
                                                  FILING_SOURCE, today - timedelta(days=30), today)
            if fact == "dates":
                out["calendar"] = [x["item_date"] for x in await conn.fetch("SELECT DISTINCT item_date FROM feed_items WHERE kind = 'result' AND symbol = $1 "
                                                                              "AND source = $2 AND item_date >= $3", sym, SOURCE_RESULTS, today - timedelta(days=400))]
    except Exception as e:                                 # noqa: BLE001 (the question then keeps its plain answer)
        log.info("ask: the documents of %s are not read (%s)", sym, type(e).__name__)
        _note("documents", e)
        return None
    _note("documents", out)
    return out


GROUP_TOP = 10                                             # the ten largest by market value in the basic industry (and the company asked about)
GROUP_AT_ONCE = 3                                          # at most three of those reads at a time, on the 2 GB server
GROUP_KEEP_S = 86400                                       # the group's figures are kept a day in the shared cache, by basic industry
GROUP_KEY = "ask:facts:group:v2:"                         # public figures only: no person and no plan in it (the financials route is the same for every plan)


def _from_page(events: Any) -> Dict[str, Any]:
    """The company's notices to the exchange as its own page lists them (`announcements`), in the shape of the filings feed: with the oldest day in the
    list and the day the page's report was made, up to which they are known. {} when it lists none, or that day is not given."""
    from datetime import date

    from ..filing_lines import line_of, subject_of
    from .answerwhy import moment
    body = events if isinstance(events, dict) else {}
    made, _ = moment((body.get("meta") or {}).get("generatedAt"))
    rows = []
    for f in body.get("announcements") or []:
        day = str((f or {}).get("date") or "")[:10]
        if not answerdoc.day(day) or not str(f.get("link") or "").startswith("https://"):
            continue
        cat, title = str(f.get("category") or ""), str(f.get("description") or f.get("category") or "")
        rows.append({"item_date": date.fromisoformat(day), "title": subject_of(title, cat) or cat, "category": cat, "lead": None, "link": f["link"], "line": line_of(cat, title)[0]})
    if not rows or made is None:
        return {}
    rows.sort(key=lambda r: r["item_date"], reverse=True)
    return {"filings": rows, "filings_since": rows[-1]["item_date"], "filed_to": max(made, rows[0]["item_date"]), "headings": True}


def _redis(gw: Any) -> Any:
    return getattr(getattr(getattr(getattr(gw, "app", None), "state", None), "store", None), "redis", None)


def _store(gw: Any) -> Any:
    return getattr(getattr(getattr(gw, "app", None), "state", None), "store", None)


# What a plan line may promise (the coordinator, 29 Dec 2026): the server looks in the stored report itself, on the basis the page reads, and says
# only whether the part is there; no figure of it reaches the answer. The website's app always has its store; a reader made without one leaves
# the line as the page names it. True: held. False: looked, and it is not there. None: could not be found out.
async def _stored_part(gw: Any, sym: str, section: str) -> Optional[Dict[str, Any]]:
    store = _store(gw)
    if store is None:
        return None
    try:
        hit = await store.get_section(sym, "consolidated", section)
        got = json.loads(bytes(hit[0]) if not isinstance(hit[0], str) else hit[0]) if hit else None
        return got if isinstance(got, dict) else None
    except Exception as e:                                 # noqa: BLE001 (nothing is promised then)
        log.info("ask: whether %s of %s is held is not known (%s)", section, sym, type(e).__name__)
        return None


async def _kept_ratios(gw: Any, c: Dict[str, Any]) -> Tuple[Dict[str, Optional[bool]], Optional[FrozenSet[str]]]:
    """Whether the past years' P/E and parts of the profit paid out are held, and the years that have the latter: by the very answers a plan that
    opens them would get."""
    whole = await _stored_part(gw, c["symbol"], "ratios")
    if whole is None:
        return {"pe": None, "payout": None}, None
    open_ = {**c, "ratios": whole, "shut": False}
    paid = answerholders.dividends({k: v for k, v in open_.items() if k != "paid_years"}) if c.get("events") else None
    mine = answerholders.dividends({**c, "paid_years": None}) if paid else None
    years = frozenset(k[2:].upper() for k in (paid or {}).get("cells") or {} if re.fullmatch(r"p\.fy\d\d", k) and k not in ((mine or {}).get("cells") or {}))
    return {"pe": len(answervalue._past(open_)) >= 3, "payout": bool(years)}, years


async def _kept_rsi(gw: Any, sym: str) -> bool:
    got = await _stored_part(gw, sym, "price-1Y")
    return isinstance(((got or {}).get("technical") or {}).get("rsi14"), (int, float))


async def _kept_stats(gw: Any, sym: str) -> Optional[bool]:
    got = await _stored_part(gw, sym, "stats")
    return None if got is None else bool(got.get("available") and (got.get("volatility") or {}).get("current") is not None)


async def _kept_beta(gw: Any, sym: str) -> Optional[bool]:
    """Whether the newest Prism report the page would show has a beta."""
    store = _store(gw)
    if store is None:
        return None
    from .. import prism
    try:
        row = await prism._stored(store, sym, "consolidated")
        if row is None or prism.hidden_model(row["report"]):
            return False
        got = prism._shape(row, cached=True)
        return isinstance((got.get("observations") or {}).get("beta"), (int, float)) and bool((got.get("technical") or {}).get("asOf"))
    except Exception as e:                                 # noqa: BLE001
        log.info("ask: whether a beta of %s is held is not known (%s)", sym, type(e).__name__)
        return None


async def _kept_checks(gw: Any, sym: str) -> Optional[bool]:
    """Whether the page shows the accounting checks at all, and at least two of the scores can be worked out for this company."""
    store = _store(gw)
    if store is None:
        return None
    from .. import acc_checks, p2a_flags
    try:
        if not await p2a_flags.public_now(store, p2a_flags.CHECKS):
            return False
        parts = {n: await _stored_part(gw, sym, n) for n in ("summary", "financials", "price")}
        if not (parts["summary"] and parts["financials"]):
            return None
        got = await asyncio.to_thread(acc_checks.from_sections, {k: v for k, v in parts.items() if v})
        return bool(got.get("fy")) and sum((got.get(k) or {}).get("score") is not None for k in ("f", "m", "z")) >= 2
    except Exception as e:                                 # noqa: BLE001
        log.info("ask: whether the checks of %s are held is not known (%s)", sym, type(e).__name__)
        return None


async def _peer_group(gw: Any, pool: Any, sym: str) -> Optional[Dict[str, Any]]:
    """The listed companies FinLit's own classification puts in the company's basic industry: the ten largest by market value (the latest
    score's, the company page's own figure), and the company itself when it isn't among them; each with its revenue from operations for the
    company's newest financial year (the group's accounts where it files them, else its own), largest first:
    {"industry", "rows", "largest": more than ten in the industry, "added": the company itself added, "left_out": [names]}. A member without
    that year is left out and named; None (no group) when the company itself lacks it or fewer than four are left. Read three at a time and
    kept a day in the shared cache by basic industry (and the company added)."""
    if pool is None:
        return None
    try:
        async with pool.acquire() as conn:
            got = await conn.fetch(
                """SELECT k.symbol, k.basic_industry, s.market_cap FROM company_classification k
                   LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = k.symbol AND model = 'v1' ORDER BY updated_at DESC LIMIT 1) s ON true
                   WHERE k.basic_industry = (SELECT basic_industry FROM company_classification WHERE symbol = $1 AND basic_industry IS NOT NULL LIMIT 1)""", sym)
    except Exception as e:                                 # noqa: BLE001 (the answer then says market share is not held, without a group)
        log.info("ask: the listed group of %s is not read (%s)", sym, type(e).__name__)
        return None
    caps: Dict[str, float] = {}
    for r in got:
        s_ = str(r["symbol"]).upper()
        cap = r.get("market_cap") if hasattr(r, "get") else r["market_cap"]
        caps[s_] = max(caps.get(s_, -1.0), float(cap) if cap is not None else -1.0)
    if len(caps) < answerfacts.PEERS_MIN or sym not in caps:
        return None
    ranked = sorted(caps, key=lambda s_: (-caps[s_], s_))
    members = ranked[:GROUP_TOP]
    added = sym not in members
    if added:
        members = members + [sym]
    industry = str(got[0]["basic_industry"])
    redis = _redis(gw)
    key = GROUP_KEY + re.sub(r"[^a-z0-9]+", "-", industry.lower()).strip("-") + (f":{sym.lower()}" if added else "")
    if redis is not None:
        try:
            kept = await redis.get(key)
            if kept:
                group = json.loads(kept)
                if sorted(group.get("members") or []) == sorted(members):
                    return group
        except Exception as e:                             # noqa: BLE001 (read afresh)
            log.info("ask: the kept group is not read (%s)", type(e).__name__)
    gate = asyncio.Semaphore(GROUP_AT_ONCE)

    async def fin_of(s_: str) -> Any:
        async with gate:
            return await _read(gw, f"/api/stocks/{s_}/financials", "The financial statements")
    fins = dict(zip(members, await asyncio.gather(*(fin_of(s_) for s_ in members))))

    def newest(fin: Any) -> Optional[Tuple[str, float, str]]:
        """(year, revenue, basis) of the newest financial year, or None."""
        if not isinstance(fin, dict):
            return None
        meta, pl = fin.get("meta") or {}, (fin.get("yearly") or {}).get("pl") or {}
        years = [(i, p) for i, p in enumerate(pl.get("periods") or []) if p and str(p).upper() != "TTM"]
        if meta.get("statement") not in ("consolidated", "standalone") or not years:
            return None
        i, period = years[-1]
        rev = answerfill._at(pl.get("rows") or {}, "revenue", i)
        return (str(period), float(rev), meta["statement"]) if rev is not None and rev > 0 else None
    own = newest(fins.get(sym))
    if own is None:                                        # never a group without the company asked about
        return None
    rows, left = [], []
    for s_ in members:
        got_ = newest(fins.get(s_))
        name = _name(None, s_, await _listed(gw, s_))
        if got_ is None or got_[0] != own[0]:
            left.append(name)
            continue
        rows.append({"symbol": s_, "name": name, "revenue_cr": got_[1], "period": got_[0], "basis": got_[2], "link": f"/stocks/{s_}#financials"})
    if len(rows) < answerfacts.PEERS_MIN:
        return None
    group = {"industry": industry, "rows": sorted(rows, key=lambda r: -r["revenue_cr"]), "largest": len(caps) > GROUP_TOP, "added": added,
             "left_out": left, "members": members}
    if redis is not None:
        try:
            await redis.set(key, json.dumps(group), ex=GROUP_KEEP_S)
        except Exception as e:                             # noqa: BLE001 (it is read afresh next time)
            log.info("ask: the group is not kept (%s)", type(e).__name__)
    return group


async def _emitted(pool: Any, sym: str) -> List[Dict[str, Any]]:
    """The company's Scope 1 and 2 as read from its annual reports; [] when none is held or they can't be read."""
    if pool is None:
        return []
    try:
        rows = await answeremissions.read(pool, sym)
        _note("emissions", rows)
        return rows
    except Exception as e:                                 # noqa: BLE001 (the honest document then says it couldn't be read)
        _note("emissions", e)
        log.info("ask: the emissions of %s are not read (%s)", sym, type(e).__name__)
        return []


_SHARE_FIGURE = re.compile(r"\bmarket shares?\b[^.?!]{0,80}\d|\d[\d.]*\s?%[^.?!]{0,40}\bmarket shares?\b", re.I)


def _share_said(store: Optional[Dict[str, Any]]) -> str:
    """Whether the newest call FinLit holds gives a market share: "call" when it does, "none" when it was read and doesn't, or no call is held;
    "unread" when that is not known."""
    if store is None:
        return "unread"
    return "call" if _SHARE_FIGURE.search(" ".join(str(p) for p in (store.get("call") or {}).get("pages") or [])) else "none"


async def _claims(gw: Any, sym: str) -> List[Any]:
    """What management said on its calls that the promise tracker holds for this company; [] when it holds none or can't be read."""
    got = await _read(gw, f"/api/stocks/{sym}/promises", "The promise tracker")
    return list(got.get("claims") or []) if isinstance(got, dict) else []


async def _facts(gw: Any, pool: Any, named: Sequence[str], page_symbol: Optional[str], question: str, fact: str, levels: Sequence[str], tier: str,
                 one: Callable[..., Awaitable[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    """The document of answerfacts for one company's question, with the reads it needs and only those, a part the plan leaves out never read;
    None when the company or a read it can't stand without is missing, so the plain path answers."""
    from ..calendars import today_ist
    sym = named[0] if named else ""
    if not sym and page_symbol:                            # the page's company as FinLit's own list writes it, never as sent
        _, known = await companies.load(gw)
        sym = next((s for s in known if s.upper() == str(page_symbol).upper()), "")
    if not sym:
        return None
    c = await one(gw, sym, pool, more={"institutions": "holders", "dates": "dividends", "share": "peers"}.get(fact, ""), levels=levels)
    who: Dict[str, Any] = dict(c)
    # whether it is a group: the statements FinLit holds for it (the provider's own basis, not the one asked for) are consolidated only when the
    # company files them, so it has subsidiaries or associates; standalone alone, it has none; unknown otherwise
    basis = str(((c.get("fin") or {}).get("meta") or {}).get("statement") or "")
    who["subsidiaries"] = {"consolidated": True, "standalone": False}.get(basis)
    if fact in _STORE_ASKS:
        store = await _facts_store(pool, sym, fact)
        if store is None:
            return None
        who.update(store)
        if fact in ("dates", "auditor", "redflags") and not who.get("filings") and not who.get("filings_since"):
            # none of this company's is there: FinLit holds none only where the filings were read for others and its page shows none either
            ev = await _read(gw, f"/api/stocks/{sym}/events", "The filings")
            who.update(_from_page(ev))                     # the notices its own page lists stand in for it: one company, one story
            if not who.get("filings"):
                who["feed"] = "none" if who.get("filed_to") and isinstance(ev, dict) else "unread"
    if fact == "management":
        who["claims"] = await _claims(gw, sym)
    if fact == "mix":
        who["mix"] = await _read(gw, f"/api/company-mix/{sym}", f"The revenue mix of {sym}")
        if who["mix"] is None:
            return None
        who.update({k: v for k, v in ((await _facts_store(pool, sym, fact)) or {}).items() if k in ("results", "call")})
    elif fact == "share":
        told = answerreport.company(c, question)           # FinLit's own reports give some companies' share: that is the answer
        if told:
            return _sent(answersplit.told(told, sym), "report document")
        who["share_said"] = _share_said(await _facts_store(pool, sym, fact))
        who["names"] = await _near(gw, who["peers"]) if who.get("peers") else {}
        who["main"] = answerfacts.main_part(await _read(gw, f"/api/company-mix/{sym}", f"The revenue mix of {sym}"))
        who["group"] = await _peer_group(gw, pool, sym) if not (who["main"].get("held") and (who["main"].get("share") or 0) < answerfacts.MAIN_MIN) else None
    elif fact == "insiders":
        body = await _read(gw, f"/api/insider/{sym}", "The insider trades")
        if not isinstance(body, dict):
            return None
        who["insider"], who["insider_since"] = body, body.get("since")
    elif fact == "volatility":
        if answerfacts.opens(tier, answerfacts.STATS_GATE):
            who["stats"] = await _read(gw, f"/api/stocks/{sym}/stats", "The price statistics")
        if answerfacts.opens(tier, answerfacts.BETA_GATE):
            who["prism"] = await _read(gw, "/api/prism/reports/latest", f"FinLit Prism for {sym}", {"symbol": sym})
            if not who["prism"]:
                who["became"] = {"beta": (READS.get() or {}).get("/api/prism/reports/latest")}
        if c["shut"] and _store(gw) is not None:
            who["kept"] = {"stats": await _kept_stats(gw, sym), "beta": await _kept_beta(gw, sym)}
    elif fact == "redflags" and answerfacts.opens(tier, answerfacts.CHECKS_GATE):
        who["checks"] = await _read(gw, f"/api/stocks/{sym}/checks", "The accounting checks")
    elif fact == "redflags" and c["shut"] and _store(gw) is not None:
        who["kept"] = {"checks": await _kept_checks(gw, sym)}
    elif fact in answerfacts.BANK_KPIS:                    # a bank's own CASA, CRAR and CET1, from the KPI registry (public, the company page's figures)
        who["kpi"] = await _kpi_block(pool, sym)
        if not who["kpi"]:
            return None
    doc = await asyncio.to_thread(answerfacts.answer, who, fact, question, tier, today_ist())
    if doc is None and fact == "volatility":               # no 52-week range came with its page: said as not read, or not held, with what else there is
        doc = answerfacts.no_range(who, question, tier)
    doc = answersplit.told(doc, sym)                       # a company split from another says so in one line, as every answer does
    return _sent(doc, "facts document")


# since the Tata Motors demerger the commercial vehicle company carries the old name alone: told apart by what it makes
MEANT = {"TMCV": "Tata Motors Commercial Vehicles"}


SHOUTED = {"IRCTC", "HUDCO", "NLCINDIA"}                    # names that are written in capitals


def _name(stock: Any, sym: str, listed: str = "") -> str:
    """The company's name: its page's, else the company list's; its code only when neither is there."""
    if sym in MEANT:
        return MEANT[sym]
    name = answerdoc.shown_name(((stock or {}).get("profile") or {}).get("name") or listed or sym)
    if name == sym and sym not in SHOUTED:                 # only a code was held: the name FinLit's own reports use for it
        does = (_words(sym, ("free", "paid")).get("does") or {}).get("name")
        name = str(does or name)
    return " ".join(w.capitalize() if w.isalpha() and w.isupper() and len(w) >= 6 and w not in SHOUTED else w for w in name.split())          # "ETERNAL" is Eternal; ITC and TCS stay


async def _listed(gw: Any, sym: str) -> str:
    """The company's name on FinLit's list; '' when it cannot be read."""
    try:
        return (await companies.names_of(gw, [sym])).get(sym, ("", ""))[1]
    except Exception:                                      # noqa: BLE001
        return ""


async def _worked(gw: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """A calculation (answercalc) or a series' newest figure (answerseries). On a company's page "the growth in the price" is that company's, and a
    made-up example would be a lesser answer than the text's."""
    doc = answercalc.document(question)
    if doc and page_symbol and not doc["private"] and re.search(r"\breverse dcf\b|\boptions? market\b", question, re.I):
        return None
    ask = None if doc else answerseries.asked(question)
    if ask:
        from ..calendars import today_ist
        today = today_ist()
        wanted = answerseries.reads(ask, today)
        got = await asyncio.gather(*(_read(gw, path, "The figure asked for", params) for _, path, params in wanted))
        doc = answerseries.document(ask, {name: x for (name, *_), x in zip(wanted, got)}, today)
    return _sent(doc, "worked document")


async def _series(gw: Any, key: Optional[str]) -> Dict[str, Any]:
    """The daily series a market answer draws or measures; without one the answer stands, with that part left out."""
    if key == "crude":
        got = await _read(gw, "/api/macro", "The India economy page")
        return {"brent": (((got or {}).get("series") or {}).get("brent_d") or {}).get("points")}
    if key == "small":
        small, nifty = await asyncio.gather(*(_read(gw, f"/api/indices/{code}/history", "FinLit's index history", {"years": 5}) for code in ("NIFSMA250", "NIF50")))
        return {"small": (small or {}).get("rows"), "nifty": (nifty or {}).get("rows")}
    if key == "it":
        got = await _read(gw, "/api/indices/NIFIT/history", "FinLit's index history", {"years": 2})
        return {"it": (got or {}).get("rows")}
    if key == "pledge":                                    # the newest promoter filings across companies, as filed
        return {"filed": (await _read(gw, "/api/insider", "The insider trades", {"limit": "200"}) or {}).get("rows")}
    if key == "mcx":
        got = await asyncio.gather(*(_read(gw, "/api/commodity-prices/history", f"The price of {n.lower()}", {"code": c, "range": "1M"}) for c, n in answertopic.ON_MCX))
        return {c: b for (c, _), b in zip(answertopic.ON_MCX, got, strict=True)}
    if key == "owners":                                    # the large banks one by one, from each one's own filings
        got = await asyncio.gather(*(_read(gw, f"/api/stocks/{s}/ownership", "The shareholding") for s, _ in answertopic.LARGE_BANKS))
        return {"banks": {s: b for (s, _), b in zip(answertopic.LARGE_BANKS, got, strict=True)}}
    return {}


async def _calls(pool: Any, syms: Sequence[str]) -> Dict[str, Any]:
    """The newest call transcript FinLit has read of each company, with its pages; {} when they cannot be read."""
    from types import SimpleNamespace

    from .pagecards import last_call
    if pool is None:
        return {}
    try:
        return {s: await last_call(SimpleNamespace(pool=pool), s) for s in syms}          # one after the other: one connection at a time
    except Exception as e:                                 # noqa: BLE001 (the question then keeps its plain answer)
        log.info("ask: the call transcripts are not read (%s)", type(e).__name__)
        return {}


def _industry(sector: Any, sym: str) -> str:
    """The company's NSE industry: FinLit's classification, else NSE's own list by symbol."""
    from ..taxonomy import quote_pages
    return str((sector or {}).get("industry") or "") or quote_pages().get(sym, "")


NOT_SALES = ("Insurance",)         # industries where "operating profit" and "sales" do not mean what they mean elsewhere
_COMPANY_ONLY = ("operating_profit", "finance_costs", "other_income", "depreciation")


def _framed(fin: Any, industry: str) -> Any:
    """The statements as they may be read. An insurer, or a company of no known kind whose interest is above its operating profit (a lender's
    shape), keeps its income and profit lines only: a margin, or interest as a share of operating profit, would be a false reading there."""
    if not isinstance(fin, dict):
        return fin
    q = answerfill.quarter_of(fin, None) if not industry else None
    op, paid = (answerfill._at(q["rows"], k, q["i"]) for k in ("operating_profit", "finance_costs")) if q else (None, None)
    if industry not in NOT_SALES and not (paid is not None and paid > (op or 0)):
        return fin
    out = copy.deepcopy(fin)
    for part in ("quarterly", "yearly"):
        rows = ((out.get(part) or {}).get("pl") or {}).get("rows")
        for k in _COMPANY_ONLY if isinstance(rows, dict) else ():
            rows.pop(k, None)
        (out.get(part) or {}).pop("bs", None)
        (out.get(part) or {}).pop("cf", None)
    return out


async def _bases(gw: Any, sym: str, question: str) -> Optional[Dict[str, Any]]:
    """"The difference between standalone and consolidated results, using Tata Steel": the only idea answered with a company yet."""
    from .cards import term_of
    t = term_of("Consolidated and standalone results")
    if not answerconcept.BASES.search(question) or not t:
        return None
    alone, whole, stock, sector = await asyncio.gather(
        _read(gw, f"/api/stocks/{sym}/financials", "The standalone statements", {"statement": "standalone"}), _read(gw, f"/api/stocks/{sym}/financials", "The financial statements"),
        _read(gw, f"/api/stocks/{sym}", f"The company {sym}"), _read(gw, f"/api/taxonomy/company/{sym}", "The classification"))
    return answerconcept.bases(_name(stock, sym), sym, alone, whole, t, KIND_OF.get(_industry(sector, sym), False))


async def _idea(gw: Any, question: str) -> Optional[Dict[str, Any]]:
    """A Glossary term; the P/E also with the figure of three known companies."""
    doc = answerconcept.about(question)
    if not answerconcept.wants_real(doc):
        return doc
    syms = [s for s, _, _ in answerconcept.REAL]
    got = await asyncio.gather(*(_read(gw, f"/api/stocks/{s}/ratios", "The ratios") for s in syms))
    return answerconcept.about(question, dict(zip(syms, got, strict=True))) or doc


async def _earns(gw: Any, question: str, levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    key = answerconcept.business(question)
    if key is None:
        return None
    syms = [s for s, _ in answerconcept.EARNS[key]["companies"]]
    got = await asyncio.gather(*(_read(gw, f"/api/kpi-registry/company/{s}", "The KPI registry") for s in syms))
    return answerconcept.earns(key, dict(zip(syms, got, strict=True)), await asyncio.to_thread(_words, syms[0], levels))


async def _moved(gw: Any, sym: str, question: str) -> Optional[Dict[str, Any]]:
    prices, events, index, stock = await asyncio.gather(
        _read(gw, f"/api/stocks/{sym}/price-1Y", "The price history"), _read(gw, f"/api/stocks/{sym}/events", "The filings"),
        _read(gw, "/api/indices/NIF50/history", "FinLit's index history", {"years": 2}), _read(gw, f"/api/stocks/{sym}", f"The company {sym}"))
    return answermove.move(sym, _name(stock, sym), prices, index, events, question, _today())


async def why_moved(gw: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """The answer to "why did this share fall": the move FinLit holds with its time, that no reason for it is held, and what the company filed; for the
    one company named or the page's. None for any other question."""
    if not answerwhy.asked(question):
        return None
    named = [s.upper() for s in await companies.named_in(gw, question, 2)]
    if len(named) > 1 or (not named and not (page_symbol and answerwhy.asked(question, named=False))):
        return None
    sym = named[0] if named else await _page_company(gw, page_symbol)
    if not sym:
        return None
    stock, prices, events = await asyncio.gather(_read(gw, f"/api/stocks/{sym}", f"The company {sym}"), _read(gw, f"/api/stocks/{sym}/price-1Y", "The price history"),
                                                 _read(gw, f"/api/stocks/{sym}/events", "The filings"))
    doc = answerwhy.why(sym, _name(stock, sym, await _listed(gw, sym)), stock, prices, events, question, _today())
    return _sent(answersplit.told(doc, sym), f"document on a move of {sym}")


def _words(sym: str, levels: Sequence[str]) -> Dict[str, Any]:
    """What FinLit's own industry reports say of the company, at the levels this member's plan opens; nothing on any fault."""
    try:
        return companywords.company_words(sym, levels)
    except Exception:                                      # noqa: BLE001 (a report that cannot be read leaves the answer without its words)
        log.warning("ask: the industry reports were not read for %s", sym, exc_info=True)
        return {"does": None, "said": [], "beside": []}


async def _company(gw: Any, sym: str, pool: Any, ratios: bool = False, quote: Optional[str] = None, more: str = "", levels: Sequence[str] = ("free",)) -> Dict[str, Any]:
    """What a filler needs about one company, read together; a part that cannot be read is None."""
    async def read(path: str, subject: str) -> Any:        # without the quarter itself there is no document
        return await _read(gw, path, subject)

    async def nothing() -> None:
        return None
    fin, registry, stock, sector, nxt, rat, own, events, prices, peers, insights = await asyncio.gather(
        read(f"/api/stocks/{sym}/financials", "The financial statements"), read(f"/api/kpi-registry/company/{sym}", "The KPI registry"),
        read(f"/api/stocks/{sym}", f"The company {sym}"), read(f"/api/taxonomy/company/{sym}", "The classification"), next_results(pool, sym),
        read(f"/api/stocks/{sym}/ratios", "The ratios") if ratios else nothing(),
        read(f"/api/stocks/{sym}/ownership", "The shareholding") if more in ("overview", "change", "holders") else nothing(),
        read(f"/api/stocks/{sym}/events", "The filings") if more in ("lately", "dividends") else nothing(),
        read(f"/api/stocks/{sym}/price-1Y", "The price history") if more == "lately" else nothing(),
        read(f"/api/stocks/{sym}/peers", "The peers") if more in ("advice", "valuation", "peers") else nothing(),
        read(f"/api/stocks/{sym}/ownership-insights", "The ownership record") if more == "holders" else nothing())
    if more == "holders" and not insights:                 # the pattern itself, where the record made from it isn't there
        insights = answerholders.from_series(own, _broke(f"/api/stocks/{sym}/ownership-insights"))
    q = answerfill.quarter_of(fin, answerfill.asked_quarter(quote), sym) if quote is not None else None
    said = await reasons.reasons(pool, sym, q["ends"][q["i"]], answerfill.REASON_TOPICS) if q and QUOTES_ON else []          # never raises: [] when none is held
    words = await asyncio.to_thread(_words, sym, levels)
    more = reasoned = False                                # whether the reports' paid sections, closed to this member, say more of the company
    if "paid" not in levels:
        whole = await asyncio.to_thread(_words, sym, ("free", "paid"))
        more = {w["text"] for w in [*whole["said"], *whole["beside"]]} > {w["text"] for w in [*words["said"], *words["beside"]]}
        last = q or answerfill.quarter_of(fin, None, sym)          # whether they give the reason for this quarter, which this member's sections don't
        end = last["ends"][last["i"]] if last else None
        reasoned = bool(end and companywords.behind(whole, end) and not companywords.behind(words, end))
    industry = _industry(sector, sym)
    fin = _framed(fin, industry)
    name = _name(stock, sym, "" if ((stock or {}).get("profile") or {}).get("name") else await _listed(gw, sym))
    short = name.replace("Passenger Vehicles", "PV").replace("Commercial Vehicles", "CV")
    if re.fullmatch(r"\w+ \w+ India", short):               # "Maruti Suzuki India" is known without its last word; "Coal India" is not
        short = short.removesuffix(" India")
    return {"symbol": sym, "name": name, "short": short, "fin": fin, "registry": answerlenders.checked(sym, registry) if industry in KIND_OF else registry, "lender": KIND_OF.get(industry, False), "industry": industry, "next": nxt,
            "ratios": rat, "said": said, "words": words, "stock": stock, "ownership": own, "events": events, "prices": prices, "peers": peers, "insights": insights, "more": more, "reasoned": reasoned,
            "registry_broke": _broke(f"/api/kpi-registry/company/{sym}")}


INTERNAL = frozenset({"reason"})          # kept on a document for the word writer (answerfill.results), never sent to the page


def with_doc(resp: Any, make: Callable[[], Awaitable[Optional[Dict[str, Any]]]], instead: Optional[Callable[[], Awaitable[Optional[Dict[str, Any]]]]] = None, question: str = "") -> Any:
    """The answer's stream with its document before `done`, and the document's own words as its text: one answer, never two. The text the old
    path writes is held back until it is known whether a document comes; without one it goes out as it was written. `instead`: the honest document
    for a FinLit-data reply that says only that nothing answers the question (answernone.said_so); a written answer is never held for it. Any
    response that is no stream, and every response with the switch off, as it is."""
    if not explainswitch.on() or not isinstance(resp, StreamingResponse) or resp.media_type != "text/event-stream":
        return resp
    inner = resp.body_iterator

    async def stream() -> AsyncIterator[Any]:
        async def filled() -> Optional[Dict[str, Any]]:
            doc = await asyncio.wait_for(make(), READ_SECONDS)
            return {k: v for k, v in doc.items() if k not in INTERNAL} if isinstance(doc, dict) else doc
        task = asyncio.ensure_future(filled())
        held: List[Any] = []
        sent = False                                       # the document went out while the old path was still writing
        out = False                                        # some of the old text is already with the reader
        try:
            async for chunk in inner:
                raw = chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode()
                words = raw.startswith((b"event: text\n", b"event: replace\n"))
                if words:
                    was = _words_of(raw)
                    now = answernone.unexplained(answernone.opened(was), question) if not out else answernone.opened(was)
                    if now != was:                         # a card or a fixed reply with no document: its first line ends as a sentence
                        chunk = _with_words(raw, now)
                        raw = chunk
                if words and instead and not held and not sent and task.done() and _none(task) and answernone.said_so(_words_of(raw)):
                    held.append(chunk)                     # one fixed reply, then `done`: kept until then
                    continue
                if words and not (task.done() and _none(task)):
                    # a second piece of text means a writer at work (a fixed reply is one piece, then `done`): a ready document need not wait for it
                    if held and not sent and task.done():
                        doc = task.result()
                        text = _text(doc)
                        if text:
                            sent = True
                            yield f"event: text\ndata: {json.dumps({'text': text}, ensure_ascii=False)}\n\n".encode()
                            yield f"event: doc\ndata: {json.dumps(doc, ensure_ascii=False)}\n\n".encode()
                    if sent:
                        held = []
                    else:
                        held.append(chunk)
                    continue
                if sent:
                    yield _of_document(raw) if raw.startswith(b"event: done\n") else chunk
                    continue
                if raw.startswith(b"event: done\n"):
                    doc = await _ready(task, raw)
                    if doc is None and instead and _of_data(raw) and any(answernone.said_so(_words_of(h)) for h in held):
                        doc = await _instead(instead)
                    text = _text(doc)
                    if text:
                        held, chunk = [f"event: {'replace' if out else 'text'}\ndata: {json.dumps({'text': text}, ensure_ascii=False)}\n\n".encode()], _of_document(raw)
                    for h in held:
                        yield h
                    held = []
                    if doc is not None:
                        yield f"event: doc\ndata: {json.dumps(doc, ensure_ascii=False)}\n\n".encode()
                elif held and (raw.startswith(b"event: error\n") or words or (task.done() and _none(task) and not (instead and any(answernone.said_so(_words_of(h)) for h in held)))):
                    for h in held:
                        yield h
                    held = []
                    out = True
                out = out or words
                yield chunk
            for h in held:                                 # a stream that ended with no `done`: what was written is not lost
                yield h
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            close = getattr(inner, "aclose", None)
            if close is not None:                          # the member left: the answer's own clean-up (a question given back) still runs
                await close()
    resp.body_iterator = stream()
    return resp


def _words_of(chunk: Any) -> str:
    """The words of a text event, "" for anything else."""
    raw = chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode()
    try:
        return str(json.loads(raw.split(b"data: ", 1)[1]).get("text") or "") if raw.startswith((b"event: text\n", b"event: replace\n")) else ""
    except (ValueError, IndexError, AttributeError):
        return ""


def _with_words(chunk: bytes, text: str) -> bytes:
    """A text event with other words, the rest of it kept."""
    kind, data = chunk.split(b"\ndata: ", 1)
    return kind + b"\ndata: " + json.dumps({**json.loads(data), "text": text}, ensure_ascii=False).encode() + b"\n\n"


def _of_data(done: bytes) -> bool:
    """Whether an answer came from FinLit's own data without a writer."""
    try:
        said = json.loads(done.split(b"data: ", 1)[1])
        return said.get("engine") == "finlit-data" and not (said.get("refusal") or said.get("error"))
    except (ValueError, IndexError, AttributeError):
        return False


async def _instead(make: Callable[[], Awaitable[Optional[Dict[str, Any]]]]) -> Optional[Dict[str, Any]]:
    try:
        return await asyncio.wait_for(make(), WAIT_SECONDS)
    except Exception as e:                                 # noqa: BLE001 (the old text stands)
        log.info("ask: no honest document with this answer (%s)", type(e).__name__)
        return None


async def honest(gw: Any, question: str, page_symbol: Optional[str], reads: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """The document that says what FinLit doesn't hold about the one company a question is about, named or the page's; None for any other question."""
    named = [s.upper() for s in await companies.named_in(gw, question, 2)]
    if len(named) > 1 or (not named and not (page_symbol and answerfacts.page_meant(question) and (answernone.subject(question) or not routing.off_company(question)))):
        return None
    sym = named[0] if named else await _page_company(gw, page_symbol)
    if not sym:
        return None
    return _sent(answernone.nothing(sym, _name(None, sym, await _listed(gw, sym)), question, reads or {}), f"honest document for {sym}")


def _none(task: "asyncio.Future[Any]") -> bool:
    """Whether a finished task made no document."""
    return task.cancelled() or task.exception() is not None or task.result() is None


def _text(doc: Optional[Dict[str, Any]]) -> str:
    """The document in reading order, for the copy button, the history, a saved question, a screen reader and an older open page."""
    try:
        return answerdoc.to_text(doc).strip() if doc and doc.get("blocks") else ""
    except Exception:                                      # noqa: BLE001
        log.warning("ask: a document could not be written out as text", exc_info=True)
        return ""


def _of_document(done: bytes) -> bytes:
    """`done` for a text that is the document's: the check of the old text's figures does not speak of this one."""
    said = json.loads(done.split(b"data: ", 1)[1])
    said.pop("figureCheck", None)
    return f"event: done\ndata: {json.dumps(said, ensure_ascii=False)}\n\n".encode()


async def _ready(task: "asyncio.Future[Any]", done: bytes) -> Optional[Dict[str, Any]]:
    try:
        said = json.loads(done.split(b"data: ", 1)[1])
        if (said.get("engine") in NO_DOC and said.get("fixed") != nodata.FIXED) or said.get("refusal") or said.get("error"):
            return None
        return await asyncio.wait_for(asyncio.shield(task), WAIT_SECONDS)
    except Exception as e:                                 # noqa: BLE001 (late, unread or refused: the text stands alone)
        log.info("ask: no document with this answer (%s)", type(e).__name__)
        return None
