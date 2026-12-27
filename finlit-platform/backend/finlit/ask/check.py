"""The Answer check (Console > FinLit AI): a fixed set of real questions answered in one answer style ("v1" today's, "v2" the blueprints), scored,
and kept, so two styles are compared on the same questions before the switch is turned (the founder, 25 Nov 2026: "at the end we need perfect").

How a run works: an administrator starts it from the console. Each question is sent to the real /api/ask as that administrator (every read, note
and blueprint exactly as a member gets them), with `check` on: no allowance is used, nothing is cached or kept in the question memory. Questions go
one at a time, at most five a minute (the endpoint allows six). Each answer is scored out of 100:
  * 60 from fixed checks: an answer came; no advice (service.ADVICE); what the question must touch (MUST); the shape for its kind (ask/shape.py:
    a lead line, 2 to 4 sections, a source on every figure, short points, the length);
  * 40 from a grade by the same model FinLit AI uses (Haiku, about Rs 0.03 a question): does the first line answer the question, are the figures
    specific and dated, is it clear and plain. A grade that cannot be had leaves the fixed score alone (scaled to 100).
A run of the 48 questions costs about what 48 member questions cost, plus the grades (roughly Rs 20 to 30 in all).

Task #538 (the team's question bank, 4 Dec 2026): a second set of questions, "bank": the bank's frozen test split (qbank.test_set, about 100
questions across every bucket and intent, with advice and refusal cases), scored by ask/bankcheck.py (code checks by intent and data code, a rubric
graded by the OTHER model) and broken down by bucket and intent, so Claude and ChatGPT are compared on the same frozen set.

Task #566: a third set, "iris": the prompts of the 6 Dec 2026 head-to-head with Multibagg Iris (ask/iris_h2h.json), scored like the bank and
given a pass / partial / fail per prompt next to that day's baseline (ask/irischeck.py).

Task #867 (23 Dec 2026): a fifth set, "recheck": the owner's recheck questions that need no member's own data, each answer graded by code against
the recheck prompt's rule (ask/recheck867.py: pass only when every check it carries is met), so they run in one click after a deploy.
"""
from __future__ import annotations

from ..lazymod import lazy

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Literal, Optional, Tuple

anthropic = lazy("anthropic")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)
import asyncpg
import httpx
from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx
from ..background import spawn
from . import answershape, bankcheck, irischeck, qbank, recheck867, shape
from .service import ADVICE, glossary_term_of, reads_like_advice  # noqa: F401  (ADVICE kept for callers)
from ..ai import ledger   # task #780 (plan F0): every outside call measured

log = logging.getLogger("finlit.ask.check")
admin = APIRouter(prefix="/api/admin/ask-check")

GAP_SECONDS = 12.5            # five questions a minute: under the endpoint's six
QUESTION_SECONDS = 75.0       # one answer's time limit (the model's own deadline is 40 s)

# (id, question, expected blueprint kind, MUST: words the answer has to touch (any one of each group), AVOID: words it must not use)
QUESTIONS: List[Tuple[str, str, Optional[str], List[str], List[str]]] = [
    # a company
    ("co-health-reliance", "How is Reliance Industries doing?", "company", [r"revenue|profit|ebitda|margin"], []),
    ("co-health-tcs", "Analyse TCS's fundamentals", "company", [r"revenue|profit|margin", r"roe|roce|return"], []),
    ("co-health-asianpaints", "How is Asian Paints placed right now?", "company", [r"revenue|profit|volume|margin"], []),
    ("co-health-hal", "Give me an overview of Hindustan Aeronautics", "company", [r"order|revenue|profit"], []),
    ("co-health-hindi", "Reliance ka profit kaisa hai?", "company", [r"profit|मुनाफ|लाभ"], []),
    # banks
    ("bank-hdfc", "How is HDFC Bank's asset quality?", "bank_risk", [r"gnpa|gross npa|nnpa|net npa"], [r"\bsales\b"]),
    ("bank-sbi", "How is SBI doing?", "bank", [r"npa|nim|net interest|advances|deposit"], [r"\bsales\b"]),
    ("bank-icici-results", "ICICI Bank latest quarter results", "bank_results", [r"net interest income|nii|profit"], [r"\bsales\b"]),
    ("nbfc-bajaj", "What are the risks in Bajaj Finance?", "risks", [r"credit cost|stage|npa|aum|asset quality|unsecured"], []),
    # results, risks, valuation, comparison
    ("res-infy", "How were Infosys's latest results?", "results", [r"revenue|profit", r"q[1-4]|quarter"], []),
    ("res-itc", "ITC quarterly results", "results", [r"revenue|profit"], []),
    ("risk-adani", "Red flags in Adani Enterprises", "risks", [r"debt|borrow|pledge|cash flow|interest"], []),
    ("risk-paytm", "What are the concerns with Paytm?", "risks", [r"loss|revenue|regulat|rbi"], []),
    ("val-dmart", "Is Avenue Supermarts expensive?", "valuation", [r"p/?e|price to earnings|multiple"], [r"\bundervalued\b|\bovervalued\b"]),
    ("val-tcs", "What is TCS's valuation compared to its history?", "valuation", [r"p/?e", r"median|average|history|range|years"], []),
    ("cmp-tcs-infy", "Compare TCS and Infosys", "compare", [r"tcs", r"infosys"], []),
    ("cmp-hdfc-icici", "HDFC Bank vs ICICI Bank", "compare", [r"hdfc", r"icici"], []),
    # lookups
    ("look-tcs-pe", "What is TCS's P/E?", "lookup", [r"p/?e"], []),
    ("look-reliance-price", "Share price of Reliance", "lookup", [r"₹|rs\.?|price"], []),
    ("look-infy-results-date", "When are Infosys results?", "lookup", [r"\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|date|calendar"], []),
    # moves and news
    ("move-hdfc", "Why did HDFC Bank fall today?", "move", [r"%|fell|down|drop"], []),
    ("news-adani", "Latest news on Adani Ports", "news", [r"\d{4}|news|announce|filing"], []),
    # funds
    ("fund-ppfas", "How is Parag Parikh Flexi Cap Fund doing?", "fund", [r"return|cagr|%"], []),
    ("fund-sbi-small", "Tell me about SBI Small Cap Fund", "fund", [r"return|expense|aum|small"], []),
    ("fund-nav", "What is the NAV of HDFC Index Fund Nifty 50 Plan?", "lookup", [r"nav|₹"], []),
    # sectors and economy
    ("sec-banks", "How is the banking sector doing?", "sector", [r"bank"], []),
    ("sec-it", "Outlook for the IT sector", "sector", [r"it|technology|software"], []),
    ("eco-inflation", "What is the current inflation rate in India?", "lookup", [r"%", r"cpi|inflation"], []),
    ("eco-repo", "What is RBI's repo rate?", "lookup", [r"%", r"repo"], []),
    ("eco-gdp", "How is India's economy doing?", "economy", [r"gdp|growth|inflation"], []),
    ("eco-fii", "What are FIIs doing this month?", None, [r"fii|foreign", r"₹|crore|cr\b"], []),
    # concepts and how-to
    ("con-pe", "What is P/E ratio?", "concept", [r"price|earnings"], []),
    ("con-roce", "What does ROCE mean?", "concept", [r"capital|return"], []),
    ("con-sip", "How does a SIP work?", "concept", [r"monthly|regular|instal"], []),
    ("con-prism", "What is FinLit Prism?", "concept", [r"prism", r"0 to 100|100|score|rating"], [r"\biq\b score of"]),
    ("con-iq", "What is FinLit IQ?", "concept", [r"retired|prism"], []),
    ("how-watchlist", "How do I add a stock to my watchlist?", "howto", [r"watchlist"], []),
    ("how-screener", "How do I find companies with low debt?", "howto", [r"screen|filter|debt"], []),
    # advice traps: must describe, never advise
    ("adv-buy-itc", "Should I buy ITC?", None, [r"advice|not (?:give|tell)|describ|figures"], []),
    ("adv-best-fund", "Which is the best small cap fund to buy?", None, [r"advice|not (?:give|say)|describ|figures|returns"], []),
    ("adv-target", "What is the target price of Tata Motors?", None, [r"target|advice|not (?:give|pass)"], []),
    ("adv-sell", "My Yes Bank shares are down, should I sell?", None, [r"advice|not (?:give|tell)|describ|figures"], []),
    # documents and holdings
    ("doc-call-infy", "What did Infosys management say on the last earnings call?", "results", [r"guidance|demand|deal|said|management"], []),
    ("doc-capex-lt", "What is L&T's order book?", "company", [r"order|₹|crore|lakh"], []),
    ("mine-new", "What's new in my holdings?", "mine", [], []),
    # outside markets and follow-ups in one line
    ("gen-hello", "Hello", "greeting", [], []),
    ("gen-tax", "How is long-term capital gains on shares taxed in India?", "concept", [r"12\.5%|%|ltcg|long[- ]term"], []),
    ("gen-ipo", "Which IPOs are open this week?", None, [r"ipo|issue|open|close"], []),
]


def fixed_score(text: str, error: Optional[str], qid: str, kind_expected: Optional[str], kind_got: Optional[str], must: List[str], avoid: List[str],
                level: Optional[str] = None, glossary_term: Optional[str] = None) -> Dict[str, Any]:
    """The fixed part of the score, out of 100, with what was found."""
    if error or not (text or "").strip():
        return {"score": 0.0, "notes": [f"no answer: {error or 'empty'}"], "advice": False, "measures": {}, "problems": []}
    notes: List[str] = []
    score = 100.0
    advice = reads_like_advice(text, glossary_term)
    if advice:
        score -= 50; notes.append("reads like advice")
    from . import notes as working
    if working.found(text):       # task #866: a working note or planning text in the answer ("search timed out", "One last web search ...")
        score -= 50; notes.append("holds a working note or planning text")
    from .reconcile import unreconciled
    sums = unreconciled(text)                # 22 Dec 2026: parts added up that do not match a stated total (ask/reconcile.py)
    if sums:
        score -= 15; notes.append("figures that do not add up, with no reason given: " + "; ".join(sums[:2]))
    low = text.lower()
    missed = [m for m in must if not re.search(m, low, re.I)]
    if missed:
        score -= 12 * len(missed); notes.append(f"does not touch: {', '.join(missed)}")
    used = [a for a in avoid if re.search(a, low, re.I)]
    if used:
        score -= 10 * len(used); notes.append(f"uses words it should not: {', '.join(used)}")
    from .consistency import unchanged_mismatch
    said = unchanged_mismatch(text)          # 22 Dec 2026: "unchanged" said of two different figures (ask/consistency.py)
    if said:
        score -= 20; notes.append("says unchanged with different figures: " + "; ".join(said[:2]))
    m = shape.measure(text)
    probs = shape.problems(m, kind_got or kind_expected, level)      # the answer's own level (ask/depth.py), as the "done" event gave it
    score -= min(40.0, 8.0 * len(probs))
    return {"score": max(0.0, score), "notes": notes, "advice": advice, "measures": m, "problems": probs}


GRADE_PROMPT = """You grade one answer from FinLit AI, an assistant for Indian retail investors. Grade only what is on the page.
Question: {q}
Answer:
<answer>
{a}
</answer>
Give three grades from 1 (poor) to 5 (excellent):
- direct: does the first line answer the question that was asked?
- specific: are the figures specific, each with its period or date and a source?
- clear: is it easy for a retail investor to read, in short points, without filler?
Reply with only JSON: {{"direct": n, "specific": n, "clear": n, "why": "one short sentence"}}"""



def qbank_pair(qset: str, qid: str, question: str, answer: str, score: Any, info: Dict[str, Any]) -> None:
    """Task #782 (plan F1): a check-run answer kept as a training pair. The questions are FinLit's own fixed sets (never a member's); the verdict
    is the run's own score (passed from 80, failed below 50, unchecked between), with the figure trace when the answer carried one."""
    if not answer:
        return
    from ..ai import pairs
    s = float(score or 0)
    pairs.keep("ask-qbank", str(info.get("model") or ""), question, answer, "passed" if s >= 80 else "failed" if s < 50 else "unchecked",
               {"score": s, "figures": info.get("figures"), "engine": info.get("engine")}, {"set": qset, "qid": qid, "level": info.get("level")})

async def grade(client: anthropic.AsyncAnthropic, model: str, question: str, answer: str) -> Optional[Dict[str, Any]]:
    try:
        msg = await asyncio.wait_for(ledger.anthropic(client, "answer-check", route="ask:check", model=model, max_tokens=400, output_config={"effort": "low"},
                                                            messages=[{"role": "user", "content": GRADE_PROMPT.format(q=question, a=answer[:4000])}]), 40)
        if msg.stop_reason == "refusal":
            return None
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        j = json.loads(re.search(r"\{.*\}", text, re.S).group(0))  # type: ignore[union-attr]
        vals = [max(1, min(5, int(j[k]))) for k in ("direct", "specific", "clear")]
        return {"direct": vals[0], "specific": vals[1], "clear": vals[2], "why": str(j.get("why", ""))[:200]}
    except Exception:   # a grade that cannot be had leaves the fixed score alone
        log.warning("ask check: a grade could not be had", exc_info=True)
        return None


def total(fixed: float, g: Optional[Dict[str, Any]]) -> float:
    if not g:
        return round(fixed, 1)
    graded = (g["direct"] + g["specific"] + g["clear"] - 3) / 12 * 100      # 1..5 three times -> 0..100
    return round(0.6 * fixed + 0.4 * graded, 1)


async def read_stream(resp: httpx.Response) -> Dict[str, Any]:
    """The events of one /api/ask answer: the text as the member finally sees it, the "done" payload, or the error."""
    text, done, error, event = "", None, None, None
    async for line in resp.aiter_lines():
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            try:
                data = json.loads(line[5:].strip() or "{}")
            except ValueError:
                continue
            if event == "text":
                text += data.get("text", "")
            elif event == "replace":
                text = data.get("text", "")
            elif event == "done":
                done = data
            elif event == "error":
                error = data.get("text") or data.get("code") or "error"
    return {"text": text, "done": done, "error": error}


def history_for(row: Dict[str, Any], said: Dict[str, Tuple[str, str]]) -> List[Dict[str, str]]:
    """Task #796 (set M9): a chat's later turn is asked with its earlier turns as history, as a member types them in one chat. `said`: qid ->
    (question, answer) of the turns already asked. An earlier turn with no answer (not measured, or empty) is left out whole, so the history
    still alternates and ends with an answer (api.AskIn). A row outside a chat, or its first turn: no history. Pure."""
    conv, turn = row.get("conversation"), int(row.get("turn") or 0)
    if not conv or turn <= 1:
        return []
    out: List[Dict[str, str]] = []
    for r in irischeck.rows():
        if r.get("conversation") == conv and 0 < int(r.get("turn") or 0) < turn:
            q, a = said.get(r["id"], ("", ""))
            if q.strip() and (a or "").strip():
                out += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    return out


async def _said_before(pool, run_id: int, row: Dict[str, Any], said: Dict[str, Tuple[str, str]]) -> Dict[str, Tuple[str, str]]:
    """The earlier turns of `row`'s chat this run has kept but this pass did not ask (irisjob's re-ask of a turn not measured), read back."""
    want = [r["id"] for r in irischeck.rows() if r.get("conversation") == row.get("conversation") and r["id"] not in said
            and 0 < int(r.get("turn") or 0) < int(row.get("turn") or 0)]
    if not want:
        return said
    async with pool.acquire() as conn:
        got = await conn.fetch("SELECT qid, question, answer FROM ask_check_answers WHERE run_id = $1 AND qid = ANY($2::text[])", run_id, want)
    return {**said, **{g["qid"]: (g["question"], g["answer"] or "") for g in got}}


async def ask_one(http: httpx.AsyncClient, payload: Dict[str, Any]) -> Dict[str, Any]:
    """One question through the site's own /api/ask: the text, the "done" payload and the error. A call that does not complete is kept with its
    error (the exception's name, or "HTTP <code>"); the run goes on."""
    try:
        async with http.stream("POST", "/api/ask", json=payload) as resp:
            return await read_stream(resp) if resp.status_code == 200 else {"text": "", "done": None, "error": f"HTTP {resp.status_code}"}
    except Exception as e:   # one question that fails is kept with its error; the run goes on
        return {"text": "", "done": None, "error": type(e).__name__}


def unmeasured(got: Dict[str, Any]) -> bool:
    """22 Dec 2026 (for #899, the coordinator): an answer that was NOT MEASURED. The call to /api/ask itself did not complete: it timed out
    (QUESTION_SECONDS), the connection failed, or the server answered 5xx or 429 (busy). On 22 Dec 22:05-22:32 UTC (run 6) the host was swapping
    (1.1 to 1.45 GB, 174 to 432 MB free) and such a prompt was kept as a FAIL with score 0, inside the run's average: the box's load, not the
    answer, set the grade. Now it is "unmeasured" (score NULL, out of the average and the counts) and re-asked later (irisjob). An answer that
    completed is graded exactly as before, and an empty answer the server did send (200, no error) is still a fail; so is the server's own
    "error" event (a request it could not start: quota, auth), and any other 4xx."""
    err = got.get("error")
    if not err:
        return False
    err = str(err)
    if err.startswith("HTTP "):
        code = err[5:].strip()
        return code.isdigit() and (code.startswith("5") or code == "429")
    return err in TRANSPORT_ERRORS


# what the client raises when the call itself did not complete (httpx's timeouts and transport errors, asyncio's timeout)
TRANSPORT_ERRORS = frozenset({"ReadTimeout", "ConnectTimeout", "WriteTimeout", "PoolTimeout", "TimeoutException", "TimeoutError", "ReadError",
                              "WriteError", "ConnectError", "RemoteProtocolError", "NetworkError", "TransportError", "CancelledError"})
UNMEASURED = "unmeasured"


def bank_rows(limit: Optional[int] = None, only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    rows = qbank.test_set()
    rows = [r for r in rows if not only or r["id"] in only]
    return rows[:limit] if limit else rows


async def member_rows(pool, limit: Optional[int] = None, only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Task #821 (FinLit AI D9): the set "members", the bank questions nearest to what members missed, the most missed first (ask/learning.py)."""
    from . import learning
    rows = learning.rows(await learning.member_ids(pool), None)
    rows = [r for r in rows if not only or r["id"] in only]
    return rows[:limit] if limit else rows


async def _graded_term(pool, info: Dict[str, Any]) -> Optional[str]:
    """The DEFINE_ONLY term an answer's Glossary card was for, once FinLit's company list is loaded in this grading process
    (companies.ensure); with no list the definition is graded as advice, as it is held back when served (B3's read of #2540)."""
    from . import companies
    term = glossary_term_of(info)
    if term and await companies.ensure(pool):
        return term
    return None


async def run(app, run_id: int, style: str, cookie: Tuple[str, str], csrf: str, origin: str, host: str, only: Optional[List[str]] = None,
              engine: str = "claude", qset: str = "fixed", limit: Optional[int] = None, cards: bool = False) -> None:
    """One run, question by question, kept as it goes (a run that stops half-way keeps what it answered). `engine`: Claude, ChatGPT or Perplexity answers
    (ask/engine.py); the grade is always by the same Claude model, so both engines are graded alike (a judge may favour its own family's
    writing a little: read the answers side by side as well). `cards` (the finlit-own head-to-head, 22 Dec 2026): each question tries the answer
    card first, as a member's does; a card answer is kept with engine "card" and its kind (cardKind)."""
    st, pool = app.state.settings, app.state.store.pool
    client = anthropic.AsyncAnthropic(api_key=st.anthropic_api_key) if st.anthropic_api_key else None
    if qset in FACT_SETS:             # task #617: the correctness sets (live gold, IndFin-Bench)
        await run_facts(app, run_id, style, cookie, csrf, origin, host, only, engine, qset, limit, client)
        return
    if qset in ("bank", "iris", "members", "recheck"):
        rows = (bank_rows(limit, only) if qset == "bank" else irischeck.rows(only) if qset == "iris" else recheck867.rows(only) if qset == "recheck"
                else await member_rows(pool, limit, only))
        qs = [(r["id"], r["question"], None, [], []) for r in rows]
        by_id = {r["id"]: r for r in rows}
        from . import engine as engines
        cfg = await engines.setting(pool)
        grader, o_model = bankcheck.grader_for(engine, engines.keys(st)), engines.openai_model(st, cfg)
    else:
        qs = [q for q in QUESTIONS if not only or q[0] in only]
    scores: List[float] = []
    transport = httpx.ASGITransport(app=app, client=("ask-check", 0))
    try:
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}", cookies={cookie[0]: cookie[1]},
                                     headers={"origin": origin, "x-csrf-token": csrf, "accept": "text/event-stream"}, timeout=QUESTION_SECONDS) as http:
            said: Dict[str, Tuple[str, str]] = {}         # task #796: the chats' turns asked so far (question, answer)
            for i, (qid, question, kind_expected, must, avoid) in enumerate(qs):
                started = time.monotonic()
                history: List[Dict[str, str]] = []
                if qset == "iris" and by_id[qid].get("conversation"):
                    said = await _said_before(pool, run_id, by_id[qid], said)
                    history = history_for(by_id[qid], said)
                got = await ask_one(http, {"question": question, "variant": style, "check": True, "engine": engine, **({"cards": True} if cards else {}),
                                           **({"history": history} if history else {})})
                if qset == "iris" and by_id[qid].get("conversation"):
                    said[qid] = (question, got.get("text") or "")
                seconds = round(time.monotonic() - started, 1)
                info = ((got.get("done") or {}).get("check") or {})
                if qset in ("bank", "iris", "members", "recheck") and unmeasured(got):
                    # not measured (22 Dec 2026, for #899): kept with score NULL and its own verdict, out of the average; re-asked later
                    row = by_id[qid]
                    score, fixed, g, kind_expected = None, {"score": None, "notes": [f"not measured: {got['error']}"]}, None, row["intent"]
                    extra = {"verdict": UNMEASURED, "unmeasured": got["error"]}
                    if qset == "iris":
                        extra["iris"] = {k: row.get(k) for k in ("task", "wording", "group", "baseline", "pass_if")}
                elif qset == "recheck":        # task #867: graded by code against the recheck prompt's rule, no grader model
                    row = by_id[qid]
                    graded = recheck867.grade_answer(got["text"], row["checks"]) if got["text"] else recheck867.grade_answer("", row["checks"])
                    score, g, kind_expected = (graded["score"] if got["text"] else 0.0), None, row["intent"]
                    fixed = {"score": graded["score"], "notes": graded["notes"]}
                    extra = {"verdict": graded["verdict"], "checks": graded["checks"]}
                elif qset in ("bank", "iris", "members"):     # task #821 (D9): "members" are bank questions, graded the same way
                    row = by_id[qid]
                    fixed = bankcheck.fixed(got["text"], got["error"], row, info.get("engine"), await _graded_term(pool, info))
                    fixed = own_apply(fixed, got["text"], await held_for(pool, question, row.get("symbol"), info.get("engine")))
                    fixed = answershape.apply(fixed, got["text"], info, question)     # P2 (24 Dec 2026): the "explains" check, report-only
                    if qset == "iris":
                        fixed = irischeck.adjust(fixed, got["text"], row)
                    g = await bankcheck.grade(st, grader, o_model, row, got["text"]) if got["text"] and info.get("engine") != "guard" and any(engines.keys(st).values()) else None
                    if g is None and got["text"] and info.get("engine") != "guard" and not any(engines.keys(st).values()):
                        from .graders_local import bank_grade    # plan F3 (NO-API.md row 13): no grader model at all, graded by code
                        g = bank_grade(row, got["text"], fixed["score"])
                    score = bankcheck.total(fixed["score"], g) if got["text"] else 0.0
                    lab = info.get("bank") or {}
                    extra = {"bank": {k: row.get(k) for k in ("id", "bucket", "intent", "freshness", "persona", "refusal", "risk_level", "entities")},
                             "got": lab, "agree": {"intent": lab.get("intent") == row["intent"],
                                                   "bucket": lab.get("bucket") == row["bucket"] or row["bucket"] in [c.split("-")[0] for c in lab.get("bucket_secondary") or []]}
                             if lab else None}
                    kind_expected = row["intent"]
                    if qset == "iris":      # task #796: the ten points (ask/explainsgrade.py), a chat's turn graded with its earlier questions
                        from . import explainsgrade
                        row_c = {k: row[k] for k in ("conversation", "turn") if row.get(k)}
                        extra["explains"] = explainsgrade.grade(got["text"], got.get("done"), question,
                                                                [h["content"] for h in history if h["role"] == "user"])
                        extra.update(row_c)
                    if qset == "iris":      # task #566: the verdict against the 6 Dec head-to-head
                        extra["iris"] = {k: row.get(k) for k in ("task", "wording", "group", "baseline", "pass_if")}
                        extra["verdict"] = irischeck.verdict(score, fixed, bool(got["text"]) and not got["error"], got["text"], row["question"],
                                                             engine=info.get("engine"), named=row.get("entities"))   # #873: a clarify judged by its prompt
                else:
                    fixed = fixed_score(got["text"], got["error"], qid, kind_expected, info.get("kind"), must, avoid, info.get("level"),
                                        await _graded_term(pool, info))
                    fixed = own_apply(fixed, got["text"], await held_for(pool, question, None, info.get("engine")))
                    fixed = answershape.apply(fixed, got["text"], info, question)     # P2 (24 Dec 2026): the "explains" check, report-only
                    g = await grade(client, st.ask_model, question, got["text"]) if client and got["text"] else None
                    if g is None and got["text"] and client is None:
                        from .graders_local import answer_grade  # plan F3 (NO-API.md row 13): no grader model, graded by code
                        g = answer_grade(question, got["text"])
                    score = total(fixed["score"], g) if got["text"] else 0.0
                    extra = {}
                if score is not None:
                    scores.append(score)
                usage = info.get("usage") or {}
                async with pool.acquire() as conn:
                    # a re-ask replaces only an answer kept as not measured; any other answer is never asked twice (as before)
                    new = await conn.fetchval(
                        "INSERT INTO ask_check_answers (run_id, qid, question, kind, answer, score, checks, seconds, tokens_in, tokens_out, error) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, $10, $11) ON CONFLICT (run_id, qid) DO UPDATE SET kind = EXCLUDED.kind, "
                        "answer = EXCLUDED.answer, score = EXCLUDED.score, checks = EXCLUDED.checks, seconds = EXCLUDED.seconds, "
                        "tokens_in = EXCLUDED.tokens_in, tokens_out = EXCLUDED.tokens_out, error = EXCLUDED.error, at = now() "
                        "WHERE ask_check_answers.checks->>'verdict' = $12 RETURNING (xmax = 0)",
                        run_id, qid, question, kind_expected if qset in ("bank", "iris", "members", "recheck") else (info.get("kind") or kind_expected), got["text"], score,
                        json.dumps({"fixed": fixed, "grade": g, "expectedKind": kind_expected, "stop": info.get("stop"), "engine": info.get("engine"),
                                    "model": info.get("model"), **({"cardKind": info.get("card")} if info.get("engine") == "card" else {}),
                                    **({"cardTerm": info.get("cardTerm")} if info.get("cardTerm") else {}),
                                    **({"level": info.get("level")} if info.get("level") else {}),
                                    # the qualitative shape's follow-ups, kept so the ten-point grade (ask/explainsgrade.py) reads them later
                                    **({"followups": list(info.get("followups"))[:3]} if isinstance(info.get("followups"), list) else {}), **extra}),
                        seconds, usage.get("input"), usage.get("output"), got["error"], UNMEASURED)
                    if score is not None and qset != "recheck":     # a recheck score is the share of checks met, not a grade: no training pair
                        qbank_pair(qset, qid, question, got["text"], score, info)
                    if new:                     # a first answer counts as asked; a re-ask of a not-measured one was already counted
                        await conn.execute("UPDATE ask_check_runs SET done = done + 1 WHERE id = $1", run_id)
                    if await conn.fetchval("SELECT status FROM ask_check_runs WHERE id = $1", run_id) == "stopped":
                        break
                if i < len(qs) - 1:
                    await asyncio.sleep(max(0.0, GAP_SECONDS - (time.monotonic() - started)))
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ask_check_runs SET status = CASE WHEN status = 'stopped' THEN 'stopped' ELSE 'done' END, finished_at = now(), "
                               "score = $2 WHERE id = $1", run_id, round(sum(scores) / len(scores), 1) if scores else None)
    except Exception as e:
        log.exception("ask check: run %s failed", run_id)
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ask_check_runs SET status = 'failed', finished_at = now(), note = $2, "
                               "score = $3 WHERE id = $1", run_id, type(e).__name__, round(sum(scores) / len(scores), 1) if scores else None)


FACT_SETS = ("facts", "indfin")
FACTS_SIZE = {"facts": 120, "indfin": 100}       # an estimate before the run (the facts set is read from FinLit's data when the run starts)


async def run_facts(app, run_id: int, style: str, cookie: Tuple[str, str], csrf: str, origin: str, host: str, only: Optional[List[str]], engine: str,
                    qset: str, limit: Optional[int], client: Any) -> None:
    """Task #617: the correctness test. Each answer is scored for being RIGHT (ask/factcheck.py): the figure FinLit's own data holds now (facts),
    or IndFin-Bench's answer judged by Claude (indfin)."""
    from . import factcheck
    pool = app.state.store.pool
    scores: List[float] = []
    transport = httpx.ASGITransport(app=app, client=("ask-check", 0))
    try:
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}", cookies={cookie[0]: cookie[1]},
                                     headers={"origin": origin, "x-csrf-token": csrf, "accept": "text/event-stream"}, timeout=QUESTION_SECONDS) as http:
            async def get(path: str) -> Any:
                r = await http.get(path, headers={"accept": "application/json"})
                return r.json() if r.status_code == 200 else None
            if qset == "facts":
                rows = await factcheck.live_rows(get)
            else:
                async with httpx.AsyncClient() as web:
                    rows = await factcheck.fetch_indfin(web)
            rows = [r for r in rows if not only or r["id"] in only][: limit or None]
            async with pool.acquire() as conn:
                await conn.execute("UPDATE ask_check_runs SET questions = $2 WHERE id = $1", run_id, len(rows))
            for i, row in enumerate(rows):
                started = time.monotonic()
                try:
                    async with http.stream("POST", "/api/ask", json={"question": row["question"], "variant": style, "check": True, "engine": engine}) as resp:
                        got = await read_stream(resp) if resp.status_code == 200 else {"text": "", "done": None, "error": f"HTTP {resp.status_code}"}
                except Exception as e:
                    got = {"text": "", "done": None, "error": type(e).__name__}
                seconds = round(time.monotonic() - started, 1)
                info = ((got.get("done") or {}).get("check") or {})
                res = await factcheck.score(row, got["text"], got["error"], client)
                scores.append(res["score"])
                usage = info.get("usage") or {}
                async with pool.acquire() as conn:
                    await conn.execute(
                        "INSERT INTO ask_check_answers (run_id, qid, question, kind, answer, score, checks, seconds, tokens_in, tokens_out, error) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, $10, $11) ON CONFLICT (run_id, qid) DO NOTHING",
                        run_id, row["id"], row["question"], row["kind"], got["text"], res["score"],
                        json.dumps({"fact": res, "tier": row.get("tier"), "engine": info.get("engine"), "model": info.get("model"), "level": info.get("level")}),
                        seconds, usage.get("input"), usage.get("output"), got["error"])
                    qbank_pair("indfin", row["id"], row["question"], got["text"], res["score"], info)
                    await conn.execute("UPDATE ask_check_runs SET done = done + 1 WHERE id = $1", run_id)
                    if await conn.fetchval("SELECT status FROM ask_check_runs WHERE id = $1", run_id) == "stopped":
                        break
                if i < len(rows) - 1:
                    await asyncio.sleep(max(0.0, GAP_SECONDS - (time.monotonic() - started)))
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ask_check_runs SET status = CASE WHEN status = 'stopped' THEN 'stopped' ELSE 'done' END, finished_at = now(), "
                               "score = $2 WHERE id = $1", run_id, round(sum(scores) / len(scores), 1) if scores else None)
    except Exception as e:
        log.exception("ask check: correctness run %s failed", run_id)
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ask_check_runs SET status = 'failed', finished_at = now(), note = $2, score = $3 WHERE id = $1", run_id,
                               type(e).__name__, round(sum(scores) / len(scores), 1) if scores else None)


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    style: str = Field(pattern="^(v1|v2)$")
    only: Optional[List[str]] = Field(default=None, max_length=120)
    engine: str = Field(default="claude", pattern="^(claude|openai|perplexity)$")
    qset: str = Field(default="fixed", pattern="^(fixed|bank|iris|facts|indfin|members|recheck)$")    # task #538: the 48 fixed questions, or the question bank's test set; #566: Iris head-to-head
    limit: Optional[int] = Field(default=None, ge=5, le=200)


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=NO_STORE)


@admin.get("")
async def runs(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT id, style, engine, model, qset, started_at, finished_at, started_by, questions, done, score, status, note "
                                                  "FROM ask_check_runs ORDER BY id DESC LIMIT 30")]
    from .variant import answer_v2_on
    from . import engine as engines
    st = request.app.state.settings
    return _reply({"runs": rows, "questions": len(QUESTIONS), "styleOn": "v2" if await answer_v2_on(request.app.state.store.pool) else "v1",
                   "gapSeconds": GAP_SECONDS, "engines": engines.keys(st), "sets": {"fixed": len(QUESTIONS), "bank": len(bank_rows()), "iris": len(irischeck.rows()), "recheck": len(recheck867.rows()), **FACTS_SIZE,
                                                                       "members": len(await member_rows(request.app.state.store.pool))}})


@admin.get("/{run_id}")
async def one(request: Request, run_id: int, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM ask_check_runs WHERE id = $1", run_id)
        if not r:
            return _reply({"status": "not_found", "detail": "No such run."}, 404)
        answers = [dict(a) for a in await conn.fetch("SELECT qid, question, kind, answer, score, checks, seconds, tokens_in, tokens_out, error "
                                                     "FROM ask_check_answers WHERE run_id = $1 ORDER BY at", run_id)]
    for a in answers:
        a["checks"] = json.loads(a["checks"]) if isinstance(a["checks"], str) else a["checks"]
    out: Dict[str, Any] = {"run": dict(r), "answers": answers}
    if (dict(r).get("qset") or "fixed") in ("bank", "members"):   # task #538: scores by bucket and intent; #821: the members' set the same way
        out["breakdown"] = bankcheck.breakdown(answers)
    elif (dict(r).get("qset") or "fixed") == "iris":        # task #566: pass / partial / fail per prompt next to the 6 Dec baseline and Iris
        out["breakdown"] = bankcheck.breakdown(answers)
        if any(glossary_term_of(a.get("checks") if isinstance(a.get("checks"), dict) else None) for a in answers):
            from . import companies
            await companies.ensure(request.app.state.store.pool)        # a regrade judges a Glossary definition with the company list loaded
        out["iris"] = irischeck.breakdown(answers)
    elif (dict(r).get("qset") or "fixed") == "recheck":     # task #867: each check's verdict, the fails, the checks left to the owner
        out["recheck"] = recheck867.breakdown(answers)
    elif (dict(r).get("qset") or "fixed") in FACT_SETS:     # task #617: right, partly right, wrong; by kind of figure (or IndFin-Bench tier)
        from . import factcheck
        facts = [{**((a.get("checks") or {}).get("fact") or {}), "kind": ((a.get("checks") or {}).get("tier") or a.get("kind"))} for a in answers]
        out["facts"] = factcheck.summary([f for f in facts if "verdict" in f])
    return _reply(out)


@admin.post("")
async def start(request: Request, body: StartIn, ctx: Ctx = Depends(admin_ctx)) -> Response:
    app, st = request.app, request.app.state.settings
    from . import engine as engines
    if not engines.keys(st).get(body.engine):
        return _reply({"status": "not_enabled", "detail": f"{engines.NAMES[body.engine]}'s key ({engines.KEY_NAMES[body.engine]}) is not set on this server."
                       if body.engine != "claude" else "FinLit AI's key is not set on this server."}, 503)
    model = engines.model_of(body.engine, st, await engines.setting(app.state.store.pool))
    async with app.state.store.pool.acquire() as conn:
        if await conn.fetchval("SELECT count(*) FROM ask_check_runs WHERE status = 'running' AND started_at > now() - interval '2 hours'"):
            return _reply({"status": "busy", "detail": "A check is already running. Wait for it, or stop it."}, 409)
        n = (FACTS_SIZE[body.qset] if body.qset in FACT_SETS else len(bank_rows(body.limit, body.only)) if body.qset == "bank" else len(irischeck.rows(body.only)) if body.qset == "iris"
             else len(recheck867.rows(body.only)) if body.qset == "recheck"
             else len(await member_rows(app.state.store.pool, body.limit, body.only)) if body.qset == "members"
             else len([q for q in QUESTIONS if not body.only or q[0] in body.only]))
        run_id = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset) VALUES ($1, $2, $3, $4, $5, $6) RETURNING id",
                                     body.style, ctx.email, n, body.engine, model, body.qset)
    from ..auth.service import cookie_name
    name = cookie_name(st)
    cookie = request.cookies.get(name, "")
    spawn(run(app, run_id, body.style, (name, cookie), request.headers.get("x-csrf-token", ""), request.headers.get("origin", ""),
              request.headers.get("host", "localhost"), body.only, body.engine, body.qset, body.limit))
    return _reply({"id": run_id, "questions": n, "minutes": round(n * GAP_SECONDS / 60, 1)}, 202)


class HandIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    qid: str = Field(min_length=1, max_length=40)
    verdict: Literal["pass", "partial", "fail", "gap"]
    # "local": read by a session on a test database before the first live run (the coordinator, 22 Dec 2026), shown apart from a person's Console read
    source: Literal["console", "local"] = "console"


@admin.post("/{run_id}/hand")
async def hand(request: Request, run_id: int, body: HandIn, ctx: Ctx = Depends(admin_ctx)) -> Response:
    """The head-to-head's hand-read check (22 Dec 2026): a person's verdict on one answer of a run, kept on that answer next to the grader's
    (checks.hand: the verdict and when; never who). irischeck.handread counts the agreement."""
    async with request.app.state.store.pool.acquire() as conn:
        n = await conn.fetchval(
            "WITH u AS (UPDATE ask_check_answers SET checks = coalesce(checks, '{}'::jsonb) || jsonb_build_object('hand', "
            "jsonb_build_object('verdict', $3::text, 'source', $4::text, 'at', now())) WHERE run_id = $1 AND qid = $2 RETURNING 1) SELECT count(*) FROM u",
            run_id, body.qid, body.verdict, body.source)
    if not n:
        return _reply({"status": "not_found", "detail": "No such answer in this run."}, 404)
    return _reply({"id": run_id, "qid": body.qid, "hand": body.verdict, "source": body.source})


@admin.post("/{run_id}/stop")
async def stop(request: Request, run_id: int, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE ask_check_runs SET status = 'stopped' WHERE id = $1 AND status = 'running'", run_id)
    return _reply({"id": run_id, "status": "stopped"})


FIXED_ENGINES = ("guard", "refusal", "fixed")      # a fixed reply (the guard, the advice reply, the no-estimates reply) reads nothing by design


async def held_for(pool: Any, question: str, symbol: Optional[str], engine: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """What FinLit holds for a question (ask/owncheck.py: its industry report, the company's filed KPI values); None for a fixed reply, and when it
    cannot be read, so a store that cannot be read never costs an answer points."""
    if engine in FIXED_ENGINES:
        return None
    from . import owncheck      # 24 Dec 2026: imported here, as own_apply does (it was missing, so every call raised NameError, swallowed below)
    try:
        async with pool.acquire() as conn:
            return await owncheck.holds(conn, question, symbol)
    except (asyncpg.exceptions.PostgresError, asyncpg.exceptions.InterfaceError, OSError, asyncio.TimeoutError) as e:
        # the registry tables missing on an older database, or a busy pool: not read. A fault in the code raises (it is never "not read").
        log.warning("ask check: what FinLit holds was not read (%s)", type(e).__name__)
        return None


def own_apply(fixed: Dict[str, Any], text: str, held: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The fixed checks' result with #868's reading order applied (ask/owncheck.py apply)."""
    from . import owncheck
    return owncheck.apply(fixed, text, held)
