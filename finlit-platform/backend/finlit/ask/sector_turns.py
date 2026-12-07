"""Task #562 (6 Dec 2026): FinLit AI reads Sector Pulse's history and NSDL's fortnightly FPI flows by sector, so "which sectors turned from weak to
broad-based strength in November, and was it FII- or DII-led?" gets one dated, sourced answer (docs/ASK-AI.md "Sector Pulse history and flows").

    get_sector_history(show, month? | start? end?, slug?)
        /api/sector-history[?show=sectors]   every group's state and breadth on each session of the last six months (Gold and Platinum, like the
                                             page); read here as week closes (Friday, or the week's last session) over the window asked
        /api/flows/sectors                   NSDL's fortnightly sector-wise FPI report (finlit/flows_sectors.py): net equity investment by sector
        /api/flows                           NSDL's daily FII and DII figures, all sectors together (for the same fortnight's market-wide context)

What it works out, so the model only has to say it: each group's state at every week close of the window (and the close before it, the baseline),
how many of every 100 of its stocks were above their near-term trend, every shift into broad strength (Confirmed, or a broad rebound: Thrust C /
Thrust CAP) with its first day, whether the group was weak (Washout or Fading) just before, and for each shift the NSDL fortnight that holds its
first day (and the one before), FPIs' net buying of that sector in it, the market-wide FII and DII figures over the same days, and the part no
official figure explains (DIIs are not published by sector). A week or a fortnight with no data is listed with its reason. Nothing is advice."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out, Tool
from ..flows import MARKET, basis_text
from ..sector_history import week_ends

SOURCE = ("FinLit's Sector Pulse history (NSE daily prices, equal-weighted sector and industry groups; finlitventures.com/sectors), NSDL's fortnightly "
          "sector-wise FPI report, and the daily FII and DII cash-market figures on finlitventures.com/fii-dii (NSE provisional or NSDL, as each total says)")
FPI_BASIS = ("NSDL's fortnightly sector-wise FPI report: FPIs' net investment in the sector's equity, Rs crore, all routes (stock exchanges and "
             "primary-market issues), for the fortnight's dates")
BOARD = {"sold_off": "Washout", "losing": "Fading", "no_signal": "Neutral", "bouncing": "Thrust C", "crash": "Thrust CAP", "rising": "Confirmed"}
MEANING = {"Washout": "heavily sold; no broad rebound yet (the chart's 'Below trend')", "Fading": "a rebound or trend lost its breadth ('Losing steam')",
           "Neutral": "no washout, rebound or broad trend ('No clear signal')", "Thrust C": "a broad rebound after a washout ('Bouncing back')",
           "Thrust CAP": "a broad rebound after a capitulation ('Bouncing back after a deep fall')",
           "Confirmed": "most stocks trending up together, broad-based strength ('Rising together')"}
WEAK = ("sold_off", "losing")
STRONG = ("rising", "bouncing", "crash")
LOOKBACK = 20                    # sessions before a shift in which a Washout or Fading reading makes it a shift "from weak"
WEEKS_DEFAULT = 8
NO_READING = "no reading"
NO_READING_WHY = "'no reading': the group had too few counted stocks that week, or its history starts later."
DATE = r"^\d{4}-\d{2}-\d{2}$"
PROPS = {
    "show": {"type": "string", "enum": ["sectors", "industries"], "default": "sectors",
             "description": "sectors: NSE's 22 sectors (the ones NSDL reports FPI flows for); industries: the finer NSE industry groups"},
    "month": {"type": "string", "pattern": r"^\d{4}-\d{2}$", "maxLength": 7, "description": "Optional: a calendar month, YYYY-MM (e.g. 2026-11 for November 2026)"},
    "start": {"type": "string", "pattern": DATE, "maxLength": 10, "description": "Optional: the first day of the window, YYYY-MM-DD (instead of month)"},
    "end": {"type": "string", "pattern": DATE, "maxLength": 10, "description": "Optional: the last day of the window, YYYY-MM-DD"},
    "slug": {"type": "string", "minLength": 1, "maxLength": 80, "description": "Optional: one sector or industry by name (e.g. healthcare, capital goods)"},
}


def _fmt(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and"))


def window(a: Dict[str, Any], dates: List[str]) -> Tuple[date, date, List[str]]:
    """(start, end, notes) from month, or start/end, else the last WEEKS_DEFAULT weeks of the history."""
    notes: List[str] = []
    last = date.fromisoformat(dates[-1])
    if a.get("month"):
        y, m = (int(x) for x in a["month"].split("-"))
        if not 1 <= m <= 12:
            raise ToolError("month must be YYYY-MM with a month from 01 to 12.")
        start = date(y, m, 1)
        end = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
    elif a.get("start") or a.get("end"):
        try:
            start = date.fromisoformat(a["start"]) if a.get("start") else last - timedelta(weeks=WEEKS_DEFAULT)
            end = date.fromisoformat(a["end"]) if a.get("end") else last
        except ValueError:
            raise ToolError("start and end must be real dates, YYYY-MM-DD.")
    else:
        end = last
        start = last - timedelta(weeks=WEEKS_DEFAULT) + timedelta(days=1)
    if start > end:
        start, end = end, start
    first = date.fromisoformat(dates[0])
    if start < first:
        notes.append(f"Sector Pulse history holds the last six months of sessions, from {_fmt(first)} to {_fmt(last)}; the window asked starts "
                     f"{_fmt(start)}, so weeks before {_fmt(first)} have no reading.")
    if end > last:
        notes.append(f"The latest session in Sector Pulse history is {_fmt(last)}; days after it have no reading yet.")
    return start, end, notes


def _weeks_missing(start: date, end: date, dates: List[str]) -> List[Dict[str, str]]:
    """Calendar weeks (Monday to Friday) inside the window with no stored session, each with its reason."""
    have = {date.fromisoformat(d).isocalendar()[:2] for d in dates}
    first, last = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    out, mon = [], start - timedelta(days=start.weekday())
    while mon <= end:
        fri = mon + timedelta(days=4)
        if mon.isocalendar()[:2] not in have and fri >= start:
            why = ("before the six months Sector Pulse history holds" if fri < first else "after the latest session in the history" if mon > last
                   else "no trading session of that week is in the stored history (a market holiday week or a gap in the nightly build)")
            out.append({"week": f"week of {_fmt(mon)}", "reason": why})
        mon += timedelta(days=7)
    return out


def _r(v: Any) -> Optional[float]:
    return round(float(v), 1) if isinstance(v, (int, float)) and v == v else None


def _shifts(g: Dict[str, Any], dates: List[str], lo: int, hi: int) -> List[Dict[str, Any]]:
    """Every session in [lo, hi] on which the group moved into broad strength from a state that was not."""
    st, br = g["states"], g.get("rising") or [None] * len(dates)
    out = []
    for i in range(max(lo, 1), hi + 1):
        if st[i] in STRONG and st[i - 1] is not None and st[i - 1] not in STRONG:
            weak = [j for j in range(max(0, i - LOOKBACK), i) if st[j] in WEAK]
            out.append({"firstDay": dates[i], "from": BOARD[st[i - 1]], "to": BOARD[st[i]],
                        "lastWeakDay": dates[weak[-1]] if weak else None, "fromWeak": bool(weak),
                        "nearTermBreadthBefore": _r(br[i - 1]), "nearTermBreadthOnTheDay": _r(br[i])})
    return out


async def _try(coro) -> Tuple[Any, Optional[str]]:
    try:
        return await coro, None
    except ToolError as e:
        return None, str(e)


def _sector_of_industry() -> Dict[str, str]:
    from .. import taxonomy
    return {taxonomy.key(v["industry"]): v["sector"] for v in taxonomy.tree()["by"]["industry"].values()}


def _fortnight_for(fortnights: List[Dict[str, Any]], d: date) -> Optional[Dict[str, Any]]:
    return next((f for f in fortnights if f["start"] <= d.isoformat() <= f["end"]), None)


def _fpi_cell(f: Optional[Dict[str, Any]], sector: str, d: date) -> Dict[str, Any]:
    if f is None:
        start = d.replace(day=1) if d.day <= 15 else d.replace(day=16)
        return {"fortnight": f"from {_fmt(start)}", "status": "missing", "reason": "Outside the fortnights FinLit keeps from NSDL (about 13 months)."}
    base = {"fortnight": f["label"]}
    if f["status"] != "ok":
        return {**base, "status": "missing", "reason": f.get("reason")}
    row = next((x for x in f.get("sectors") or [] if _key(x["sector"]) == _key(sector)), None)
    if row is None:
        return {**base, "status": "missing", "reason": f"NSDL's report for {f['label']} has no row named {sector}."}
    net, hold = row.get("equityNetCr"), row.get("equityHoldingsCr")
    return {**base, "status": "ok", "fpiEquityNetCr": round(net) if isinstance(net, (int, float)) else None,
            "netAsPctOfFpiHoldings": round(net / hold * 100, 2) if isinstance(net, (int, float)) and hold else None}


def _market(days: List[Dict[str, Any]], start: str, end: str) -> Dict[str, Any]:
    """Market-wide FII and DII net over [start, end] from the flows page's daily figures (all sectors together, cash market), each total with
    its source (NSE provisional, NSDL or entered from the exchange's report, as /api/flows marks each day) and its first and last session."""
    span = sorted((x for x in days if isinstance(x, dict) and start <= str(x.get("d")) <= end), key=lambda x: str(x.get("d")))
    if not span:
        return {"status": "missing", "reason": "No daily FII/DII figure is stored for these days."}
    out: Dict[str, Any] = {"sessions": len(span), "from": str(span[0].get("d")), "to": str(span[-1].get("d"))}
    for side, key in (("fii", "fiiNetCr"), ("dii", "diiNetCr")):
        cells = [x.get(side) or {} for x in span]
        vals = [c.get("net") for c in cells]
        out[key] = round(sum(vals)) if all(isinstance(v, (int, float)) for v in vals) else None
        srcs = [(c.get("src") if c.get("src") in ("nse", "nsdl", "manual") else "nsdl") for c in cells if isinstance(c.get("net"), (int, float))]
        counts = {k: srcs.count(k) for k in ("nse", "nsdl", "manual")}       # the order /api/flows uses
        out[side + "Source"] = basis_text(counts)
    if out["fiiNetCr"] is None or out["diiNetCr"] is None:
        out["reason"] = "A day inside the fortnight has no FII or DII figure, so no total is given rather than a part-sum."
    return out


async def get_sector_history(gw: Gateway, a: Dict[str, Any]) -> Out:
    show = a.get("show") or "sectors"
    notes: List[str] = []
    hist, why = await _try(gw.json("/api/sector-history", {"show": show}, subject="Sector Pulse history"))
    if hist is None and show == "sectors" and "plan" not in (why or "").lower():
        hist2, why2 = await _try(gw.json("/api/sector-history", {"show": "industries"}, subject="Sector Pulse history"))
        if hist2 is not None:
            notes.append(f"The Sectors view's history could not be read ({why}); this is the Industries view.")
            hist, why, show = hist2, None, "industries"
    flows, fwhy = await _try(gw.json("/api/flows/sectors", subject="NSDL's fortnightly FPI flows by sector"))
    market, mwhy = await _try(gw.json("/api/flows", subject="FII and DII flows"))
    fortnights = [f for f in (flows or {}).get("fortnights") or [] if isinstance(f, dict)]
    days = (market or {}).get("days") or []
    dii_note = (flows or {}).get("dii", {}).get("reason") or ("Domestic institutions (DIIs) are not reported by sector by any official source, so no DII figure "
                                                                "by sector exists; never estimate one.")
    usable = isinstance(hist, dict) and hist.get("dates") and hist.get("groups")
    if not usable:
        reason = why or (hist or {}).get("reason") or "Sector Pulse history is not loaded yet."
        data = {"show": show, "sectorHistory": {"available": False, "reason": reason},
                "fpiFlowsBySector": [{"fortnight": f["label"], "status": f["status"], **({"reason": f.get("reason")} if f["status"] != "ok" else
                                     {"sectors": {x["sector"]: x.get("equityNetCr") for x in f.get("sectors") or []}})} for f in fortnights[:4]],
                "diiBySector": {"available": False, "reason": dii_note}}
        if fwhy:
            data["fpiFlowsBySectorUnavailable"] = fwhy
        return Out(data, as_of=(flows or {}).get("coverage", {}).get("to"), source=SOURCE, routes=["/api/sector-history", "/api/flows/sectors"],
                   notes=notes + [f"Sector Pulse history could not be read: {reason}", "Describe; never advise."])
    dates: List[str] = list(hist["dates"])
    start, end, wnotes = window(a, dates)
    notes += wnotes
    ends = week_ends(dates)
    in_win = [i for i in ends if start.isoformat() <= dates[i] <= end.isoformat()]
    before = [i for i in ends if dates[i] < start.isoformat()]
    cols = ([before[-1]] if before else []) + in_win
    lo = next((i for i, d in enumerate(dates) if d >= start.isoformat()), len(dates))
    hi = max((i for i, d in enumerate(dates) if d <= end.isoformat()), default=-1)
    groups = [g for g in hist["groups"] if isinstance(g, dict) and isinstance(g.get("states"), list) and len(g["states"]) == len(dates)]
    if a.get("slug"):
        want = _key(a["slug"])
        pick = [g for g in groups if want in (_key(g.get("name", "")), _key(g.get("slug", "")))] or \
               [g for g in groups if want and want[:4] in _key(g.get("name", ""))]
        if len(pick) != 1:
            return Out({"show": show, "found": False, "asked": a["slug"], "matches": [g["name"] for g in pick][:12], "groups": [g["name"] for g in groups]},
                       as_of=hist.get("date"), source=SOURCE, routes=["/api/sector-history"],
                       notes=notes + ["No single group matches; ask again with one of `matches` (or a name from `groups`)."])
        groups = pick
    sector_of = _sector_of_industry() if show == "industries" else {}
    weekly, shifts = [], []
    for g in groups:
        st, br = g["states"], g.get("rising") or [None] * len(dates)
        weekly.append({"name": g["name"], "weekly": " > ".join(
            (BOARD.get(st[i], NO_READING) if st[i] else NO_READING) + (f" ({br[i]:.0f})" if isinstance(br[i], (int, float)) and br[i] == br[i] else "")
            for i in cols)})
        if lo <= hi:
            for sh in _shifts(g, dates, lo, hi):
                sector = g["name"] if show == "sectors" else sector_of.get(_key_tax(g["name"]), "")
                d = date.fromisoformat(sh["firstDay"])
                f = _fortnight_for(fortnights, d)
                own_start = date.fromisoformat(f["start"]) if f else (d.replace(day=1) if d.day <= 15 else d.replace(day=16))
                prev = _fortnight_for(fortnights, own_start - timedelta(days=1))          # the fortnight before: the run-up
                cell = _fpi_cell(f, sector, d) if sector else {"status": "missing", "reason": f"{g['name']} has no NSE sector in FinLit's classification."}
                shifts.append({"group": g["name"], **({"nsdlSector": sector} if show == "industries" else {}), **sh,
                               "stateAtWindowEnd": BOARD.get(st[hi]) if hi >= 0 and st[hi] else NO_READING,
                               "turnFortnightFpi": cell, "fortnightBeforeFpi": _fpi_cell(prev, sector, d) if (sector and prev) else None})
    run_up = _fortnight_for(fortnights, start - timedelta(days=1))          # the fortnight just before the window, for the run-up
    win_f = [f for f in fortnights if (f["end"] >= start.isoformat() and f["start"] <= end.isoformat()) or f is run_up]
    market_by = {f["label"]: _market(days, f["start"], f["end"]) for f in sorted(win_f, key=lambda f: f["start"])} if days else {}
    flows_table = [{"fortnight": f["label"], "status": f["status"], **({"reason": f.get("reason")} if f["status"] != "ok" else
                    {"fpiEquityNetCrBySector": {x["sector"]: _int(x.get("equityNetCr")) for x in f.get("sectors") or []},
                     "allSectorsFpiEquityNetCr": _int((f.get("total") or {}).get("equityNetCr"))})} for f in sorted(win_f, key=lambda f: f["start"])]
    data = {
        "show": show, "window": {"from": start.isoformat(), "to": end.isoformat(), "label": f"{_fmt(start)} to {_fmt(end)}"},
        "historyDate": hist.get("date"),
        "weekCloses": [_fmt(date.fromisoformat(dates[i])) + (" (baseline, before the window)" if before and i == before[-1] else "") for i in cols],
        "weeksWithNoSession": _weeks_missing(start, end, dates),
        "stateMeanings": MEANING,
        "groups": weekly,
        "shiftsIntoBroadStrength": shifts,
        "weakToBroadStrength": sorted({s["group"] for s in shifts if s["fromWeak"]}),
        "fpiBasis": FPI_BASIS,
        "marketWideBasis": MARKET,
        "fpiFlowsBySector": flows_table or [{"status": "missing", "reason": fwhy or "No NSDL fortnight overlaps this window."}],
        "marketWideByFortnight": market_by or {"status": "missing", "reason": mwhy or "No daily FII/DII figure is stored for these days."},
        "diiBySector": {"available": False, "reason": dii_note},
        "unexplained": "DII buying by sector is not published, so the part of each move not explained by FPI flows (domestic institutions, "
                       "individuals and others) cannot be split by sector.",
    }
    if mwhy:
        notes.append(f"Market-wide FII/DII figures could not be read: {mwhy}")
    if show == "industries":
        notes.append("NSDL reports FPI flows by sector, not by industry: an industry's figure is its whole NSE sector's.")
    notes += ["weekly: the group's state at each of weekCloses, with (in brackets) how many of every 100 counted stocks were above their near-term "
              "trend at that close. " + NO_READING_WHY,
              "Answer in one dated reply: which groups shifted (state names with the first day), the NSDL fortnight that holds that day with FPIs' net "
              "buying of the sector (Rs crore, and % of their holdings), the market-wide FII and DII figures for the same days; name each figure's source, "
              "basis and dates (fpiBasis; marketWideBasis with fiiSource/diiSource and from/to), and say plainly that DII "
              "flows by sector are not published, so the rest of the move cannot be split. Call a move FII-led only when FPIs were net buyers of that "
              "sector in that fortnight; never call it DII-led by sector. Describe; never advise."]
    return Out(data, as_of=hist.get("date"), source=SOURCE, routes=["/api/sector-history", "/api/flows/sectors", "/api/flows"], notes=notes)


def _int(v: Any) -> Optional[int]:
    return round(v) if isinstance(v, (int, float)) else None


def _key_tax(name: str) -> str:
    from .. import taxonomy
    return taxonomy.key(name)


TOOLS: List[Tool] = [
    Tool("get_sector_history", "Sector Pulse history and flows", "How NSE sectors or industry groups changed over a period, week by week, from FinLit's "
         "Sector Pulse history (the last six months): each group's state at every week close (Washout, Fading, Neutral, Thrust C, Thrust CAP, Confirmed) "
         "and its breadth, every shift into broad-based strength with its first day and whether the group was weak just before, and, for each shift, "
         "NSDL's fortnightly FPI (FII) net investment in that sector for the matching fortnight with the market-wide FII and DII figures for the same "
         "days. DII flows by sector are not published by any source. Use it for 'which sectors turned / shifted / improved in <month>', 'when did "
         "<sector> turn', and 'was the move FII- or DII-led'. Give `month` (YYYY-MM) or `start`/`end`; default: the last 8 weeks.",
         PROPS, get_sector_history),
]
DOING = {"get_sector_history": "Reading Sector Pulse history and sector flows"}
