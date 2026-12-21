"""Task #789 follow-up (21 Dec 2026): reports of lenders built before their operating profit was struck after interest (#1845) are rebuilt by the
nightly refresh, NBFCs, financial institutions and housing finance companies only, without a SNAPSHOT_VERSION bump that would rebuild every company.
A3-odd measured live at 04:00 UTC: NBFC 4 of 25, financial institutions 2 of 9, housing finance 0 of 20 were on the new basis."""
import json
from datetime import timedelta

import pytest
from test_integration import make_settings, store  # noqa: F401

from finlit import snapshot, worker
from finlit.finedge import FinEdgeClient

pytestmark = pytest.mark.integration


def test_a_new_report_carries_the_lender_basis_stamp(reliance_sections):
    assert reliance_sections["summary"]["meta"]["lenderOp"] == snapshot.LENDER_OP == 1


async def test_only_a_lender_other_than_a_bank_built_before_1845_is_queued_for_rebuild(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    assert "RELIANCE" not in await store.pending_symbols(limit=50)                 # fresh, and not a lender

    async def summary(lender, stamped):
        async with store.pool.acquire() as conn:
            body = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
            body["iqInputs"]["lender"] = lender
            body["meta"].pop("lenderOp", None)
            if stamped:
                body["meta"]["lenderOp"] = snapshot.LENDER_OP
            await conn.execute("UPDATE snapshots SET body = $1 WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", json.dumps(body))

    try:
        await summary(lender=True, stamped=False)
        assert "RELIANCE" in await store.pending_symbols(limit=50)                 # a lender built before #1845: rebuilt
        await summary(lender=True, stamped=True)
        assert "RELIANCE" not in await store.pending_symbols(limit=50)             # built after: left alone
        await summary(lender=False, stamped=False)
        assert "RELIANCE" not in await store.pending_symbols(limit=50)             # not a lender: no rebuild for this
        await summary(lender=True, stamped=False)
        async with store.pool.acquire() as conn:
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ('RELIANCE', 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1)
                                  ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry""")
        assert "RELIANCE" not in await store.pending_symbols(limit=50)             # a bank: its operating profit was always after interest
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = 'RELIANCE' AND source = 'test'")


async def test_a_report_the_code_says_to_rebuild_comes_before_a_merely_stale_one_whatever_their_rank(store):  # noqa: F811
    # 21 Dec 2026: the lender reports were still waiting days after #1954, because the nightly budget went to the top-ranked companies first, every
    # night. Same selection, same budget: only the order changes, never-loaded first, then the reports to rebuild, then the merely stale by rank.
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY50', 'TCS') ON CONFLICT DO NOTHING")
        ranked = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM ({store.RANKED}) x ORDER BY rn")]
        top, low = "TCS", ranked[-1]                                          # a NIFTY 50 member, and the lowest-ranked company
        assert ranked.index(top) < ranked.index(low)
        body = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
        stale = dict(body, iqInputs={**body["iqInputs"], "lender": False})
        lender = dict(body, iqInputs={**body["iqInputs"], "lender": True}, meta={k: v for k, v in body["meta"].items() if k != "lenderOp"})
        cols = [r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'snapshots'")]
        others = [c for c in cols if c not in ("symbol", "body", "generated_at", "id")]
        sel = ", ".join(others)
        for sym, b, age in ((top, stale, timedelta(days=3)), (low, lender, timedelta(hours=1))):
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1", sym)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, $2, now() - $3::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", sym, json.dumps(b), age)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, body, now() - $2::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials' ON CONFLICT DO NOTHING", sym, age)
    try:
        pending = await store.pending_symbols()
        assert top in pending and low in pending                              # both selected, as before
        assert pending.index(low) < pending.index(top)                        # the lender to rebuild first, although ranked last
        held = [s for s in pending if s in (top, low, "RELIANCE")]
        assert held == [low, top]                                             # RELIANCE: fresh, not a lender, not selected
        never = next(x for x in ranked if x not in (top, low, "RELIANCE"))     # never built nor attempted: first of the rest, after the rebuild
        assert pending.index(low) < pending.index(never) < pending.index(top)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [top, low])
            await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY50' AND symbol = 'TCS'")


async def test_a_company_attempted_last_night_waits_behind_a_page_built_days_ago_and_a_never_attempted_one_goes_first(store):  # noqa: F811
    # C2's rotation (21 Dec 2026): about 20% of the top set had never loaded, some failing every night, and as "never loaded" they went first every
    # night, so the top pages stayed stale up to 243 h. Never loaded goes first only if never attempted; the rest go oldest first by the later of
    # their build and their last attempt. A code-driven rebuild already attempted since its report was built also waits its turn.
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        ranked = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM ({store.RANKED}) x ORDER BY rn")]
        old, tried, fresh = "TCS", ranked[-1], ranked[-2]                     # a page built 3 days ago; a missing company tried last night; one never tried
        body = await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'")
        cols = [r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'snapshots'")]
        sel = ", ".join(c for c in cols if c not in ("symbol", "body", "generated_at", "id"))
        await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [old, tried, fresh])
        await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, $2, now() - interval '3 days', {sel} FROM snapshots "  # nosec B608
                           "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", old, body)
        await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, body, now() - $2::interval, {sel} FROM snapshots "  # nosec B608
                           "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials' ON CONFLICT DO NOTHING", old, timedelta(days=3))
        await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, started_at) VALUES ($1, 'consolidated', 'failed', now() - interval '12 hours')",
                           tried)
    try:
        pending = await store.pending_symbols()
        assert {old, tried, fresh} <= set(pending)                            # all three still selected
        assert pending.index(fresh) < pending.index(old) < pending.index(tried)   # (c) never attempted first; (b) tried last night after 3 days old
        # a lender report to rebuild, already attempted (failed) after it was built: no longer first, it waits behind the 3-day-old page
        lender = json.loads(body)
        lender["iqInputs"]["lender"] = True
        lender["meta"].pop("lenderOp", None)
        async with store.pool.acquire() as conn:
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, $2, now() - interval '1 day', {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary' ON CONFLICT DO NOTHING", tried, json.dumps(lender))
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, body, now() - $2::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials' ON CONFLICT DO NOTHING", tried, timedelta(days=1))
        pending = await store.pending_symbols()
        assert pending.index(old) < pending.index(tried)
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ingest_runs WHERE symbol = $1", tried)
        pending = await store.pending_symbols()
        assert pending.index(tried) < pending.index(old)                      # not yet attempted since its build: first among the rebuilds
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [old, tried, fresh])
            await conn.execute("DELETE FROM ingest_runs WHERE symbol = $1", tried)


async def test_a_lender_outside_the_top_set_is_rebuilt_after_the_whole_top_set_once_and_a_bank_never(store):  # noqa: F811
    # The coordinator's option b (21 Dec 2026): about 406 of the 571 Finance companies are outside the top INGEST_LIMIT, so their lender reports
    # were rebuilt only when somebody opened the page. Now selected too, after the whole top set (its order unchanged), each once; never a bank.
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY50', 'TCS') ON CONFLICT DO NOTHING")
        ranked = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM ({store.RANKED}) x ORDER BY rn")]
        top, low = "TCS", ranked[-1]
        assert ranked.index(top) < 3 <= ranked.index(low)                    # TCS inside a top set of 3, the lowest-ranked company outside it
        body = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
        cols = [r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'snapshots'")]
        sel = ", ".join(c for c in cols if c not in ("symbol", "body", "generated_at", "id"))

        async def put(sym, b, age):
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1", sym)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, $2, now() - $3::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", sym, json.dumps(b), age)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, body, now() - $2::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials' ON CONFLICT DO NOTHING", sym, age)

        stale = dict(body, iqInputs={**body["iqInputs"], "lender": False})
        lender = dict(body, iqInputs={**body["iqInputs"], "lender": True}, meta={k: v for k, v in body["meta"].items() if k != "lenderOp"})
        await put(top, stale, timedelta(days=3))
        await put(low, lender, timedelta(hours=1))
    try:
        pending = await store.pending_symbols(limit=3)
        assert low in pending and top in pending                              # the lender outside the top set is selected now
        assert pending.index(top) < pending.index(low)                        # after the whole top set, whose order is unchanged
        assert await store.lender_rebuilds_pending(limit=3) == {"top": 0, "outside": 1}
        async with store.pool.acquire() as conn:
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1)
                                  ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry""", low)
        assert low not in await store.pending_symbols(limit=3)                # a bank: its operating profit was always after interest
        assert await store.lender_rebuilds_pending(limit=3) == {"top": 0, "outside": 0}
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1 AND source = 'test'", low)
            await put(low, dict(lender, meta={**lender["meta"], "lenderOp": snapshot.LENDER_OP}), timedelta(hours=1))
        assert low not in await store.pending_symbols(limit=3)                # rebuilt on the new basis: never selected again for this
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [top, low])
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1 AND source = 'test'", low)
            await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY50' AND symbol = 'TCS'")


async def test_a_summary_without_a_financials_section_is_built_again_with_the_never_built_ones(store):  # noqa: F811
    # 21 Dec 2026: Bikaji, Dodla and EIFFL answered "busy" for their financials: a report with a summary but no financials section was picked only
    # once its summary went stale. Now it is picked whatever its age, ordered with the never-built ones (after the code-driven rebuilds), once.
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    half, old = "TCS", "INFY"
    async with store.pool.acquire() as conn:
        cols = [r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'snapshots'")]
        sel = ", ".join(c for c in cols if c not in ("symbol", "generated_at", "id"))
        await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [half, old])
        # TCS: a fresh summary only; INFY: every section, built three days ago
        await conn.execute(f"INSERT INTO snapshots (symbol, generated_at, {sel}) SELECT $1, now() - interval '1 hour', {sel} FROM snapshots "  # nosec B608
                           "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", half)
        await conn.execute(f"INSERT INTO snapshots (symbol, generated_at, {sel}) SELECT $1, now() - interval '3 days', {sel} FROM snapshots "  # nosec B608
                           "WHERE symbol = 'RELIANCE' AND statement = 'consolidated'", old)
    try:
        pending = await store.pending_symbols()
        assert half in pending and old in pending and "RELIANCE" not in pending   # summary only: picked; both sections and fresh: not picked
        assert pending.index(half) < pending.index(old)                           # with the never-built ones, before a merely stale page
        assert await store.financials_missing() == 1
        async with store.pool.acquire() as conn:                                  # tried since that summary was built (and failed): waits its turn
            await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, started_at) VALUES ($1, 'consolidated', 'failed', now() - interval '10 minutes')", half)
        pending = await store.pending_symbols()
        assert half in pending and pending.index(old) < pending.index(half)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [half, old])
            await conn.execute("DELETE FROM ingest_runs WHERE symbol = $1", half)
