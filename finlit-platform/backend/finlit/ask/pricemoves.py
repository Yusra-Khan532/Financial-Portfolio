"""How a group of stocks moved over a period (B3, 26 Dec 2026; the coordinator's share-out of the owner's no-path questions: M9 Q6, "How have IT
stocks done over the last three months?", which nothing answered).

The group, as the coordinator set it:
- a sector's stocks are its sector INDEX's members (NIFTY IT for "IT stocks"), because the whole NSE sector holds hundreds of small, thinly traded
  names; a sector with no index FinLit keeps is its members inside the Nifty 500 (NSE's industry or sector); an index named is that index. The
  card says which list was used.
- one query, under a statement time limit, reads each member's daily closes over the period from price_daily (the report's daily series: a split
  or bonus rewrites the past rows, and candles.adjust() divides the days before a recorded split or bonus still in the provider's series), so both
  ends are on the same adjusted basis; the sector index's own levels come from FinLit's index history.
- line 1 is the GROUP, never a winner: the index's change over the same dates, how many of the members compared rose and fell, and the median.
  The top and bottom five follow as a table, each with its first and last close and their dates.
- a move beyond ±40%, or a single-day step over 20%, is marked "check: a demerger or other corporate action can do this" (a demerger is not
  covered by the split and bonus adjustment). A member whose prices start late or are missing is named apart, never ranked.
- it says that this is past price change only, and that dividends are not included. Never a forecast, never advice.
Pure helpers tested in tests/test_price_moves_q6.py.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import answershape as A

log = logging.getLogger("finlit.ask.pricemoves")

TIMEOUT_MS = 4000
BIG_MOVE = 40.0
BIG_STEP = 0.20
LATE_DAYS = 7
SHOWN = 5
NAMED = 15

# The member list (index_members code) and the index's own levels (/api/indices code) for each sector index FinLit keeps.
LEVELS = {"NIFTY50": "NIF50", "NIFTYNEXT50": "NIFNEX50", "NIFTY100": "NIF100", "NIFTY200": "NIF200", "NIFTY500": "NIF500",
          "NIFTYMIDCAP150": "NIFMID150", "NIFTYMIDCAP100": "NIFMID100", "NIFTYSMALLCAP250": "NIFSMA250", "NIFTYSMALLCAP100": "NIFSMA100",
          "NIFTYMIDSMALL400": "NIFMID400", "NIFTYLARGEMID250": "NIFLAR250", "NIFTYBANK": "NIFBAN", "NIFTYMIDCAP50": "NIFMID50",
          "NIFTYMIDCAPSELECT": "NIFMIDSEL2", "NIFTYSMALLCAP50": "NIFSMA50", "NIFTYMICROCAP250": "NIFMIC250", "NIFTYIT": "NIFIT", "NIFTYFMCG": "NIFFMC",
          "NIFTYPHARMA": "NIFPHA", "NIFTYAUTO": "NIFAUT", "NIFTYFINSERVICE": "NIFFINSER", "NIFTYPVTBANK": "NIFPRIBAN", "NIFTYPSUBANK": "NIFPSUBAN",
          "NIFTYENERGY": "NIFENE", "NIFTYOILGAS": "NIFOILGAS", "NIFTYCONSUMERDURABLES": "NIFCONDUR", "NIFTYHEALTHCARE": "NIFHEAIND",
          "NIFTYINFRA": "NIFINF", "NIFTYMANUFACTURING": "NIFINDMAN", "NIFTYREALTY": "NIFREA", "NIFTYMEDIA": "NIFMED", "NIFTYMETAL": "NIFMET",
          "NIFTYCOMMODITIES": "NIFCOM"}
# A sector as members write it -> its sector index (the longer names first)
SECTOR_INDEX = (
    (r"private (?:sector )?banks?", "NIFTYPVTBANK"), (r"psu banks?|public sector banks?|government banks?", "NIFTYPSUBANK"),
    (r"oil (?:and|&) gas", "NIFTYOILGAS"), (r"consumer durables?", "NIFTYCONSUMERDURABLES"), (r"financial services?|finance", "NIFTYFINSERVICE"),
    (r"pharma(?:ceuticals?)?|drug ?makers?", "NIFTYPHARMA"),
    (r"auto(?:mobiles?)?|carmakers?|car makers?", "NIFTYAUTO"), (r"fmcg|consumer staples", "NIFTYFMCG"), (r"banks?|banking", "NIFTYBANK"),
    (r"metals?|steel", "NIFTYMETAL"), (r"realty|real estate", "NIFTYREALTY"), (r"energy", "NIFTYENERGY"), (r"media", "NIFTYMEDIA"),
    (r"health ?care|hospitals?", "NIFTYHEALTHCARE"), (r"infra(?:structure)?", "NIFTYINFRA"), (r"manufacturing", "NIFTYMANUFACTURING"),
    (r"commodit(?:y|ies)", "NIFTYCOMMODITIES"),
)
IT = re.compile(r"\bIT\b|\b[Ii]nformation [Tt]echnology\b|\b[Ss]oftware (?:stocks|shares|companies)\b|\b[Tt]ech(?:nology)? (?:stocks|shares|companies)\b")
GROUP = re.compile(r"\b(?:stocks|shares|companies|names|scrips|counters)\b", re.I)
MOVE = re.compile(r"\b(?:perform\w*|did|done|doing|moved?|moves|movement|returns?|returned|gained|gains?|fell|fall(?:en)?|rose|risen|rise|up|down|"
                  r"change[ds]?|best|worst|gainers|losers|rall(?:y|ied)|slid|dropped|drop)\b", re.I)
NOT_THIS = re.compile(r"\b(?:should|buy|sell|will|would|forecast\w*|predict\w*|expect\w*|target|next|why|dividends?|debt|profit|revenue|results?|"
                      r"p/?e|valuation|my portfolio)\b", re.I)
MONTHS = re.compile(r"\b(?:(?:last|past|previous|over the)\s+)?(one|two|three|six|nine|twelve|1|2|3|6|9|12)\s+months?\b|\b(?:last|past|previous)\s+"
                    r"(month|quarter|year|12 months)\b|\b(?:over|in)\s+(?:the\s+)?(?:last|past)\s+(month|quarter|year)\b", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "six": 6, "nine": 9, "twelve": 12, "month": 1, "quarter": 3, "year": 12, "12 months": 12}

SQL = ("WITH mem AS (SELECT m.symbol FROM index_members m LEFT JOIN company_classification cc ON cc.symbol = m.symbol "
       "WHERE m.index_code = $1 AND ($3::text[] IS NULL OR cc.industry = ANY($3::text[]) OR cc.sector = ANY($3::text[]))), "
       "lastd AS (SELECT max(p.day) AS d1 FROM price_daily p JOIN mem ON mem.symbol = p.symbol WHERE p.day > CURRENT_DATE - 15) "
       "SELECT mem.symbol, c.name, z.d0, z.c0, z.d1, z.c1, z.step, (SELECT d1 FROM lastd) AS asof, "
       "((SELECT d1 FROM lastd) - make_interval(months => $2))::date AS start FROM mem LEFT JOIN companies c ON c.symbol = mem.symbol "
       "LEFT JOIN LATERAL (SELECT min(w.day) AS d0, max(w.day) AS d1, (array_agg(w.close ORDER BY w.day))[1] AS c0, "
       "(array_agg(w.close ORDER BY w.day DESC))[1] AS c1, max(abs(w.close / NULLIF(w.prev, 0) - 1)) AS step "
       "FROM (SELECT day, close, lag(close) OVER (ORDER BY day) AS prev FROM price_daily WHERE symbol = mem.symbol "
       "AND day BETWEEN (SELECT d1 FROM lastd) - make_interval(months => $2) AND (SELECT d1 FROM lastd)) w) z ON true ORDER BY mem.symbol")


ALIAS = {"Aerospace & Defense": r"defen[cs]e|aerospace", "Cement & Cement Products": r"cement", "Telecom - Services": r"telecoms?"}
_SKIP = {"and", "other", "products", "product", "services", "service", "related", "allied", "equipment", "equipments"}


def _taxonomy_names() -> List[Tuple[str, str, re.Pattern]]:
    """NSE's sector and industry names (level, name, a pattern that needs every distinctive word of the name, or its alias), the longer first."""
    from .. import taxonomy as T
    names = set()
    for v in T.tree().values():
        if isinstance(v, list):
            for r in v:
                if isinstance(r, dict):
                    for lvl in ("industry", "sector"):
                        if r.get(lvl):
                            names.add((lvl, r[lvl]))
    out = []
    for lvl, name in names:
        if name in ALIAS:
            out.append((lvl, name, re.compile(r"\b(?:" + ALIAS[name] + r")\b", re.I)))
            continue
        words = list(dict.fromkeys(w for w in re.findall(r"[a-z]+", name.lower()) if w not in _SKIP and len(w) > 2))
        if words:
            stems = [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words]       # "textiles" also "textile"
            out.append((lvl, name, re.compile("".join(r"(?=.*\b" + re.escape(w) + r"s?\b)" for w in stems), re.I | re.S)))
    return sorted(out, key=lambda x: (-len(x[1]), x[0] != "industry"))


def asks_price_moves(question: str) -> Optional[Dict[str, Any]]:
    """{"code": index_members code, "names": NSE sector or industry names inside it or None, "label": the list as said, "levels": the index's own
    code or None, "months": 1 to 12} for a question asking how a group of stocks moved over a period; None otherwise. Pure: tested."""
    from .ladder import _index_names
    from ..screener.catalog import INDEX_LISTS
    q = " ".join((question or "")[:300].split())
    if not q or not GROUP.search(q) or not MOVE.search(q) or NOT_THIS.search(q):
        return None
    m = MONTHS.search(q)
    if not m:
        return None
    w = next(g for g in m.groups() if g).lower()
    months = int(w) if w.isdigit() else WORDS[w]
    code = next((c for rx, c in _index_names() if rx.search(q)), None)
    if code:
        return {"code": code, "names": None, "label": f"the {INDEX_LISTS[code][0]} index's members today", "levels": LEVELS.get(code),
                "index": INDEX_LISTS[code][0], "months": months}
    hits = [c for rx, c in SECTOR_INDEX if re.search(r"\b(?:" + rx + r")\b", q, re.I)]
    if IT.search(q):                         # capital IT only: "it" the pronoun is not IT
        hits.insert(0, "NIFTYIT")
    for c in hits[:1]:
        return {"code": c, "names": None, "label": f"the {INDEX_LISTS[c][0]} index's members today (FinLit's list for this sector)",
                "levels": LEVELS.get(c), "index": INDEX_LISTS[c][0], "months": months}
    for lvl, name, rx in _taxonomy_names():
        if rx.search(q):
            return {"code": "NIFTY500", "names": [name], "label": f"the NIFTY 500 members in NSE's {lvl} {name} (no sector index is kept for it)",
                    "levels": None, "index": None, "months": months}
    return None


def _pct(a: float, b: float) -> float:
    return (b / a - 1) * 100


def _sign(v: float) -> str:
    return f"{v:+.1f}%".replace("-", "−")


def _day(d: Any) -> str:
    return day_text(d) if isinstance(d, date) else str(d or "not dated")


def compare(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Members sorted into compared (with their change and any mark) and left out (no price in the period, or prices that start late). Pure:
    tested."""
    start = next((r.get("start") for r in rows if r.get("start")), None)
    asof = next((r.get("asof") for r in rows if r.get("asof")), None)
    moved, none, late = [], [], []
    for r in rows:
        name = str(r.get("name") or r.get("symbol"))
        c0, c1, d0, d1 = r.get("c0"), r.get("c1"), r.get("d0"), r.get("d1")
        if not isinstance(c0, (int, float)) or not isinstance(c1, (int, float)) or not c0 or d0 is None or d1 is None or d0 == d1:
            none.append(name)
            continue
        if start and isinstance(d0, date) and (d0 - start).days > LATE_DAYS:
            late.append(f"{name} (prices from {_day(d0)})")
            continue
        chg = _pct(float(c0), float(c1))
        step = float(r["step"]) if isinstance(r.get("step"), (int, float)) else 0.0
        moved.append({"symbol": r.get("symbol"), "name": name, "c0": float(c0), "c1": float(c1), "d0": d0, "d1": d1, "chg": chg,
                      "mark": abs(chg) > BIG_MOVE or step > BIG_STEP})
    return {"start": start, "asof": asof, "moved": moved, "none": none, "late": late}


def index_change(hist: Any, start: Optional[date], end: Optional[date]) -> Optional[Tuple[str, float, str, float]]:
    """(first day, its level, last day, its level) of the index from the last close on or before the start to the last on or before the end. Pure:
    tested."""
    rows = sorted((str(r["d"])[:10], float(r["c"])) for r in ((hist or {}).get("rows") or []) if isinstance(r, dict) and r.get("d")
                  and isinstance(r.get("c"), (int, float)))
    if not rows or not start or not end:
        return None
    a = [x for x in rows if x[0] <= start.isoformat()]
    b = [x for x in rows if x[0] <= end.isoformat()]
    if not a or not b or a[-1][0] == b[-1][0]:
        return None
    return a[-1][0], a[-1][1], b[-1][0], b[-1][1]


def card_parts(ask: Dict[str, Any], got: Dict[str, Any], idx: Optional[Tuple[str, float, str, float]]) -> A.Parts:
    """The card's parts. Pure: tested."""
    moved = got["moved"]
    months = ask["months"]
    span = f"{months} month{'s' if months != 1 else ''}"
    start, asof = got["start"], got["asof"]
    dates = f"{_day(start)} to {_day(asof)}" if start and asof else "the dates held"
    total = len(moved) + len(got["none"]) + len(got["late"])
    src = f"[FinLit daily prices, to {_day(asof)}]"
    up = sum(1 for m in moved if m["chg"] > 0)
    down = sum(1 for m in moved if m["chg"] < 0)
    med = median([m["chg"] for m in moved]) if moved else None
    idx_txt = ""
    if idx and ask.get("index"):
        idx_txt = (f"the {ask['index']} index moved {_sign(_pct(idx[1], idx[3]))} (from {idx[1]:,.2f} on {_day(date.fromisoformat(idx[0]))} to "
                   f"{idx[3]:,.2f} on {_day(date.fromisoformat(idx[2]))}) [FinLit index history]; ")
    elif ask.get("index"):
        idx_txt = f"the {ask['index']} index's levels for these dates are not held; "
    if moved:
        lead = (f"Over the last {span} ({dates}), {idx_txt}of its {total} members FinLit compared {len(moved)}: {up} rose and {down} fell, the "
                f"median change {_sign(med)}. {src}")
    else:
        lead = f"Over the last {span} ({dates}), {idx_txt}FinLit holds no prices to compare for its {total} members. {src}"
    points = [f"The list: {ask['label']}.",
              "These are past price changes only, adjusted for splits and bonuses; dividends are not included, and they say nothing about what "
              f"comes next. {src}"]
    if got["late"]:
        points.append("Not compared, prices start late: " + ("; ".join(got["late"]) if len(got["late"]) <= NAMED else f"{len(got['late'])} companies") + ".")
    if got["none"]:
        points.append("Not compared, no prices held for the period: " + (", ".join(got["none"]) if len(got["none"]) <= NAMED
                                                                          else f"{len(got['none'])} companies") + ".")
    table: List[str] = []
    if moved:
        ranked = sorted(moved, key=lambda m: -m["chg"])
        shown = ranked if len(ranked) <= 2 * SHOWN else ranked[:SHOWN] + ranked[-SHOWN:]
        head = "All compared, by price change:" if len(shown) == len(ranked) else f"The top {SHOWN} and bottom {SHOWN} of the {len(ranked)}, by price change:"
        table = [head, "| # | Company | First close | Last close | Change |", "|---|---|---|---|---|"]
        for m in shown:
            n = ranked.index(m) + 1
            table.append(f"| {n} | {m['name']}{' †' if m['mark'] else ''} | ₹{m['c0']:,.2f} ({_day(m['d0'])}) | ₹{m['c1']:,.2f} ({_day(m['d1'])}) | "
                         f"{_sign(m['chg'])} |")
        table.append(f"Source: FinLit daily prices, adjusted for splits and bonuses, {dates}; dividends are not included.")
        if any(m["mark"] for m in shown):
            table.append("† A move beyond ±40%, or a single-day step over 20%: check: a demerger or other corporate action can do this.")
    meaning = ["A price change over a period describes what happened between two closes; it leaves out dividends and says nothing about what "
               f"comes next. {src}",
               "The median is the middle member's change: half the members compared moved more than it, half less."]
    context = [f"FinLit compares members over the same dates: the first close on or after {_day(start)} and the last on or before {_day(asof)}; "
               f"a member whose prices start later is named apart. {src}"]
    return A.Parts(lead=lead, lead_points=points, table=table, meaning=meaning, context=context,
                   followups=[f"How did the same stocks move over the last {12 if months != 12 else 6} months?",
                              "Which sector moved the most over the same months?"])


async def read(conn: Any, ask: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The one query, under a statement time limit."""
    async with conn.transaction():
        await conn.execute(f"SET LOCAL statement_timeout = {int(TIMEOUT_MS)}")
        await conn.execute("SET LOCAL plan_cache_mode = force_custom_plan")   # each company's compressed days found by its own segment (store.py)
        rs = await conn.fetch(SQL, ask["code"], int(ask["months"]), ask.get("names"))
    return [dict(r) for r in rs]


async def price_moves_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask; no member list held)."""
    ask = asks_price_moves(question)
    if not ask:
        return None
    try:
        rows = await read(conn, ask)
    except Exception as e:                   # the time limit or a failed read: said honestly, nothing guessed
        log.warning("ask cards: the price moves were not read (%s)", type(e).__name__)
        return {"kind": "pricemoves", "text": f"FinLit could not compare the prices of {ask['label']} just now (the read did not finish in time); "
                "nothing is guessed. Ask again in a little while. [FinLit daily prices]", "pages": [], "sources": ["get_stock_quote"], "shared": False}
    if not rows:
        return None
    got = compare(rows)
    idx = None
    if ask.get("levels"):
        from .tools import ToolError
        try:
            idx = index_change(await gw.json(f"/api/indices/{ask['levels']}/history", {"years": 1}, subject="FinLit's index history"),
                               got["start"], got["asof"])
        except ToolError:
            idx = None
    parts = card_parts(ask, got, idx)
    card = {"kind": "pricemoves", "text": A.render(parts), "pages": [{"to": "/indices", "label": "Indices"}], "sources": ["get_stock_quote"],
            "shared": False}
    if A.enabled():
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
