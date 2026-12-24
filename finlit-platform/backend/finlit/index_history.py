"""Each index's long price history from FinLit's own stored copy (24 Dec 2026, for #899; CMD-10 "gold vs Nifty over 20 years").

The history route (/api/indices/<code>/history, finlit/indices.py) asks FinEdge for five years only, so the Nifty 50 began on 23 Dec 2021. The
FinEdge capture (finlit/finedge_capture.py) has already asked FinEdge for every index's whole price history: endpoint "index:price-historical",
in 5-year windows chained back toward 1990 until FinEdge has nothing older, each answer kept as received in finedge_raw. load_from_capture reads
those stored answers into index_levels: no new provider call, FinEdge's own dates and figures (the same row shape and checks as the live route,
indices.shape_levels), the newest answer for a day winning. Idempotent: run again, the same rows. Its result names, per index, the first and
last day and the row count. The history route then serves the stored days older than its live five years, up to indices.MAX_YEARS.
"""
from __future__ import annotations

import gzip
import json
import logging
from datetime import date
from typing import Any, Dict, List

log = logging.getLogger("finlit.index_history")
ENDPOINT = "index:price-historical"
SOURCE = "finedge-capture"
BATCH = 200

UPSERT = ("INSERT INTO index_levels (code, d, c, o, h, l, source, fetched_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
          "ON CONFLICT (code, d) DO UPDATE SET c = EXCLUDED.c, o = EXCLUDED.o, h = EXCLUDED.h, l = EXCLUDED.l, source = EXCLUDED.source, "
          "fetched_at = EXCLUDED.fetched_at WHERE index_levels.fetched_at IS NULL OR EXCLUDED.fetched_at >= index_levels.fetched_at")


async def load_from_capture(store: Any) -> Dict[str, Any]:
    """Read every stored 200 answer of the capture's index price history into index_levels, oldest answer first (so the newest wins a day)."""
    from .indices import shape_levels
    answers, days, skipped = 0, 0, 0
    after = 0
    async with store.pool.acquire() as conn:
        while True:
            rows = await conn.fetch("SELECT id, params->>'index_symbol' AS code, body_gz, fetched_at FROM finedge_raw "
                                    "WHERE endpoint = $1 AND http_status = 200 AND id > $2 ORDER BY id LIMIT $3", ENDPOINT, after, BATCH)
            if not rows:
                break
            after = rows[-1]["id"]
            for r in sorted(rows, key=lambda x: (x["fetched_at"], x["id"])):
                code = str(r["code"] or "").strip().upper()
                try:
                    payload = json.loads(gzip.decompress(bytes(r["body_gz"])))
                except Exception:   # nosec B112 - one unreadable answer never stops the others; counted
                    skipped += 1
                    continue
                levels = shape_levels(payload, 1000)["rows"]
                if not code or not levels:
                    continue
                answers += 1
                await conn.executemany(UPSERT, [(code, date.fromisoformat(x["d"]), x["c"], x.get("o"), x.get("h"), x.get("l"), SOURCE, r["fetched_at"]) for x in levels])
                days += len(levels)
        summary = await conn.fetch("SELECT code, min(d) AS first, max(d) AS last, count(*) AS n FROM index_levels WHERE source = $1 "
                                   "GROUP BY code ORDER BY code", SOURCE)
    indices: List[Dict[str, Any]] = [{"code": s["code"], "first": s["first"].isoformat(), "last": s["last"].isoformat(), "rows": int(s["n"])}
                                     for s in summary]
    for x in indices:
        log.info("index history %s: %s to %s, %d days", x["code"], x["first"], x["last"], x["rows"])
    return {"status": "ok", "answers": answers, "daysRead": days, "unreadable": skipped, "providerCalls": 0, "indices": indices}


async def stored_levels(store: Any, code: str, before: str = "9999-12-31") -> List[Dict[str, Any]]:
    """The stored days of one index before `before` (ISO date), oldest first, in the history route's row shape. Never raises: [] on any error."""
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT d, c, o, h, l FROM index_levels WHERE code = $1 AND d < $2 ORDER BY d", code, date.fromisoformat(before))
    except Exception as exc:   # the live five years are still served
        log.warning("stored index history for %s not read: %s", code, type(exc).__name__)
        return []
    out = []
    for r in rows:
        row: Dict[str, Any] = {"d": r["d"].isoformat(), "c": r["c"]}
        if r["o"] is not None and r["h"] is not None and r["l"] is not None:
            row.update(o=r["o"], h=r["h"], l=r["l"])
        out.append(row)
    return out
