"""Task #840 part 2 (docs/finlit-ai/PLAN.md D7): an answer replayed on the same data (finlit/ask/replay.py).

  1. A filing read is kept as references to its pages, every other read as one compressed copy by sha (shared), the member's own lists never.
  2. Off by default (migration 316): nothing is kept. With the switch on, the answer's trace replays its figures on the kept data.
"""
from __future__ import annotations

import json
from datetime import date

from finlit.ask import replay as R
from test_ask import pg
from test_auth import app, signed_in  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811

LINK = "https://nsearchives.nseindia.in/corporate/D7R_results.pdf"
DOC = json.dumps({"data": {"document": "Results filing", "filed": "2026-10-17", "link": LINK, "text": [{"page": 2, "text": "Net profit 1,494 crore."}]}})
RATIOS = '{"data": {"latest": {"roe": {"value": 43.37}}}}'


def test_references_copies_and_nothing_personal():
    rows, blobs, left = R.plan([("read_company_document", {"symbol": "D7R"}, DOC), ("get_ratios", {"symbol": "TCS"}, RATIOS),
                                ("get_ratios", {"symbol": "TCS"}, RATIOS), ("get_my_portfolio", {}, '{"holdings": [1]}')])
    assert rows[0] == {"name": "read_company_document", "args": {"symbol": "D7R"}, "pages": [{"link": LINK, "page": 2}]}
    assert rows[1]["sha"] == rows[2]["sha"] and len(blobs) == 1 and left == 1, "one copy for the same read; the member's own list left out"
    s = R.size_of(rows, blobs)
    assert s["blobs"] < s["raw"] and s["reads"] < 600


@pg
async def test_kept_only_with_the_switch_and_replayed_on_the_same_data(app):  # noqa: F811
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM document_pages WHERE symbol = 'D7R'")
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'D7R', 'Results filing', 't', $2, $3::jsonb)",
                           LINK, date(2026, 10, 17), json.dumps(["Page one.", "Net profit 1,494 crore."]))
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'ask_trace'")
    R.reset()
    reads = [("read_company_document", {"symbol": "D7R"}, DOC), ("get_ratios", {"symbol": "TCS"}, RATIOS)]
    answer = "Net profit was ₹1,494 Cr.\n- ROE 43.37% (TTM)"
    try:
        assert await R.keep(st, "q", answer, reads, "claude", "m", {"figures": 2, "found": 2, "notFound": 0}) is None, "off by default"
        async with st.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'ask_trace'")
        R.reset()
        tid = await R.keep(st, "What did D7R earn?", answer, reads, "claude", "m", {"figures": 2, "found": 2, "notFound": 0})
        assert tid and len(tid) == 16
        async with st.pool.acquire() as conn:
            got = await R.replay(conn, tid)
            row = await conn.fetchrow("SELECT reads, left_out FROM ask_trace WHERE id = $1", tid)
        assert got["same"] is True and got["figures"]["now"] == {"figures": 2, "found": 2, "notFound": 0}
        assert [r["kept"] for r in got["reads"]] == ["reference", "copy"] and got["question"] == "What did D7R earn?"
        assert "1,494" not in json.dumps(json.loads(row["reads"]) if isinstance(row["reads"], str) else row["reads"]), "a filing is a reference, not a copy"
        a = await signed_in(app, "admin-d7@example.com")
        assert (await a.get(f"/api/ask/trace/{tid}")).status_code in (401, 403), "administrators only"
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'ask_trace'")
            await conn.execute("DELETE FROM ask_trace WHERE question IN ('q', 'What did D7R earn?')")
            await conn.execute("DELETE FROM document_pages WHERE symbol = 'D7R'")
        R.reset()
