"""Task #789 follow-up (21 Dec 2026): reports of lenders built before their operating profit was struck after interest (#1845) are rebuilt by the
nightly refresh, NBFCs, financial institutions and housing finance companies only, without a SNAPSHOT_VERSION bump that would rebuild every company.
A3-odd measured live at 04:00 UTC: NBFC 4 of 25, financial institutions 2 of 9, housing finance 0 of 20 were on the new basis."""
import json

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
