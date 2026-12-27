"""How many companies above Rs 1,000 crore have their 30 Sep 2026 balance sheet in FinLit, and where the rest would come from (task #923, for
FinLit's own ROCE over the newest half-year capital). Read-only: SELECT only, in a read-only session with a 60 s statement timeout; it writes
nothing. A handful of counting queries, so it needs no quiet window.

Each company (listing_quotes.market_cap at or above 1,000 crore) falls in exactly one group, in this order:
  1 held today       a current 'bs' row at 30 Sep 2026 in filing_statement_rows (split by basis)
  2 from a kept filing  no such row, but its results filing for that quarter is kept in document_pages (filed 1 Oct to 31 Dec 2026)
  3 with doc-history    neither, but doc_history lists that results filing as pending (FY27 Q2): it comes once doc-history keeps it
  4 needs the exchange's structured results file  none of the above (doc_history's state for it, if any, is counted)

Run (one line, on the server):
cd /opt/finlit/src && git fetch -q origin claude/923-sep-sheets-count && git show COMMIT:finlit-platform/backend/scripts/sep_sheets_count.py | bash finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -"""
import asyncio
import datetime
import os
import sys

END = datetime.date(2026, 9, 30)
FROM, TO = datetime.date(2026, 10, 1), datetime.date(2026, 12, 31)
MIN_CRORE = 1000

SQL = """
WITH big AS (SELECT symbol FROM listing_quotes WHERE market_cap >= $1),
sheet AS (SELECT symbol, bool_or(basis = 'standalone') AS st, bool_or(basis = 'consolidated') AS co FROM filing_statement_rows
          WHERE statement = 'bs' AND period_end = $2 AND superseded_at IS NULL GROUP BY symbol),
kept AS (SELECT DISTINCT symbol FROM document_pages WHERE kind = 'Results filing' AND filed BETWEEN $3 AND $4),
hist AS (SELECT symbol, string_agg(DISTINCT state, ',' ORDER BY state) AS states FROM doc_history
         WHERE kind = 'Results filing' AND fy = 2027 AND quarter = 2 GROUP BY symbol)
SELECT b.symbol, s.st, s.co, (k.symbol IS NOT NULL) AS kept, h.states
FROM big b LEFT JOIN sheet s ON s.symbol = b.symbol LEFT JOIN kept k ON k.symbol = b.symbol LEFT JOIN hist h ON h.symbol = b.symbol
"""


def groups(rows):
    """The four groups' counts from one row per company (symbol, st, co, kept, states). Pure: tested."""
    out = {"companies": len(rows), "held": 0, "held_both": 0, "held_standalone_only": 0, "held_consolidated_only": 0,
           "from_kept_filing": 0, "with_doc_history": 0, "needs_exchange_file": 0, "needs_by_doc_history_state": {}}
    for r in rows:
        if r["st"] or r["co"]:
            out["held"] += 1
            key = "held_both" if r["st"] and r["co"] else "held_standalone_only" if r["st"] else "held_consolidated_only"
            out[key] += 1
        elif r["kept"]:
            out["from_kept_filing"] += 1
        elif r["states"] and "pending" in r["states"].split(","):
            out["with_doc_history"] += 1
        else:
            out["needs_exchange_file"] += 1
            st = r["states"] or "not listed"
            out["needs_by_doc_history_state"][st] = out["needs_by_doc_history_state"].get(st, 0) + 1
    return out


async def main(conn=None):
    import asyncpg
    own = conn is None
    if own:
        conn = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "60000"})
    try:
        rows = await conn.fetch(SQL, MIN_CRORE, END, FROM, TO)
    finally:
        if own:
            await conn.close()
    g = groups(rows)
    print(f"Companies at or above Rs {MIN_CRORE:,} crore: {g['companies']}")
    print(f"1 held today (a 30 Sep 2026 balance sheet row): {g['held']} (both bases {g['held_both']}, standalone only "
          f"{g['held_standalone_only']}, consolidated only {g['held_consolidated_only']})")
    print(f"2 not held, its results filing for the quarter kept: {g['from_kept_filing']}")
    print(f"3 not kept, doc-history lists it as pending: {g['with_doc_history']}")
    print(f"4 none of these, needs the exchange's structured results file: {g['needs_exchange_file']} "
          f"(doc-history's state: {', '.join(f'{k} {v}' for k, v in sorted(g['needs_by_doc_history_state'].items())) or 'none'})")
    print("END")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
