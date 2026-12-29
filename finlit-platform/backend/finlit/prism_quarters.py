"""Task #945, by hand, looks only: how many stored FinLit Prism ratings read a quarter whose sales came from the second source, and how far each score
would move without it. That source's quarterly "revenue" is total income, other income included (task #944), and the rating's input reader
(site-api/backend/fundamental_resolution.py) takes it for revenue from operations.

    python -m finlit.worker prism-quarters

A stored report holds the quarterly and yearly rows its fundamental part was scored on and the notes of what was recovered from where, so nothing is
asked from any provider and nothing is written. The fundamental part is worked out again with Prism's own score_company, first unchanged (it must give
the stored part, else the report is counted as "not comparable" and left out), then with the sales of those quarters left out as missing data; the
other parts do not read quarterly sales, so the score moves by the difference times the part's weight. Read twenty at a time, on
from the last report read, so each is unpacked once; with a pause between, and an end after LIMIT_S seconds (it then prints what it has)."""
from __future__ import annotations

import asyncio
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import jsonx

BATCH, NAMES = 20, 25
PAUSE_S, LIMIT_S = 0.2, 300.0
clock = time.monotonic
SAME = 0.05      # points of the final score
NOTE = re.compile(r"^Upstox quarterly \((\w+), crore\): recovered periods (.*?)\. Annual/quarterly labels")
PERIOD = re.compile(r"(\d{4})-(\d{2})-\d{2}(?: \[([^\]]*)\])?")
SQL = ("SELECT symbol, statement, final, report -> 'financialHistory' AS history, report -> 'rating' AS rating, report #> '{inputMeta,dataRecovery}' AS notes "
       "FROM prism_reports WHERE (symbol, statement) > ($1, $2) AND report #>> '{inputMeta,dataRecovery}' LIKE '%Upstox quarterly%' "
       "ORDER BY symbol, statement LIMIT $3")


def engine() -> Any:
    """Prism's scoring module: beside this package in the image, one folder up in the repository."""
    here = Path(__file__).resolve()
    for root in (here.parents[1], here.parents[2]):
        folder = root / "site-api" / "backend"
        if (folder / "premium_engine.py").is_file():
            if str(folder) not in sys.path:
                sys.path.append(str(folder))
            import premium_engine
            return premium_engine
    raise FileNotFoundError("Prism's scoring module is not in this image")


def quarters_with_sales(notes: Any) -> List[str]:
    """['2026-09', ...]: the quarters whose sales the second source gave, from a report's recovery notes. A whole quarter is named without fields; a
    quarter the main provider holds is named with the fields filled. Pure: tested."""
    out: List[str] = []
    for n in notes if isinstance(notes, list) else []:
        m = NOTE.match(str(n))
        for y, mo, fields in PERIOD.findall(m.group(2)) if m else []:
            if not fields or "revenueFromOperations" in fields:
                out.append(f"{y}-{mo}")
    return sorted(set(out))


def inputs_of(history: Any) -> Dict[str, List[Any]]:
    """The quarterly and yearly series the fundamental part reads, from a report's own tables. Pure: tested."""
    h = history if isinstance(history, dict) else {}
    col = lambda part, key: [x.get(key) for x in h.get(part) or []]  # noqa: E731
    return {"sales_q": col("quarterly", "sales"), "net_profit_q": col("quarterly", "profit"), "operating_profit_q": col("quarterly", "ebitda"),
            "eps_q": col("quarterly", "eps"), "sales_y": col("annual", "sales"), "net_profit_y": col("annual", "profit")}


def without(history: Any, quarters: List[str]) -> Optional[Dict[str, List[Any]]]:
    """The same series with the sales of those quarters missing; None when none of them has sales in the report. Pure: tested."""
    out = inputs_of(history)
    at = [i for i, q in enumerate((history or {}).get("quarterly") or []) if str(q.get("period")) in quarters and out["sales_q"][i] is not None]
    for i in at:
        out["sales_q"][i] = None
    return out if at else None


def summary(rows: List[Dict[str, Any]], read: int, unusable: int, unused: int) -> Dict[str, Any]:
    """Counts, the spread of the moves and the largest movers. Pure: tested."""
    moved = sorted(rows, key=lambda r: -abs(r["after"] - r["before"]))
    size = [abs(r["after"] - r["before"]) for r in moved]
    return {"reportsWithSuchANote": read, "salesNotUsed": unused, "notComparable": unusable, "ratingsConcerned": len(rows),
            "ofThemEveryQuarterFromTheSecondSource": sum(r["all"] for r in rows), "moves": {"under0.05": sum(x < SAME for x in size), "1orMore": sum(x >= 1 for x in size), "3orMore": sum(x >= 3 for x in size),
                      "middle": round(size[len(size) // 2], 2) if size else None, "largest": round(size[0], 1) if size else None},
            "labelsThatChange": sum(r["label"] != r["labelAfter"] for r in rows),
            "largestMovers": [f"{r['symbol']} {r['before']:.1f} to {r['after']:.1f}" for r in moved[:NAMES] if abs(r["after"] - r["before"]) >= SAME]}


async def run(store: Any) -> Dict[str, Any]:
    prism = engine()
    score = prism.score_company
    rows: List[Dict[str, Any]] = []
    read = unusable = unused = 0
    last, early, started = ("", ""), False, clock()
    while True:
        if read:
            await asyncio.sleep(PAUSE_S)
        if clock() - started > LIMIT_S:
            early = True
            break
        async with store.pool.acquire() as conn:
            got = await conn.fetch(SQL, *last, BATCH)
        if not got:
            break
        read += len(got)
        last = (got[-1]["symbol"], got[-1]["statement"])
        for r in got:
            history, rating, notes = (jsonx.loads(r[k]) if isinstance(r[k], (str, bytes)) else r[k] for k in ("history", "rating", "notes"))
            quarters = quarters_with_sales(notes)
            changed = without(history, quarters)
            if changed is None:
                unused += 1
                continue
            try:
                part, weight = float(rating["parts"]["fundamental"]), float(rating["partWeights"]["fundamental"])
                before = score(inputs_of(history), rating["group"])["parts"]["fundamental"]
                after = score(changed, rating["group"])["parts"]["fundamental"]
                if r["final"] is None or abs(before - part) * weight > SAME:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                unusable += 1      # not rated, or rated by an older model or on more than its tables hold: a move would not mean anything
                continue
            final = float(r["final"]) + (after - before) * weight
            rows.append({"symbol": r["symbol"], "before": float(r["final"]), "after": final, "label": prism.label(float(r["final"])), "labelAfter": prism.label(final),
                         "all": {str(q["period"]) for q in history["quarterly"] if q.get("sales") is not None} <= set(quarters)})
    return {**({"stoppedEarly": f"stopped early, {read} read"} if early else {}), **summary(rows, read, unusable, unused)}
