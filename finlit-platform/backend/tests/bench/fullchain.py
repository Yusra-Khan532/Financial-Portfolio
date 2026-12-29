"""The full-chain bench (the coordinator, 26 Dec 2026, after sealed set 5): ONE harness for every FinLit AI measurement from now on, used by
B3, OWN-AI and B7 alike. It asks through the real route, POST /api/ask, as a signed-in member with no engine key, so the live chain runs in
its live order: the guards and the no-advice rule, every answer card in cards.py, OWN-AI's ladder, B7's company explainer and the no-key
composer. Nothing in the chain is called directly or skipped.

Only the company data is served, from invented companies (never a real company's figures): the member gateway's reads of the company routes
(/api/stocks/<sym>..., /api/kpi-registry/company/<sym>, /api/taxonomy/company/<sym>, /api/stocks/search-index) answer from a set's
companies; a company route of a company the set does not name answers empty (not held). Every other read (the Glossary, FinLit Learn,
market pages) goes to the real app, as live.

    companies = {"VEGAMOT": company("Vega Motors Ltd", ("Automobile and Auto Components", "Automobiles", "Passenger Cars & Utility Vehicles"),
                                    registry="Automobiles", quarters={"net_profit": [500, 460]}, kpis={"vol_pv": [(124000, "1,24,000 units"),
                                    (117000, "1,17,000 units")]})}
    replies = await run(app, companies, ["Vega Motors is selling fewer cars, correct?"])

Run a set: tests/bench/run_bench.py (see its docstring). Measurement only; never part of the test suite's pass or fail."""
from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Sequence, Tuple

QUARTERS = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
ENDS = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
FY_Q = {"2025-09-30": "Q2 FY26", "2025-12-31": "Q3 FY26", "2026-03-31": "Q4 FY26", "2026-06-30": "Q1 FY27", "2026-09-30": "Q2 FY27"}
QUOTE = {"price": 300.0, "changePct": -0.6, "asOf": "2026-12-26T15:30:00"}        # every live company card carries a price
RANGE52 = {"high": 360.0, "low": 240.0}


def company(name: str, cls: Tuple[str, str, str], *, registry: Optional[str] = None, quarters: Optional[Dict[str, List[Any]]] = None,
            yearly: Optional[Dict[str, Dict[str, Any]]] = None, kpis: Optional[Dict[str, Any]] = None, metrics: Sequence[Dict[str, Any]] = (),
            ratios: Optional[Dict[str, Any]] = None, about: Optional[str] = None, quote: Optional[Dict[str, Any]] = None,
            extra: Optional[Dict[str, Any]] = None, periods: Optional[Sequence[str]] = None,
            feed: Sequence[Dict[str, Any]] = (), docs: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """One invented company. `quarters`: {row: values oldest first}, aligned to the LAST len(values) of QUARTERS (Sep 2025 .. Sep 2026);
    `yearly`: {"pl": {"periods": [...], "rows": {...}}, "bs": ...}; `kpis`: {registry id: [(value, "valueText"), ... newest first] or
    "blank"}, newest = Q2 FY27, on consecutive quarters unless a third item names the period end ("2025-09-30"); `about`: the published brief's About line; `extra`: any other route path -> answer; `periods`: the quarter
    labels the values stand for, when not the last ones (["Sep 2025", "Sep 2026"]); `feed`: News & filings items ({"kind": "news" | "document" |
    "result", "date", "category", "title", "summary", "link"}), served by /api/feed for this symbol; `docs`: documents whose text FinLit holds
    ({"kind": "Annual report" | "Investor presentation" | "Call transcript", "title", "filed", "link", "pages": [...]}), written into the test
    database's document store before the questions (docstore.put_pages), as the nightly reader would."""
    return {"name": name, "cls": cls, "registry": registry, "quarters": quarters or {}, "yearly": yearly, "kpis": kpis or {},
            "metrics": list(metrics), "ratios": ratios or {}, "about": about, "quote": quote or QUOTE, "extra": extra or {},
            "periods": list(periods) if periods else None, "feed": list(feed), "docs": list(docs)}


def _fin(c: Dict[str, Any]) -> Dict[str, Any]:
    rows = c["quarters"]
    n = max((len(v) for v in rows.values()), default=0)
    out: Dict[str, Any] = {"meta": {"statement": "consolidated"}}
    if n:
        labels = c.get("periods") or QUARTERS[-n:]
        out["quarterly"] = {"pl": {"periods": labels, "periodEnds": [ENDS[QUARTERS.index(p)] for p in labels],
                                   "rows": {k: ([None] * (n - len(v)) + list(v)) for k, v in rows.items()}}}
    if c["yearly"]:
        out["yearly"] = c["yearly"]
    return out if n or c["yearly"] else {}


def _cells(spec: Any) -> List[Dict[str, Any]]:
    ends = ENDS[::-1]
    if spec == "blank":
        return [{"quarter": FY_Q[e], "periodEnd": e, "value": None, "status": "not_filed", "reason": "not_printed",
                 "why": "Not read from the results filing of 24 Oct 2026; the figure is in the filing.",
                 "document": {"kind": "Results filing", "filed": "2026-10-24"}} for e in ends[:2]]
    out = []
    for x, e in zip(spec, ends):                           # (value, text) on consecutive quarters, or (value, text, period end) where named
        v, t, e = (x[0], x[1], x[2]) if len(x) > 2 else (x[0], x[1], e)
        out.append({"quarter": FY_Q[e], "periodEnd": e, "value": v, "valueText": t, "status": "filed",
                    "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}})
    return out


def _registry(sym: str, c: Dict[str, Any]) -> Dict[str, Any]:
    if not c["registry"]:
        return {}
    from finlit.kpireg import registry as R
    ind = next(v for v in vars(R).values() if type(v).__name__ == "Industry" and v.name == c["registry"])
    return {"symbol": sym, "industry": ind.name, "basicIndustry": c["cls"][2],
            "kpis": [{"id": k.id, "name": k.name, "definition": k.definition, "unit": k.unit, "appliesTo": list(k.applies or [])} for k in ind.kpis],
            "company": {"name": c["name"], "symbol": sym, "basicIndustry": c["cls"][2], "kpis": {k: _cells(v) for k, v in c["kpis"].items()}}}


def routes(companies: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Every company route the set serves, path -> answer, in the live routes' shapes."""
    out: Dict[str, Any] = {"/api/stocks/search-index": {"rows": [[s, c["name"]] for s, c in companies.items()]}}
    for s, c in companies.items():
        sector, industry, basic = c["cls"]
        out[f"/api/stocks/{s}"] = {"symbol": s, "profile": {"name": c["name"], "sector": sector, "industry": industry, "subIndustry": basic},
                                   "quote": c["quote"], "range52": RANGE52, "keyMetrics": c["metrics"]}
        out[f"/api/stocks/{s}/financials"] = _fin(c)
        out[f"/api/stocks/{s}/ratios"] = c["ratios"]
        out[f"/api/taxonomy/company/{s}"] = {"symbol": s, "sector": sector, "industry": industry, "basic_industry": basic}
        out[f"/api/kpi-registry/company/{s}"] = _registry(s, c)
        out[f"/api/stocks/{s}/brief"] = ({"symbol": s, "name": c["name"], "state": "published", "asOf": "2026-12-20", "brief": {
            "status": "auto", "about": [{"text": c["about"], "cites": [{"doc": "AR", "page": 3}]}],
            "docs": {"AR": {"title": "Annual report 2025-26", "kind": "Annual report", "date": "2026-06-15"}}}}
            if c["about"] else {"symbol": s, "state": "empty", "reason": "in review"})
        out.update(c["extra"])
    return out


_COMPANY_ROUTE = re.compile(r"^/api/(?:stocks/(?!search-index)[^/?]+|kpi-registry/company/[^/?]+|taxonomy/company/[^/?]+|insider/[^/?]+)")


@contextmanager
def served(companies: Dict[str, Dict[str, Any]], asked: Optional[List[str]] = None):
    """The member gateway answers the set's company routes; a company route of any other company answers empty; every other read goes to
    the real app. The company-name index cache is emptied before and after, so the set's names are the ones known."""
    from finlit.ask import companies as C
    from finlit.ask.gateway import MemberGateway
    table = routes(companies)
    real = MemberGateway.json

    async def json_(self, path, params=None, *, method="GET", body=None, subject="That"):
        bare = path.split("?", 1)[0]
        if asked is not None:
            asked.append(bare)
        if method == "GET" and bare in table:
            return json.loads(json.dumps(table[bare]))            # a fresh copy each read, as over the wire
        if method == "GET" and bare == "/api/feed" and str((params or {}).get("symbol") or "").upper() in companies:
            c = companies[str(params["symbol"]).upper()]
            kind = (params or {}).get("kind")
            items = [dict(i, symbol=str(params["symbol"]).upper(), company=c["name"]) for i in c.get("feed") or [] if not kind or i.get("kind") in str(kind).split(",")]
            return {"items": items[: int((params or {}).get("limit") or 60)]}
        if method == "GET" and (bare == "/api/stocks/search-index" or _COMPANY_ROUTE.match(bare)):
            return {}                                             # a company route the set does not serve: not held
        return await real(self, path, params, method=method, body=body, subject=subject)
    C._cache.update(at=0.0, names=[], symbols=set())
    MemberGateway.json = json_
    try:
        yield table
    finally:
        MemberGateway.json = real
        C._cache.update(at=0.0, names=[], symbols=set())


def _sse(text: str) -> List[Tuple[str, Any]]:
    out = []
    for chunk in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in chunk.split("\n") if ": " in line)
        if "event" in lines:
            out.append((lines["event"], json.loads(lines.get("data") or "null")))
    return out


def reply_of(events: Sequence[Tuple[str, Any]]) -> str:
    """The answer as the member finally sees it: text pieces, a replace starting it over."""
    out = ""
    for e, d in events:
        if e == "text":
            out += d.get("text", "")
        elif e == "replace":
            out = d.get("text", "")
    return out.strip()


async def _clear(redis: Any) -> None:
    """Every Redis key but the sign-in sessions: no answer cache, rate limit or allowance carried from one question to the next."""
    keys = [k async for k in redis.scan_iter(count=500) if not (k.decode() if isinstance(k, bytes) else k).startswith("sess:")]
    for i in range(0, len(keys), 500):
        await redis.delete(*keys[i:i + 500])


async def put_docs(app: Any, companies: Dict[str, Dict[str, Any]]) -> int:
    """Each set company's documents written into the test database's document store (docstore.put_pages), as the nightly reader would. Returns
    how many were kept."""
    from datetime import date
    from finlit.ask import docstore
    n = 0
    for s, c in companies.items():
        for d in c.get("docs") or []:
            n += bool(await docstore.put_pages(app.state.store, d["link"], s, d["kind"], d.get("title"), date.fromisoformat(d["filed"]), d["pages"]))
    return n


async def run(app: Any, member: Any, companies: Dict[str, Dict[str, Any]], questions: Sequence[Any], explain: bool = True) -> List[Dict[str, Any]]:
    """Each question asked once through POST /api/ask, each by a NEW signed-in member from `member()` (an async factory returning a client), so
    no earlier question is carried over; ASK_EXPLAIN as given, answer cards on (as live). A question is a string, or (question, page symbol).
    Returns [{"question", "symbol", "status", "text", "done", "asked"}], in order."""
    from finlit.ask import explainswitch
    old = {k: os.environ.get(k) for k in ("ASK_EXPLAIN", "ASK_CARDS")}
    os.environ["ASK_EXPLAIN"] = "on" if explain else "off"
    os.environ["ASK_CARDS"] = "on"
    out = []
    await put_docs(app, companies)
    try:
        for item in questions:
            q, page = (item, None) if isinstance(item, str) else (item[0], item[1])
            asked: List[str] = []
            explainswitch._request.set(None)
            await _clear(app.state.store.redis)
            client = await member()
            with served(companies, asked):
                r = await client.post("/api/ask", json={"question": q, **({"symbol": page} if page else {})})
            await client.aclose()
            ev = _sse(r.text) if r.status_code == 200 else []
            done = next((d for e, d in reversed(ev) if e == "done"), {})
            out.append({"question": q, "symbol": page, "status": r.status_code, "text": reply_of(ev) if ev else r.text, "done": done,
                        "asked": asked})
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return out
