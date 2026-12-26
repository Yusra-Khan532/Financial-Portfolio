"""Task #936: a company's second share (GATECHDVR beside GATECH) has its own NSE instrument and ISIN. The provider gives both the NSE code GATECH, and
prices, ISINs and holdings are matched by that code, so GATECHDVR's page showed GATECH's price (measured live on 26 Dec 2026)."""
import pytest

from finlit import dhan, isin
from finlit.normalize.market import profile
from finlit.store import COMPANY_ISIN_SQL
from test_integration import store  # noqa: F401

SHARE, SECOND = "INE224E01028", "INE224E01036"


def test_the_page_names_the_share_s_own_code():
    said = {"symbol": "GATECHDVR", "nse_code": "GATECH", "name": "GACM Technologies Ltd"}
    assert profile(said, {"symbol": "GATECHDVR", "nse_code": "GATECHDVR"})["nse"] == "GATECHDVR"
    assert profile({"symbol": "OLDCO", "nse_code": "NEWCO"}, {"symbol": "OLDCO", "nse_code": "NEWCO"})["nse"] == "NEWCO"       # a renamed company: as before
    assert profile({"nse_code": "TCS"}, {"symbol": "TCS", "nse_code": "TCS"})["nse"] == "TCS" and profile({"nse_code": "TCS"})["nse"] == "TCS"


@pytest.mark.integration
async def test_each_share_gets_its_own_price_match_and_isin(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ($1, $2, $3, $4, $5)", [
            ("NSE", "17888", "GATECH", SHARE, "EQ"), ("NSE", "17", "GATECHDVR", SECOND, "EQ"), ("BSE", "531723", "GATECH", SHARE, "B"),
            ("BSE", "570005", "GATECHDVR", SECOND, "B"), ("NSE", "21", "EVONEW", "INE234A01025", "EQ"), ("NSE", "22", "BONDCO", "INE333C07011", "N1")])
    given = [{"symbol": "GATECH", "name": "GACM Technologies Ltd", "nse_code": "GATECH", "bse_code": "570005"},
             {"symbol": "GATECHDVR", "name": "GACM Technologies Ltd", "nse_code": "GATECH", "bse_code": "570005"},      # as the provider sends it
             {"symbol": "EVOOLD", "name": "Before Ltd", "nse_code": "EVONEW", "bse_code": "500672"},                    # a renamed company's old row
             {"symbol": "BONDCO", "name": "Bond Ltd", "nse_code": "EVONEW", "bse_code": None},                          # only its bond trades: no share of its own
             {"symbol": "599999", "name": "Only On BSE Ltd", "nse_code": None, "bse_code": "599999"}]
    for _ in range(2):                                                                                                  # every night the same
        assert await store.upsert_companies(given) == 5
    async with store.pool.acquire() as conn:
        codes = {r["symbol"]: r["nse_code"] for r in await conn.fetch("SELECT symbol, nse_code FROM companies")}
        assert codes == {"GATECH": "GATECH", "GATECHDVR": "GATECHDVR", "EVOOLD": "EVONEW", "BONDCO": "EVONEW", "599999": None}
        got = {r["symbol"]: r["isin"] for r in await conn.fetch(COMPANY_ISIN_SQL, ["GATECH", "GATECHDVR"])}
        assert got == {"GATECH": SHARE, "GATECHDVR": SECOND}                                                            # what the classification stores
        found = {i: x["symbol"] for i, x in (await isin.resolve(conn, [SHARE, SECOND])).items()}
        assert found == {SHARE: "GATECH", SECOND: "GATECHDVR"}                                                          # a holdings file
    assert await dhan.security_map(store, ["GATECH", "GATECHDVR"]) == {"GATECH": ("NSE_EQ", "17888"), "GATECHDVR": ("NSE_EQ", "17")}   # the live price
