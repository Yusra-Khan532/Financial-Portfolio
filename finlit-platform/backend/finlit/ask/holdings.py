"""Task #561: FinLit AI screens an index by the change in who owns its companies (docs/ASK-AI.md "Shareholding screen").

FinLit stored each company's quarterly shareholding, and the AI could read it one company at a time, but it could not answer "Nifty 50 stocks where
FPI fell more than 1 point last quarter" or "Nifty 500 companies whose promoter pledge rose more than 5 points": it said it could not produce the
list. This tool reads the site's own route, as the member (ask/gateway.py), like every other tool:

    screen_shareholding(index, from?, to?, conditions?, show?, limit?)    GET /api/ownership/screen (finlit/holdings_screen.py)

Each condition is {holder, change_above | change_below | now_above | now_below}; the route says which quarters were compared, the source and the
as-of date, lists every company it could not check with the reason ("no filing / new listing ..."), never as 0. Mutual funds (task #892) are
each company's own Mutual Funds line of its shareholding pattern, read from the filing and still counted inside DII; a company whose mutual
fund figures are not read yet is listed with that reason, and when none of the screen's companies has them the condition is said to be not
applied, with DII shown under its own name."""

from __future__ import annotations

from typing import Any, Dict, List

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out, Tool

HOLDER_KEYS = ["promoter", "fii", "dii", "mf", "public", "government", "pledge", "lock_in"]
OPS = {"change_above": ("change", ">"), "change_below": ("change", "<"), "now_above": ("now", ">"), "now_below": ("now", "<")}
QUARTER = {"type": "string", "minLength": 4, "maxLength": 20,
           "description": "A quarter end: 'Sep 2026', '2026-09' or 'Q2 FY27'. Optional: `to` defaults to the newest quarter most members have filed, "
                          "`from` to the quarter before `to`."}
CONDITION = {
    "type": "object", "additionalProperties": False, "required": ["holder"],
    "properties": {
        "holder": {"type": "string", "enum": HOLDER_KEYS,
                   "description": "promoter; fii (foreign institutions, FII/FPI); dii (domestic institutions: mutual funds, insurers, banks, pension "
                                  "funds); mf (mutual funds alone: the Mutual Funds line of each company's shareholding pattern, read from the "
                                  "filing, also counted inside DII; a company not read yet is listed with that reason); public (retail and others); "
                                  "government; pledge (% of promoter shares pledged); lock_in (% of all shares under lock-in)"},
        "change_above": {"type": "number", "description": "Newer quarter minus older, in percentage points, above this (rose more than 1 pt: 1)"},
        "change_below": {"type": "number", "description": "Change below this (fell more than 1 pt: -1)"},
        "now_above": {"type": "number", "description": "The newer quarter's figure above this %"},
        "now_below": {"type": "number", "description": "The newer quarter's figure below this %"},
    },
}
PROPS = {
    "index": {"type": "string", "minLength": 2, "maxLength": 60,
              "description": "The index whose members are screened, by name or code: Nifty 50, Nifty Next 50, Nifty 100, Nifty 200, Nifty 500, "
                             "Nifty Midcap 150, Nifty Smallcap 250, Nifty Bank, Nifty IT, Nifty Pharma, Nifty FMCG, Nifty Auto, Nifty Metal, "
                             "Nifty PSU Bank, Nifty Financial Services, Nifty Energy, Nifty Realty and the other NSE sector indices"},
    "from": QUARTER, "to": QUARTER,
    "conditions": {"type": "array", "maxItems": 6, "items": CONDITION,
                   "description": "All must hold. Leave out to list every member with its change, the largest move first."},
    "show": {"type": "array", "maxItems": 8, "items": {"type": "string", "enum": HOLDER_KEYS},
             "description": "Extra holders to show beside the conditions' own"},
    "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50, "description": "Most companies listed"},
}
SOURCE = "FinLit's stored quarterly shareholding filings (the Ownership section of each company page), screened across an index"


def where_of(conditions: List[Dict[str, Any]]) -> str:
    """[{holder: fii, change_below: -1}, {holder: promoter, now_above: 50}] -> "fii.change<-1,promoter.now>50"."""
    parts: List[str] = []
    for c in conditions or []:
        if not c.get("holder"):
            raise ToolError("Each condition needs a holder: promoter, fii, dii, mf, public, government, pledge or lock_in.")
        bounds = [(k, c[k]) for k in OPS if c.get(k) is not None]
        if not bounds:
            raise ToolError(f"The condition on {c.get('holder')} has no bound: give change_above, change_below, now_above or now_below.")
        for k, v in bounds:
            on, op = OPS[k]
            parts.append(f"{c['holder']}.{on}{op}{float(v):g}")
    return ",".join(parts)


async def screen_shareholding(gw: Gateway, a: Dict[str, Any]) -> Out:
    params: Dict[str, Any] = {"index": a["index"], "limit": a.get("limit") or 50}
    where = where_of(a.get("conditions") or [])
    if where:
        params["where"] = where
    if a.get("show"):
        params["show"] = ",".join(a["show"])
    for k in ("from", "to"):
        if a.get(k):
            params[k] = a[k]
    d = await gw.json("/api/ownership/screen", params, subject="The shareholding screen")
    notes = list(d.pop("notes", []) or [])
    notes.append("Say which quarters were compared, the source and the as-of date; list the companies not checked with their reason (never as 0); "
                 "if a condition was not applied (notApplied), say so first and never put the DII figure under a mutual fund label.")
    if "mf" in (d.get("columns") or {}):
        notes.append("The mf column is mutual funds alone, from each company's own shareholding pattern; answer the mutual fund question with it, "
                     "and name DII only as DII.")
    return Out(d, as_of=d.get("asOf"), source=d.pop("source", None) or SOURCE, routes=["/api/ownership/screen"], notes=notes)


TOOLS = [
    Tool("screen_shareholding", "Shareholding screen",
         "Screen an index's companies (Nifty 50, 100, 500, Nifty Bank, Nifty IT and the other NSE indices) by the quarter-on-quarter change in who "
         "owns them: promoters, FII/FPI, DII, retail, government, promoter pledge and lock-in, from FinLit's stored quarterly shareholding filings. "
         "Use it for any question across many companies about ownership moves, e.g. 'Nifty 50 stocks where FPI fell more than 1 pt from Jun to Sep "
         "2026', 'Nifty 500 promoter pledge up more than 5 pts', 'FII change in Nifty IT stocks' (no condition: every member with its change). "
         "Mutual funds alone (mf) come from each company's own shareholding pattern; companies not read yet are listed with the reason.",
         PROPS, screen_shareholding, ["index"]),
]
DOING = {"screen_shareholding": "Screening the index by shareholding"}
