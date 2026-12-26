"""Task #936: a company's second share (GATECHDVR beside GATECH) has its own NSE instrument and ISIN. The provider gives both the NSE code GATECH, and
prices, ISINs and holdings are matched by that code, so GATECHDVR's page showed GATECH's price (measured live on 26 Dec 2026)."""
import pytest

from finlit import dhan, isin
from finlit.normalize.market import profile
from finlit.store import COMPANY_ISIN_SQL, own_nse_codes
from test_integration import store  # noqa: F401

SHARE, SECOND = "INE224E01028", "INE224E01036"


def test_the_page_names_the_share_s_own_code():
    said = {"symbol": "GATECHDVR", "nse_code": "GATECH", "name": "GACM Technologies Ltd"}
    assert profile(said, {"symbol": "GATECHDVR", "nse_code": "GATECHDVR"})["nse"] == "GATECHDVR"
    assert profile({"symbol": "OLDCO", "nse_code": "NEWCO"}, {"symbol": "OLDCO", "nse_code": "NEWCO"})["nse"] == "NEWCO"       # a renamed company: as before
    assert profile({"nse_code": "TCS"}, {"symbol": "TCS", "nse_code": "TCS"})["nse"] == "TCS" and profile({"nse_code": "TCS"})["nse"] == "TCS"


# The 17 renames of task #932, as (old symbol, current symbol): the old rows carry the current symbol as their NSE code, or are BSE codes.
RENAMES = [("ABCOTS", "ABCIND"), ("LAL", "MONTEIL"), ("MAHSCOOTER", "BAJAJNIV"), ("NOVARTIND", "EVONILE"), ("ROML", "RAJCC"), ("SHUKRAPHAR", "SHUKRAMED"), ("SURANI", "SINGLON"),
           ("TAJGVK", "KRISHNAGVK"), ("UMIYA-MRO", "MROTEK"), ("VIRAT", "BRAHMVIRAT"), ("506854", "TANFACIND"), ("523586", "INDTONER"), ("530977", "SKCIL"), ("540078", "MITSU"),
           ("543831", "BRIGHTOUTD"), ("543931", "VEEFIN"), ("543971", "BONDADA")]


def test_only_a_share_with_its_own_isin_changes():
    isins = {"GATECH": {SHARE}, "GATECHDVR": {SECOND}, **{new: {f"INE{i:03d}A01010"} for i, (_o, new) in enumerate(RENAMES)}}
    rows = [("GATECH", "n", "GATECH", "531723", True), ("GATECHDVR", "n", "GATECH", "570005", True), *[(o, "n", new, None, True) for o, new in RENAMES],
            *[(new, "n", new, None, True) for _o, new in RENAMES], ("505890", "n", "KENNAMET", "505890", True), ("599999", "n", None, "599999", True)]
    assert own_nse_codes(rows, isins) == {"GATECHDVR": "GATECH"}                       # none of the 17, none of the BSE-only rows
    assert own_nse_codes(rows, {}) == {}                                               # the exchange's list is empty or missing
    for less in ("GATECH", "GATECHDVR"):
        assert own_nse_codes(rows, {k: v for k, v in isins.items() if k != less}) == {}      # one of the two is not in it
    assert own_nse_codes(rows, {**isins, "GATECHDVR": {SHARE}}) == {}                  # one ISIN under two symbols: one share


@pytest.mark.integration
async def test_an_empty_instrument_list_changes_nothing(store):  # noqa: F811
    await store.upsert_companies([{"symbol": "GATECHDVR", "name": "GACM Technologies Ltd", "nse_code": "GATECH"}])
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT nse_code FROM companies WHERE symbol = 'GATECHDVR'") == "GATECH"


@pytest.mark.integration
async def test_each_share_gets_its_own_price_match_and_isin(store, caplog):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ($1, $2, $3, $4, $5)", [
            ("NSE", "17888", "GATECH", SHARE, "EQ"), ("NSE", "17", "GATECHDVR", SECOND, "EQ"), ("BSE", "531723", "GATECH", SHARE, "B"),
            ("BSE", "570005", "GATECHDVR", SECOND, "B"), ("NSE", "21", "EVONEW", "INE234A01025", "EQ"), ("NSE", "22", "BONDCO", "INE333C07011", "N1")])
    given = [{"symbol": "GATECH", "name": "GACM Technologies Ltd", "nse_code": "GATECH", "bse_code": "570005"},
             {"symbol": "GATECHDVR", "name": "GACM Technologies Ltd", "nse_code": "GATECH", "bse_code": "570005"},      # as the provider sends it
             {"symbol": "EVOOLD", "name": "Before Ltd", "nse_code": "EVONEW", "bse_code": "500672"},                    # a renamed company's old row
             {"symbol": "BONDCO", "name": "Bond Ltd", "nse_code": "EVONEW", "bse_code": None},                          # only its bond trades: no share of its own
             {"symbol": "599999", "name": "Only On BSE Ltd", "nse_code": None, "bse_code": "599999"}]
    caplog.set_level("INFO", "finlit.store")
    for _ in range(2):                                                                                                  # every night the same
        assert await store.upsert_companies(given) == 5
    assert any("GATECHDVR" in r.getMessage() and "it, GATECH, is not used" in r.getMessage() for r in caplog.records)            # the old value is in the log
    async with store.pool.acquire() as conn:
        codes = {r["symbol"]: r["nse_code"] for r in await conn.fetch("SELECT symbol, nse_code FROM companies")}
        assert codes == {"GATECH": "GATECH", "GATECHDVR": "GATECHDVR", "EVOOLD": "EVONEW", "BONDCO": "EVONEW", "599999": None}
        got = {r["symbol"]: r["isin"] for r in await conn.fetch(COMPANY_ISIN_SQL, ["GATECH", "GATECHDVR"])}
        assert got == {"GATECH": SHARE, "GATECHDVR": SECOND}                                                            # what the classification stores
        found = {i: x["symbol"] for i, x in (await isin.resolve(conn, [SHARE, SECOND])).items()}
        assert found == {SHARE: "GATECH", SECOND: "GATECHDVR"}                                                          # a holdings file
    assert await dhan.security_map(store, ["GATECH", "GATECHDVR"]) == {"GATECH": ("NSE_EQ", "17888"), "GATECHDVR": ("NSE_EQ", "17")}   # the live price
