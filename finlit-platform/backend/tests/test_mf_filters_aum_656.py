"""Task #656 (team review, 12 Dec 2026), the fund pages' data status chip: "NAVs of 11 Dec 2026 for all 14,061 schemes · AUM: Nov 2026 month-end".
The filters answer carries the fund size date most live schemes have (and whether it is a month-end figure or AMFI's quarterly average), so the chip
names the AUM month from the data, not a fixed word."""
from datetime import date

import pytest

from finlit import mf
from test_mf import amfi_client, api, loaded, needs_db, store  # noqa: F401  (fixtures)


@needs_db
@pytest.mark.integration
async def test_filters_name_the_aum_date_most_live_schemes_carry(api):  # noqa: F811
    st = api.app.state.store
    async with st.pool.acquire() as c:
        codes = [r["code"] for r in await c.fetch("SELECT code FROM mf_schemes WHERE active ORDER BY code LIMIT 3")]
        old = await c.fetchval("SELECT code FROM mf_schemes WHERE active ORDER BY code DESC LIMIT 1")
        await c.execute("UPDATE mf_schemes SET aum_lakh = 1000, aum_asof = $2, aum_kind = 'm' WHERE code = ANY($1::int[])", codes, date(2026, 11, 30))
        await c.execute("UPDATE mf_schemes SET aum_lakh = 1000, aum_asof = $2, aum_kind = 'q' WHERE code = $1", old, date(2026, 9, 30))
        d = await c.fetchval(f"SELECT {mf.screen_spec.NAV_IN_USE}")
    await mf._bump(st, d)   # a new data version: the cached filters answer is not served again
    f = (await api.get("/api/mf/filters")).json()
    assert f["aumAsOf"] == "2026-11-30" and f["aumKind"] == "m"
