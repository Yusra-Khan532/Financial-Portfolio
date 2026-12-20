"""Task #885 (A8): the light `order-wins` job.

The filings FinLit already stores that the line job (finlit/filing_lines.py, task #793) kinded "Order win", newest first: each one's category,
subject and opening text read by rules (rules.py) and kept in order_win. Database and regular expressions only: no download, no outside site, no
model. Resumable: each batch is written as it is made, and the next run continues with what is left. A row read from the subject alone is read
again once the filing's opening text arrives (the filing-text job), and every row once when the rules change (rules.RULES). It starts only outside
market hours and the sector job's hours (registry FILING_HOURS), like its filing neighbours."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from . import rules

KIND = "Order win"
COLS = ("status", "status_why", "value_num", "value_unit", "value_currency", "value_cr", "value_qualifier", "value_basis", "value_text", "value_quote",
        "value_source", "value_why", "value_currency_why", "value_cr_why", "value_class", "value_class_quote", "book_num", "book_unit",
        "book_currency", "book_cr", "book_text", "book_quote", "book_why", "counterparty", "counterparty_quote", "counterparty_why", "scope",
        "scope_quote", "scope_why", "period", "period_quote", "period_why", "text_read")
NUMERIC = {"value_num", "value_cr", "book_num", "book_cr"}
# New order-win filings not read yet (feed_items_order_win_idx), then rows read by older rules or from the subject alone whose text has arrived.
TODO_NEW = ("SELECT f.id, f.symbol, f.company, f.item_date, f.link, f.category, f.title, f.lead FROM feed_items f "
            "WHERE f.line_kind = $1 AND f.source = $2 AND NOT EXISTS (SELECT 1 FROM order_win o WHERE o.feed_id = f.id) ORDER BY f.id DESC LIMIT $3")
TODO_AGAIN = ("SELECT f.id, f.symbol, f.company, f.item_date, f.link, f.category, f.title, f.lead FROM order_win o JOIN feed_items f ON f.id = o.feed_id "
              "WHERE o.rules IS DISTINCT FROM $1 OR (f.lead IS NOT NULL AND NOT o.from_lead) ORDER BY o.id DESC LIMIT $2")


def _upsert_sql() -> str:
    cols = ("feed_id", "symbol", "company", "filed", "link", "category", "subject", *COLS, "from_lead", "rules")
    casts = {"feed_id": "bigint", "filed": "date", "from_lead": "boolean", **{c: "numeric" for c in NUMERIC}}
    arrays = ", ".join(f"${i + 1}::{casts.get(c, 'text')}[]" for i, c in enumerate(cols))
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c != "feed_id")
    return (f"INSERT INTO order_win ({', '.join(cols)}) SELECT * FROM unnest({arrays}) "          # nosec B608: fixed column names
            f"ON CONFLICT (feed_id) DO UPDATE SET {sets}, read_at = now()")


UPSERT = _upsert_sql()


def row_of(r: Any) -> Dict[str, Any]:
    """One stored filing -> its order_win row (pure apart from reading the record)."""
    p = rules.parse(r["category"], r["title"], r["lead"])
    return {"feed_id": r["id"], "symbol": r["symbol"], "company": r["company"], "filed": r["item_date"], "link": r["link"], "category": r["category"],
            "subject": p["subject"], **{c: p.get(c) for c in COLS}, "from_lead": r["lead"] is not None, "rules": rules.RULES}


async def write(conn: Any, rows: List[Dict[str, Any]]) -> None:
    cols = ("feed_id", "symbol", "company", "filed", "link", "category", "subject", *COLS, "from_lead", "rules")
    await conn.execute(UPSERT, *[[r[c] for r in rows] for c in cols])


async def run(store: Any, max_minutes: float = 6.0, limit: int = 5000, batch: int = 500) -> Dict[str, Any]:
    """`order-wins`: the newest order-win filings not read yet, then any read by older rules or before their text arrived, a batch at a time,
    until the time box or `limit`."""
    from ..feed import FILING_SOURCE
    started = time.monotonic()
    done = new = with_value = not_order = 0
    while done < limit and time.monotonic() - started < max_minutes * 60:
        n = min(batch, limit - done)
        async with store.pool.acquire() as conn:
            recs = await conn.fetch(TODO_NEW, KIND, FILING_SOURCE, n)
            fresh = bool(recs)
            if not recs:
                recs = await conn.fetch(TODO_AGAIN, rules.RULES, n)
            if not recs:
                break
            rows = [row_of(r) for r in recs]
            await write(conn, rows)
        done += len(rows)
        new += len(rows) if fresh else 0
        with_value += sum(1 for r in rows if r["value_num"] is not None and r["status"] == "order")
        not_order += sum(1 for r in rows if r["status"] == "not_order")
    async with store.pool.acquire() as conn:
        left = await conn.fetchval("SELECT count(*) FROM (SELECT 1 FROM feed_items f WHERE f.line_kind = $1 AND f.source = $2 AND NOT EXISTS "
                                   "(SELECT 1 FROM order_win o WHERE o.feed_id = f.id) LIMIT 10001) x", KIND, FILING_SOURCE)
    return {"status": "ok", "read": done, "new": new, "withValue": with_value, "notOrder": not_order, "left": int(left),
            "leftNote": "10,000 or more" if left > 10000 else None, "rules": rules.RULES, "seconds": round(time.monotonic() - started, 1)}


async def has_work(store: Any) -> Optional[bool]:
    """The probe: an order-win filing not read yet, or a row by older rules or read before its text arrived. Index reads, milliseconds."""
    from ..feed import FILING_SOURCE
    try:
        async with store.pool.acquire() as conn:
            if await conn.fetchval(TODO_NEW.replace("SELECT f.id, f.symbol, f.company, f.item_date, f.link, f.category, f.title, f.lead", "SELECT 1"),
                                   KIND, FILING_SOURCE, 1):
                return True
            return bool(await conn.fetch(TODO_AGAIN, rules.RULES, 1))
    except Exception:
        return None


async def summary(pool: Any) -> Dict[str, Any]:
    """How much is held: order wins, with a stated value, the newest filing date."""
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT count(*) FILTER (WHERE status = 'order') AS orders, count(*) FILTER (WHERE status = 'order' AND value_num IS NOT NULL) "
                                "AS valued, max(filed) FILTER (WHERE status = 'order') AS newest, min(filed) FILTER (WHERE status = 'order') AS since FROM order_win")
    return {"orders": r["orders"], "withValue": r["valued"], "newest": r["newest"].isoformat() if r["newest"] else None,
            "since": r["since"].isoformat() if r["since"] else None}
