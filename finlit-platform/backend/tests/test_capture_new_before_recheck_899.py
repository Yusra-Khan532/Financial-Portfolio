"""24 Dec 2026 (for #899, the coordinator at 21:17 UTC): of the 63,573 pending requests that night, 61,143 were the final pass's second look at
answers already held (recheck) and only 2,430 had never been captured. In the old order (lane, tier, rank) a never-captured request in a later
tier or lane waited behind thousands of re-checks. Now mark_verification puts a pending re-check of lane 1 in RECHECK_LANE_FOLLOWED and of
lane 2 in RECHECK_LANE, after every never-captured request; the ask-again (-2), at-risk (-1) and verification (0) lanes keep their places;
nothing is dropped; a failing request waits for its next_try_at and never holds the head; an answered re-check goes back to its own lane."""
from datetime import date

import pytest

from finlit import finedge_capture as fc
from test_integration import make_settings, store  # noqa: F401

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]
TODAY = date(2026, 12, 24)


async def _reset(conn):
    await conn.execute("TRUNCATE finedge_plan, finedge_raw")
    await conn.execute("DELETE FROM seo_facts WHERE symbol IN ('GONECO', 'NIFCO', 'PLAINCO', 'OTHERCO')")
    await conn.execute("DELETE FROM snapshots WHERE symbol IN ('GONECO', 'NIFCO', 'PLAINCO', 'OTHERCO')")
    await conn.execute("DELETE FROM index_members WHERE index_code IN ('NIFTY500', 'NIFTYBANK')")


async def _key(conn, symbol, endpoint):
    return await conn.fetchval("SELECT req_key FROM finedge_plan WHERE symbol = $1 AND endpoint = $2 ORDER BY req_key LIMIT 1", symbol, endpoint)


async def _setup(conn):
    """Today's lanes in one plan: NIFCO is in the verification index (lane 0 for its verification endpoints, lane 1 for the rest), PLAINCO and
    OTHERCO are plain (lane 2), GONECO was pruned (at-risk, -1). Every request is a re-check except the few marked new below."""
    await _reset(conn)
    await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', 'NIFCO')")
    await conn.execute("INSERT INTO seo_facts (symbol, statement, facts) VALUES ('GONECO', 'consolidated', '{}')")
    rows = (fc.company_rows("NIFCO", 1, TODAY) + fc.company_rows("PLAINCO", 2, TODAY) + fc.company_rows("OTHERCO", 3, TODAY)
            + fc.company_rows("GONECO", 4, TODAY))
    await fc.insert_rows(conn, rows)
    await conn.execute("UPDATE finedge_plan SET recheck = true")                       # all a second look ...
    new = {"plain_div": await _key(conn, "OTHERCO", "dividend"), "plain_ca": await _key(conn, "OTHERCO", "corporate-actions")}
    await conn.execute("UPDATE finedge_plan SET recheck = false WHERE req_key = ANY($1::text[])", list(new.values()))   # ... but two never captured
    asked = await _key(conn, "PLAINCO", "company-profile")
    await conn.execute("UPDATE finedge_plan SET meta = meta || '{\"reask\": 1}'::jsonb WHERE req_key = $1", asked)
    await fc.mark_verification(conn)
    return new, asked


async def _drain(conn, n):
    out = []
    for _ in range(n):
        c = await fc._claim(conn)
        if c is None:
            break
        out.append(c)
        await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", c["req_key"])
    return out


async def test_never_captured_requests_go_before_every_plain_recheck_and_the_first_lanes_keep_their_place(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        new, asked = await _setup(conn)
        planned = await conn.fetchval("SELECT count(*) FROM finedge_plan")
        lanes = {r["lane"]: r["n"] for r in await conn.fetch("SELECT lane, count(*) AS n FROM finedge_plan GROUP BY 1")}
        assert {fc.REASK_LANE, fc.AT_RISK_LANE, 0, 2, fc.RECHECK_LANE_FOLLOWED, fc.RECHECK_LANE} <= set(lanes)
        order = await _drain(conn, planned)
        keys = [c["req_key"] for c in order]
        lane_of = {r["req_key"]: r for r in await conn.fetch("SELECT req_key, symbol, endpoint FROM finedge_plan")}
        assert keys[0] == asked                                                        # the operator's ask-again first
        first_plain_recheck = min(i for i, k in enumerate(keys) if lane_of[k]["symbol"] in ("PLAINCO", "OTHERCO") and k not in new.values() and k != asked)
        first_nifco_other = min(i for i, k in enumerate(keys) if lane_of[k]["symbol"] == "NIFCO" and lane_of[k]["endpoint"] not in fc.VERIFY_ENDPOINTS)
        at_risk = [i for i, k in enumerate(keys) if lane_of[k]["symbol"] == "GONECO" and (lane_of[k]["endpoint"].startswith(("financials:", "shareholdings:")) or lane_of[k]["endpoint"] == "daily-quotes")]
        verif = [i for i, k in enumerate(keys) if lane_of[k]["symbol"] == "NIFCO" and lane_of[k]["endpoint"] in fc.VERIFY_ENDPOINTS]
        pos_new = [keys.index(k) for k in new.values()]
        assert max(at_risk) < min(verif)                                               # at-risk before verification, as before
        assert max(verif) < min(pos_new)                                               # verification keeps its first place
        assert max(pos_new) < first_plain_recheck and max(pos_new) < first_nifco_other  # the never-captured (lane 2, tier 4) before every re-check
        assert len(keys) == planned and await conn.fetchval("SELECT count(*) FROM finedge_plan") == planned   # nothing dropped


async def test_inside_the_never_captured_group_the_old_tier_and_rank_order_holds(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        new, _ = await _setup(conn)
        await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE lane < 1")          # the first lanes done
        got = [c["req_key"] for c in await _drain(conn, 2)]
        exp = [r["req_key"] for r in await conn.fetch(
            "SELECT req_key FROM finedge_plan WHERE req_key = ANY($1::text[]) ORDER BY tier, rank, req_key", list(new.values()))]
        assert got == exp


async def test_a_request_that_keeps_failing_never_holds_the_head(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        new, _ = await _setup(conn)
        await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE lane < 1")
        stuck = new["plain_div"]
        await conn.execute("UPDATE finedge_plan SET next_try_at = now() + interval '1 hour', attempts = 2 WHERE req_key = $1", stuck)   # failing: waits
        c = await fc._claim(conn)
        assert c["req_key"] != stuck                                                   # the rest go on
        await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", c["req_key"])
        nxt = await fc._claim(conn)
        assert nxt["req_key"] != stuck
        await conn.execute("UPDATE finedge_plan SET next_try_at = now() - interval '1 second' WHERE req_key = $1", stuck)   # its time comes
        assert (await fc._claim(conn))["req_key"] == stuck                             # then it goes first again among the waiting


async def test_an_answered_recheck_goes_back_to_its_own_lane(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _setup(conn)
        k = await conn.fetchval("SELECT req_key FROM finedge_plan WHERE lane = $1 LIMIT 1", fc.RECHECK_LANE)
        k1 = await conn.fetchval("SELECT req_key FROM finedge_plan WHERE lane = $1 LIMIT 1", fc.RECHECK_LANE_FOLLOWED)
        await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = ANY($1::text[])", [k, k1])
        await fc.mark_verification(conn)
        assert await conn.fetchval("SELECT lane FROM finedge_plan WHERE req_key = $1", k) == 2
        assert await conn.fetchval("SELECT lane FROM finedge_plan WHERE req_key = $1", k1) == 1


async def test_with_no_rechecks_the_lanes_are_as_before(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _reset(conn)
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', 'NIFCO')")
        await fc.insert_rows(conn, fc.company_rows("NIFCO", 1, TODAY) + fc.company_rows("PLAINCO", 2, TODAY))
        await fc.mark_verification(conn)
        assert {r["lane"] for r in await conn.fetch("SELECT DISTINCT lane FROM finedge_plan")} <= {0, 1, 2}
