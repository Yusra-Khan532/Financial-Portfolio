"""23 Dec 2026 (for #899, A3-odd-2's 06:00 UTC check): SBI Card and Viji Finance missed the lender-by-kind rebuild of #2288. Both are FLAGGED
lenders (interest earned at least half of revenue) of a lender kind (NBFC), built before the lender-by-kind rule (no meta.lenderRule), and the
rebuild selection (store.LENDER_STALE, branch 2) took a lender-kind report only when it was NOT flagged; #1845's selection (branch 1) only takes
reports built before #1845. A rebuild under #2288 strikes their operating profit after interest (the build marks a lender kind's rows) and stamps
lenderRule 2, so it is asked once.

Now a flagged lender-kind report built before lenderRule 2 is rebuilt too (store.LENDER_FLAGGED_KIND): until 26 Dec 23:59 IST (the coordinator's date, set for FinEdge's end and kept after #2384 moved that end) only
inside the top set or among the reports members use or opened (pinned, viewed), first in that set's order (REBUILD); from 27 Dec every one, also
outside the top set, after the whole top set, each once, as #789 did. The read-time restatement (lender_basis.by_kind, stale) is unchanged, so a
flagged lender is never restated twice. Never a bank; never a sector that is not a lender kind."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from test_integration import make_settings, store  # noqa: F401

from finlit import snapshot, worker
from finlit.finedge import FinEdgeClient
from finlit.store import LENDER_ALL_FROM

pytestmark = pytest.mark.integration

BEFORE = datetime(2026, 12, 26, 18, 29, tzinfo=timezone.utc)      # 26 Dec 23:59 IST: before the switch
AFTER = datetime(2026, 12, 27, 0, 30, tzinfo=timezone.utc)        # 27 Dec 06:00 IST


async def _setup(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY50', 'TCS') ON CONFLICT DO NOTHING")
        ranked = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM ({store.RANKED}) x ORDER BY rn")]
        top, low = "TCS", ranked[-1]
        assert ranked.index(top) < 3 <= ranked.index(low)
        body = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
        cols = [r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'snapshots'")]
        sel = ", ".join(c for c in cols if c not in ("symbol", "body", "generated_at", "id"))

    async def put(sym, b, age=timedelta(hours=1)):
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1", sym)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, $2, now() - $3::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", sym, json.dumps(b), age)
            await conn.execute(f"INSERT INTO snapshots (symbol, body, generated_at, {sel}) SELECT $1, body, now() - $2::interval, {sel} FROM snapshots "  # nosec B608
                               "WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials' ON CONFLICT DO NOTHING", sym, age)

    def report(sector, lender=True, rule=None):
        meta = {**{k: v for k, v in body["meta"].items() if k != "lenderRule"}, "lenderOp": snapshot.LENDER_OP, **({"lenderRule": rule} if rule else {})}
        return dict(body, iqInputs={**body["iqInputs"], "lender": lender}, meta=meta, profile={**(body.get("profile") or {}), "sector": sector})
    return top, low, put, report


async def _cleanup(store, top, low):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", [top, low])
        await conn.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[]) AND source = 'test'", [top, low])
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY50' AND symbol = 'TCS'")


NBFC = "Non Banking Financial Company (NBFC)"


async def test_an_sbicard_like_flagged_nbfc_in_the_top_set_is_rebuilt_once_before_and_after_the_switch(store):  # noqa: F811
    top, low, put, report = await _setup(store)
    try:
        await put(top, report(NBFC))                                               # flagged, built before lenderRule 2, fresh (1 hour)
        for now in (BEFORE, AFTER):
            pending = await store.pending_symbols(limit=3, now=now)
            assert top in pending and pending.index(top) == 0, now                  # a code-driven rebuild: first, whatever its age
        assert (await store.lender_rebuilds_pending(limit=3, now=BEFORE))["top"] == 1
        await put(top, report(NBFC, rule=snapshot.LENDER_RULE))                    # rebuilt: stamped lenderRule 2
        assert top not in await store.pending_symbols(limit=3, now=AFTER)          # never asked again
    finally:
        await _cleanup(store, top, low)


async def test_a_vijifin_like_flagged_nbfc_outside_the_top_set_waits_for_27_dec_unless_members_use_it(store, monkeypatch):  # noqa: F811
    top, low, put, report = await _setup(store)
    try:
        await put(low, report(NBFC))
        assert low not in await store.pending_symbols(limit=3, now=BEFORE)         # before the switch: the top set and what members use only
        assert await store.lender_rebuilds_pending(limit=3, now=BEFORE) == {"top": 0, "outside": 0}
        pending = await store.pending_symbols(limit=3, now=AFTER)                  # from 27 Dec: every one, after the whole top set
        assert low in pending
        assert await store.lender_rebuilds_pending(limit=3, now=AFTER) == {"top": 0, "outside": 1}

        async def viewed():
            return [low]
        monkeypatch.setattr(store, "viewed_symbols", viewed)                        # someone opened it: rebuilt before 27 Dec too
        assert low in await store.pending_symbols(limit=3, now=BEFORE)
    finally:
        await _cleanup(store, top, low)


async def test_never_a_bank_never_a_sector_that_is_not_a_lender_kind_and_the_unflagged_rule_is_unchanged(store):  # noqa: F811
    top, low, put, report = await _setup(store)
    try:
        await put(top, report("Refineries & Marketing"))                           # flagged by the interest test, but not a lender kind
        assert top not in await store.pending_symbols(limit=3, now=AFTER)
        await put(top, report(NBFC))
        async with store.pool.acquire() as conn:
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1)
                                  ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry""", top)
        assert top not in await store.pending_symbols(limit=3, now=AFTER)          # a bank: its operating profit was always after interest
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1 AND source = 'test'", top)
        await put(low, report("Financial Institution", lender=False))              # IRFC-like (not flagged): #2288's rule, outside the top set, at once
        assert low in await store.pending_symbols(limit=3, now=BEFORE)
    finally:
        await _cleanup(store, top, low)


def test_the_switch_is_27_dec_whatever_finedges_end():
    # 23 Dec 2026, the coordinator after #2384 moved FinEdge's end to 22 Jan 2027: the switch stays at 27 Dec 00:00 IST ("a wrong operating
    # profit shouldn't wait a month"); it is a date of its own, not FinEdge's end
    assert LENDER_ALL_FROM == datetime(2026, 12, 26, 18, 30, tzinfo=timezone.utc)
    assert BEFORE < LENDER_ALL_FROM <= AFTER
