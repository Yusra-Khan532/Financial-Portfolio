"""Task #896: how much of FinLit's held text gave a reported EPS (docs/finlit-ai/REPORTED-EPS.md, section 5). Read-only: counts only.

    python scripts/reported_eps_coverage.py            # inside the jobs or app container (it reads DATABASE_URL from the environment)

Prints the results filings and annual reports held, read by this reader version and with a value kept, by kind; the companies with any such
document; the companies and company-years with a yearly reported EPS; and the reasons values were not read, most frequent first."""
from __future__ import annotations

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


async def main() -> None:
    from finlit.config import get_settings
    from finlit.repeps import service as S
    from finlit.store import Store
    store = await Store.connect(get_settings())
    try:
        out = await S.coverage(store)
        async with store.pool.acquire() as c:
            rows = await c.fetch("SELECT not_read FROM reported_eps_reads WHERE reader = $1", S.RD.READER)
        why: dict = {}
        for r in rows:
            nr = json.loads(r["not_read"]) if isinstance(r["not_read"], str) else (r["not_read"] or {})
            for k, n in nr.items():
                if isinstance(n, int):
                    why[k] = why.get(k, 0) + n
        out["notRead"] = dict(sorted(why.items(), key=lambda x: -x[1])[:15])
        print(json.dumps(out, indent=1, default=str))
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
