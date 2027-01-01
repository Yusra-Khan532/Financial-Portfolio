"""Task #941, by hand (never on the schedule): every year and quarter of the stored banks whose exceptional items change once the bank's own field is
read (normalize/statements.bank_exceptional), from the provider's rows as they were stored (finedge_raw). Nothing is asked of the provider.

    python -m finlit.worker bank-exceptional            the table of changed cells and the periods that stay blank; nothing is written
    python -m finlit.worker bank-exceptional --go       the banks with a changed cell go on the low queue (Store.enqueue_low), to be built again

A stored report has no exceptional items for a bank, so it is right only once it is built again."""
from __future__ import annotations

import gzip
import json
from typing import Any, Dict, List, Sequence, Tuple

from . import jsonx, taxonomy
from .normalize.common import crore, parse_date
from .normalize.statements import EXCEPTIONAL_OPEN, bank_exceptional

MOST_LINES = 56             # with the counts above them, what a person can paste from the server's terminal
PARTS = (("yearly", "financials:pl:annual"), ("quarterly", "financials:pl:quarterly"))


def compare(stored: Any, part: str, rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(changed cells, periods whose figure fits with neither sign) of one table, by period end, in crore. Pure: tested."""
    pl = ((stored or {}).get(part) or {}).get("pl") or {}
    now = (pl.get("rows") or {}).get("exceptional_items") or []
    raw = {str(parse_date(r.get("period_end"))): r for r in rows if isinstance(r, dict)}
    changed, open_, any_figure = [], [], False
    for i, end in enumerate(pl.get("periodEnds") or []):
        r = raw.get(str(end))
        if not r:
            continue
        value, how = bank_exceptional(r)
        before = now[i] if i < len(now) else None
        cell = {"part": part, "periodEnd": end, "before": before, "after": crore(value), "sent": crore(r.get("exceptionalItems"))}
        any_figure = any_figure or bool(cell["after"])
        if how == "untied":
            open_.append(cell)
        elif how != "none" and before != cell["after"]:
            changed.append(cell)
    return (changed if any_figure else []), open_          # a row that is zero in every period is not kept in a table, before or after


async def run(store: Any, go: bool = False) -> Dict[str, Any]:
    banks = sorted(s for s, industry in taxonomy.quote_pages().items() if industry == "Banks")
    changed, open_, queued = [], [], 0
    async with store.pool.acquire() as conn:
        reports = await conn.fetch("SELECT symbol, statement, body FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[]) ORDER BY symbol, statement", banks)
        for rep in reports:
            stored, mine = jsonx.loads(rep["body"]), []
            for part, endpoint in PARTS:
                row = await conn.fetchrow("SELECT body_gz FROM finedge_raw WHERE symbol = $1 AND endpoint = $2 AND basis = $3 AND http_status = 200 AND (rows IS NULL OR rows > 0) "
                                          "ORDER BY fetched_at DESC LIMIT 1", rep["symbol"], endpoint, rep["statement"][:1])
                payload = json.loads(gzip.decompress(row["body_gz"])) if row else {}
                hit, left = compare(stored, part, (payload.get("financials") if isinstance(payload, dict) else payload) or [])
                mine += hit
                open_ += [{"report": f"{rep['symbol']}|{rep['statement']}", **c} for c in left]
            changed += [{"report": f"{rep['symbol']}|{rep['statement']}", **c} for c in mine]
            if go and mine:
                queued += bool(await store.enqueue_low(rep["symbol"], rep["statement"]))
    figures = [c for c in changed if c["after"]]
    return {"reports": len(reports), "reportsChanged": len({c["report"] for c in changed}), "figures": figures, "zeros": len(changed) - len(figures), "stillBlank": open_, "queued": queued}


def text(out: Dict[str, Any]) -> str:
    """The answer of run() in lines short enough to paste: the counts first, then one line per figure. Pure: tested."""
    def crores(v):
        return "blank" if v is None else f"{v:.2f}"

    def line(c, word=""):
        name = c["report"].replace("|consolidated", "").replace("|standalone", " (standalone)")
        return f"{name} {c['part'][0].upper()} {c['periodEnd']}: {crores(c['before'])} -> {crores(c['after'])}{word} (sent {crores(c['sent'])})"
    n, left = len(out["figures"]), len(out["stillBlank"])
    lines = [line(c, ", fits") for c in out["figures"]]
    lines += [f"Not filled in ({EXCEPTIONAL_OPEN}):"] + [line(c) for c in out["stillBlank"]] if left else []
    more = len(lines) - MOST_LINES
    return "\n".join([f"{out['reports']} bank reports: {n} figure{'s' * (n != 1)} to fill in {out['reportsChanged']} of them (and {out['zeros']} blanks become 0 beside them); "
                      f"{left} stay{'s' * (left == 1)} blank; {out['queued']} queued",
                      "Y = year, Q = quarter; crore; a cost is below zero; sent = the provider's figure"] + lines[:MOST_LINES] + ([f"... and {more} more lines"] if more > 0 else []))
