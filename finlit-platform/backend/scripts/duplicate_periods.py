"""List every company and period pair whose figures are exactly an earlier period's (task #907). Read-only: it changes nothing anywhere.

The rule is normalize/duplicates.py's (the one the site applies): two periods of the same table (one company, one statement basis, one period
kind; profit and loss, balance sheet or cash flow) with every money line equal and at least four of them non-zero; EPS and the share count are not
compared; the LATER period is the copy. docs/DUPLICATE-PERIODS.md explains why.

Three sources, one listing:

    # what the site has stored (every stored financials section; a section built since #907 lists its blanked periods as "blanked")
    DATABASE_URL=postgresql://... python scripts/duplicate_periods.py stored [--symbols TIMKEN,DHANUKA] [--json]

    # what FinEdge itself sent to the capture job (the raw copy finedge_raw: the newest answer of each statement request; the live loads' answers
    # are not kept there). A pair listed here was in FinEdge's own answer; a pair listed by `stored` but not here came from an answer the raw copy
    # does not hold (the data platform's, or a FinEdge answer newer than the capture): docs/DUPLICATE-PERIODS.md
    DATABASE_URL=postgresql://... python scripts/duplicate_periods.py raw [--symbols TIMKEN] [--json]

    # saved /api/stocks/<symbol>/financials answers (one JSON file per company; tests/fixtures/duplicate_periods_907 holds the 8 companies of #907)
    python scripts/duplicate_periods.py files tests/fixtures/duplicate_periods_907 [--json]

Each line: symbol, basis, table (yearly pl, yearly bs, yearly cf, quarterly pl), the copy, the period it copies, and its state: "served" (the stored
section still holds the copied figures; the read guard blanks them since #907), "blanked" (stored blank with its reason) or "raw" (in
FinEdge's captured answer). The database is opened read-only (default_transaction_read_only), so nothing can be written even by mistake.
"""
from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.normalize import duplicates, statements   # noqa: E402

STORED_SQL = ("SELECT symbol, statement, body FROM snapshots WHERE section = 'financials' "
              "AND ($1::text[] IS NULL OR symbol = ANY($1::text[])) ORDER BY symbol, statement")
# The newest successful answer of every statement request in the raw copy (finedge_capture: endpoint 'financials:<code>:<period>', basis c|s)
RAW_SQL = ("SELECT DISTINCT ON (req_key) symbol, basis, endpoint, body_gz FROM finedge_raw "
           "WHERE endpoint LIKE 'financials:%' AND http_status = 200 AND (rows IS NULL OR rows > 0) "
           "AND ($1::text[] IS NULL OR symbol = ANY($1::text[])) ORDER BY req_key, fetched_at DESC")
BUILDERS = {"pl": statements.profit_and_loss, "bs": statements.balance_sheet, "cf": statements.cash_flow}
EVERY = 1000   # periods kept when the raw rows are built into tables: all of them


def from_section(symbol: str, basis: str, section: Any) -> List[Dict[str, Any]]:
    """The pairs of one stored (or served) financials section: those it still serves with figures, and those it already shows blank."""
    out: List[Dict[str, Any]] = []
    if not isinstance(section, dict):
        return out
    for part, name, kind in duplicates.SECTION_TABLES:
        table = (section.get(part) or {}).get(name) if isinstance(section.get(part), dict) else None
        if not isinstance(table, dict):
            continue
        for b in table.get("blanked") or []:
            out.append(line(symbol, basis, f"{part} {name}", b, "blanked"))
        for b in duplicates.guard_table(table, kind)[1]:
            out.append(line(symbol, basis, f"{part} {name}", b, "served"))
    return out


def from_raw(symbol: str, basis: str, endpoint: str, payload: Any) -> List[Dict[str, Any]]:
    """The pairs in one raw provider answer (its rows built with the site's own builder, every period kept)."""
    try:
        _, code, period = endpoint.split(":")
    except ValueError:
        return []
    if code not in BUILDERS or period not in ("annual", "quarterly"):
        return []
    rows = payload.get("financials") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        return []
    table = BUILDERS[code](rows, "quarterly" if period == "quarterly" else "yearly", EVERY)
    kind_name = f"{'quarterly' if period == 'quarterly' else 'yearly'} {code}"
    return [line(symbol, {"c": "consolidated", "s": "standalone"}.get(basis or "", basis or ""), kind_name, b, "raw") for b in table.get("blanked") or []]


def line(symbol: str, basis: str, table: str, b: Dict[str, Any], state: str) -> Dict[str, Any]:
    return {"symbol": symbol, "basis": basis, "table": table, "period": b.get("period"), "periodEnd": b.get("periodEnd"),
            "sameAs": b.get("sameAs"), "sameAsEnd": b.get("sameAsEnd"), "state": state}


def from_files(folder: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for f in sorted(Path(folder).glob("*.json")):
        body = json.loads(f.read_text(encoding="utf-8"))
        meta = body.get("meta") or {}
        out += from_section(str(meta.get("symbol") or f.stem).upper(), str(meta.get("statement") or ""), body)
    return out


async def _connect():
    import asyncpg
    return await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on"})


async def from_stored(symbols: Optional[List[str]]) -> List[Dict[str, Any]]:
    conn = await _connect()
    out: List[Dict[str, Any]] = []
    try:
        async with conn.transaction(readonly=True):
            async for r in conn.cursor(STORED_SQL, symbols):
                out += from_section(r["symbol"], r["statement"], json.loads(r["body"]))
    finally:
        await conn.close()
    return out


async def from_raw_copy(symbols: Optional[List[str]]) -> List[Dict[str, Any]]:
    conn = await _connect()
    out: List[Dict[str, Any]] = []
    try:
        async with conn.transaction(readonly=True):
            async for r in conn.cursor(RAW_SQL, symbols):
                out += from_raw(r["symbol"] or "", r["basis"] or "", r["endpoint"], json.loads(gzip.decompress(r["body_gz"])))
    finally:
        await conn.close()
    return out


def summary(lines: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    lines = list(lines)
    return {"pairs": len(lines), "companies": len({(x["symbol"], x["basis"]) for x in lines}),
            "yearly": sum(1 for x in lines if x["table"].startswith("yearly")), "quarterly": sum(1 for x in lines if x["table"].startswith("quarterly")),
            "byState": {s: sum(1 for x in lines if x["state"] == s) for s in sorted({x["state"] for x in lines})}}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", choices=("stored", "raw", "files"))
    ap.add_argument("folder", nargs="?", help="for files: the folder of saved /financials answers")
    ap.add_argument("--symbols", help="comma-separated, e.g. TIMKEN,DHANUKA (default: every company)")
    ap.add_argument("--json", action="store_true", help="one JSON object per line instead of a table")
    a = ap.parse_args(argv)
    syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()] if a.symbols else None
    if a.source == "files":
        if not a.folder:
            ap.error("files needs the folder")
        lines = from_files(a.folder)
        if syms:
            lines = [x for x in lines if x["symbol"] in syms]
    elif a.source == "stored":
        lines = asyncio.run(from_stored(syms))
    else:
        lines = asyncio.run(from_raw_copy(syms))
    for x in lines:
        if a.json:
            print(json.dumps(x, ensure_ascii=False))
        else:
            print(f"{x['symbol']:<14} {x['basis']:<13} {x['table']:<13} {str(x['period']):<9} same as {str(x['sameAs']):<9} {x['state']}")
    print(json.dumps(summary(lines)) if a.json else f"-- {json.dumps(summary(lines))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
