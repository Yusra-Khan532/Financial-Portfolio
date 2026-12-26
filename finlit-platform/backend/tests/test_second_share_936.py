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


# ---------------------------------------------------------------- migration 347: the copy before the correction
MIGRATION = __import__("pathlib").Path(dhan.__file__).parent / "migrations" / "347_second_share_copy.sql"
SRC = "SELECT to_jsonb(x)::text AS j FROM {t} x WHERE x.symbol = 'GATECHDVR' ORDER BY 1"


async def _stored(conn):
    return {t: [r["j"] for r in await conn.fetch(SRC.format(t=t))] for t in ("daily_candles", "price_daily", "companies")}


@pytest.mark.integration
async def test_the_copy_is_exact_made_once_and_can_be_put_back(store):  # noqa: F811
    text = MIGRATION.read_text()
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM second_share_copy_936") == 0          # a database without the share: nothing to copy
        for sym in ("GATECH", "GATECHDVR"):
            await conn.execute("INSERT INTO companies (symbol, name, nse_code) VALUES ($1, 'GACM Technologies Ltd', 'GATECH')", sym)
            for t in ("daily_candles", "price_daily"):
                more = (", exch", ", 'NSE'") if t == "daily_candles" else ("", "")
                await conn.execute(f"INSERT INTO {t} (symbol, day, open, high, low, close, volume{more[0]}) "
                                   f"SELECT $1, current_date - g, 0.1 * g, NULL, 0.44, 0.44 + 0.01 * g, 1000 + g{more[1]} FROM generate_series(1, 30) g", sym)
        await conn.execute("UPDATE price_daily SET close = 9 WHERE symbol = 'GATECH' AND day = current_date - 1")
        before = await _stored(conn)
        async with conn.transaction():
            await conn.execute(text)
        assert await _stored(conn) == before                                                    # the source is only read
        import json
        check = json.loads(await conn.fetchval("SELECT was FROM second_share_copy_936 WHERE src = 'check'"))
        assert (check["daily_candles"]["rows"], check["daily_candles"]["sameCloseAsGATECH"]) == (30, 30)
        assert (check["price_daily"]["rows"], check["price_daily"]["sameCloseAsGATECH"], check["companies"]["rows"]) == (30, 29, 1)
        # the correction, then the file once more: the first copy stands
        await conn.execute("UPDATE daily_candles SET close = 0.39 WHERE symbol = 'GATECHDVR'")
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'GATECHDVR' AND day < current_date - 10")
        await conn.execute("UPDATE companies SET nse_code = 'GATECHDVR' WHERE symbol = 'GATECHDVR'")
        await conn.execute(text)
        assert await conn.fetchval("SELECT count(*) FROM second_share_copy_936") == 62
        # the way back, word for word from the file
        back = "\n".join(line[5:] for line in text.splitlines() if line.startswith("--   "))
        assert back.startswith("BEGIN;") and back.rstrip().endswith("COMMIT;")
        await conn.execute(back)
        assert await _stored(conn) == before


@pytest.mark.integration
async def test_a_copy_that_differs_stops_the_release_and_keeps_nothing(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO daily_candles (symbol, day, close, exch) SELECT 'GATECHDVR', current_date - g, 0.44, 'NSE' FROM generate_series(1, 5) g")
        await conn.execute("CREATE FUNCTION spoil() RETURNS trigger LANGUAGE plpgsql AS $f$ BEGIN NEW.was := NEW.was || '{\"close\": 1}'; RETURN NEW; END $f$")
        await conn.execute("CREATE TRIGGER spoil BEFORE INSERT ON second_share_copy_936 FOR EACH ROW EXECUTE FUNCTION spoil()")
        with pytest.raises(Exception, match="not the same as its source"):
            async with conn.transaction():
                await conn.execute(MIGRATION.read_text())
        assert await conn.fetchval("SELECT count(*) FROM second_share_copy_936") == 0
