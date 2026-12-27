"""Does any filing FinLit keeps for Titan print its gold on loan (gold metal loan, gold on lease) with an amount and a date? (the coordinator,
27 Dec 2026, for the borrowings on Titan's page). Read-only on the database: SELECT only on document_pages, in a read-only session with a
60 s statement timeout, one document's pages at a time. Prints at most 120 lines of at most 160 characters: every kept TITAN document, newest
first, that has such a line, with each line and the line above it (its date or column head) and its page; then the counts and "END".

Run (one line, on the server):
cd /opt/finlit/src && git fetch -q origin claude/887-owner-scripts && git show COMMIT:finlit-platform/backend/scripts/titan_gold_on_loan.py | bash finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -
(COMMIT: the commit the coordinator checked)."""
import asyncio
import json
import os
import re

import asyncpg

RX = re.compile(r"gold\s+(?:metal\s+)?(?:on\s+)?(?:loans?|lease)|\bgold\s+metal\s+loans?\b|\bGML\b|\bGOL\b|gold\s+deposit|bullion\s+(?:loan|borrow)",
                re.I)
MAX_LINES, WIDTH, PER_DOC = 120, 160, 8
out = []


def say(s):
    if len(out) < MAX_LINES - 1:
        out.append(s.replace("\n", " ")[:WIDTH])


async def main():
    conn = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "60000"})
    try:
        docs = await conn.fetch("SELECT link, kind, filed FROM document_pages WHERE symbol = 'TITAN' ORDER BY filed DESC NULLS LAST")
        say(f"TITAN documents kept: {len(docs)}")
        with_line = 0
        for d in docs:
            pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", d["link"])
            pages = pages if isinstance(pages, list) else json.loads(pages or "[]")
            found = []
            for i, p in enumerate(pages):
                lines = [ln.strip() for ln in str(p or "").splitlines() if ln.strip()]
                for k, ln in enumerate(lines):
                    if RX.search(ln):
                        found.append((i + 1, lines[k - 1] if k else "", ln))
            if found:
                with_line += 1
                say(f"== {d['kind']} | {d['filed']} | {len(pages)} pages | {d['link'].rsplit('/', 1)[-1]}")
                for pg, above, ln in found[:PER_DOC]:
                    say(f"   p{pg}: [{above[:60]}] {ln}")
                if len(found) > PER_DOC:
                    say(f"   ... {len(found) - PER_DOC} more such lines in this document")
        say(f"documents with a gold-on-loan line: {with_line} of {len(docs)}")
    finally:
        await conn.close()
    print("\n".join(out + ["END"]))


asyncio.run(main())
