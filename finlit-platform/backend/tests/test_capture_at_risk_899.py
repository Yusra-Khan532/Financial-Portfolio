"""23 Dec 2026 (for #899; the coordinator, after A12b's read of Store.prune): the 21 Dec prune ran before the no-copy guard (#2206) and dropped
companies' stored reports and daily prices without checking for a FinEdge capture copy. FinEdge's renewal to 22 Jan is provisional, so the
companies FinLit no longer holds a report for (a page-facts row kept at the drop, seo_facts, and no snapshots row) have their pending statement,
shareholding and daily-price requests asked first (AT_RISK_LANE), behind only the requests the operator asked for again. Nothing is skipped or
removed; only the order changes, and a request answered goes back to its own lane."""
from datetime import date

import pytest

from finlit import finedge_capture as fc
from test_integration import make_settings, store  # noqa: F401

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]
TODAY = date(2026, 12, 23)


async def _reset(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE finedge_plan, finedge_raw")
        await conn.execute("DELETE FROM seo_facts WHERE symbol IN ('GONECO', 'KEPTCO', 'SMALLCO')")
        await conn.execute("DELETE FROM snapshots WHERE symbol IN ('GONECO', 'KEPTCO', 'SMALLCO')")
        await conn.execute("DELETE FROM index_members WHERE index_code IN ('NIFTY500', 'NIFTYBANK')")


async def test_the_pruned_companies_statements_shareholding_and_prices_are_asked_first(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        # GONECO was dropped by a prune (its page facts kept, no stored report); KEPTCO still has its report; SMALLCO was never built
        await conn.execute("INSERT INTO seo_facts (symbol, statement, facts) VALUES ('GONECO', 'consolidated', '{}'), ('KEPTCO', 'consolidated', '{}')")
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('KEPTCO', 'consolidated', 'summary', '{}', 'e', now())")
        rows = fc.company_rows("KEPTCO", 1, TODAY) + fc.company_rows("GONECO", 2, TODAY) + fc.company_rows("SMALLCO", 3, TODAY)
        await fc.insert_rows(conn, rows)
        planned = await conn.fetchval("SELECT count(*) FROM finedge_plan")
        await fc.mark_verification(conn)
        risk = {(r["symbol"], r["endpoint"]) for r in await conn.fetch("SELECT symbol, endpoint FROM finedge_plan WHERE lane = $1", fc.AT_RISK_LANE)}
        assert risk and {s for s, _ in risk} == {"GONECO"}                                   # only the dropped company
        eps = {e for _, e in risk}
        assert "financials:pl:annual" in eps and "shareholdings:pattern" in eps and "daily-quotes" in eps
        assert all(e.startswith(("financials:", "shareholdings:")) or e == "daily-quotes" for e in eps)   # what a rebuilt report needs
        assert ("GONECO", "dividend") not in risk
        keys = {r["req_key"] for r in await conn.fetch("SELECT req_key FROM finedge_plan WHERE lane = $1", fc.AT_RISK_LANE)}
        first = []
        for _ in range(len(keys)):
            c = await fc._claim(conn)
            first.append(c["req_key"])
            await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", c["req_key"])
        assert set(first) == keys                                                            # the whole at-risk set before anything else
        await fc.mark_verification(conn)
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE lane = $1", fc.AT_RISK_LANE) == 0   # answered: back in its own lane
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan") == planned           # nothing dropped


async def test_the_operators_ask_again_lane_still_comes_first(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO seo_facts (symbol, statement, facts) VALUES ('GONECO', 'consolidated', '{}')")
        rows = fc.company_rows("SMALLCO", 3, TODAY) + fc.company_rows("GONECO", 9, TODAY)     # GONECO ranks after SMALLCO in the tiers' own order
        await fc.insert_rows(conn, rows)
        asked = await conn.fetchval("SELECT req_key FROM finedge_plan WHERE symbol = 'SMALLCO' AND endpoint = 'dividend' LIMIT 1")
        await conn.execute("UPDATE finedge_plan SET meta = meta || '{\"reask\": 1}'::jsonb WHERE req_key = $1", asked)
        await fc.mark_verification(conn)
        assert fc.REASK_LANE < fc.AT_RISK_LANE < 0
        assert (await fc._claim(conn))["req_key"] == asked                                   # the hand-asked request first
        assert (await fc._claim(conn))["symbol"] == "GONECO"                                 # then the at-risk set


async def test_a_company_with_its_report_is_not_at_risk(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO seo_facts (symbol, statement, facts) VALUES ('KEPTCO', 'consolidated', '{}')")
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('KEPTCO', 'consolidated', 'summary', '{}', 'e', now())")
        await fc.insert_rows(conn, fc.company_rows("KEPTCO", 1, TODAY))
        await fc.mark_verification(conn)
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE lane = $1", fc.AT_RISK_LANE) == 0
