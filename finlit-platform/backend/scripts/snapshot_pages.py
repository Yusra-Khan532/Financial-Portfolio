"""Rule-read registry values stored under a quarter whose page is a full-year snapshot or "at a glance" page (the coordinator, 27 Dec 2026,
after Central Bank of India's NIM 3.07 was read from a page headed "statistics (For the Financial Year ended 31st Mar'2026)" and stored as
Q2 FY27's). Read-only: one SELECT over kpi_rule_values joined to document_pages, in a read-only session with a 60 s statement timeout. The
heading can sit anywhere on the page (Central Bank's sat below its figures), so the whole page is searched.

Prints at most 120 lines of at most 160 characters: the counts by reader and document kind, then each value (symbol, kpi, period, value,
reader, document kind and date, page), with the matched heading words and the value's quote; then "END, n values".

Run (one line, on the server):
cd /opt/finlit/src && git fetch -q origin claude/887-owner-scripts && git show COMMIT:finlit-platform/backend/scripts/snapshot_pages.py | bash finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -
(COMMIT: the commit the coordinator checked)."""
import asyncio
import collections
import os
import re

import asyncpg

HEAD = r"(for\s+the\s+financial\s+year\s+ended|for\s+the\s+year\s+ended\s+31(st)?\s+mar|at\s+a\s+glance|snapshot|full[\s-]+year\s+highlights)"
SQL = ("SELECT v.symbol, v.kpi, v.period, v.value, v.reader, v.kind, v.filed, v.page, v.quote, "
       "(regexp_match(d.pages ->> (v.page - 1), $1, 'i'))[1] AS head "
       "FROM kpi_rule_values v JOIN document_pages d ON d.link = v.link "
       "WHERE v.page IS NOT NULL AND v.page >= 1 AND (d.pages ->> (v.page - 1)) ~* $1 "
       "ORDER BY v.reader, v.symbol, v.kpi, v.period_end DESC")
MAX_LINES, WIDTH = 120, 160
out = []


def say(s):
    if len(out) < MAX_LINES - 1:
        out.append(re.sub(r"\s+", " ", s)[:WIDTH])


async def main():
    conn = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "60000"})
    try:
        rows = await conn.fetch(SQL, HEAD)
    finally:
        await conn.close()
    counts = collections.Counter((r["reader"], r["kind"]) for r in rows)
    say(f"values on a snapshot page: {len(rows)}")
    for (reader, kind), n in counts.most_common(20):
        say(f"  {reader} | {kind}: {n}")
    for r in rows:
        say(f"{r['symbol']} {r['kpi']} {r['period']} {r['value']} | {r['reader']} | {r['kind']} {r['filed']} p{r['page']} | [{r['head']}] {r['quote'] or ''}")
    print("\n".join(out + [f"END, {len(rows)} values"]))


asyncio.run(main())
