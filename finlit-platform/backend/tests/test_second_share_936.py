"""Task #936: a company's second share (GATECHDVR beside GATECH) has its own NSE instrument and ISIN. The provider gives both the NSE code GATECH, and
prices, ISINs and holdings are matched by that code, so GATECHDVR's page showed GATECH's price (measured live on 26 Dec 2026)."""
import json

import pytest

from finlit import dhan, isin
from finlit.normalize.market import profile
from finlit.store import COMPANY_ISIN_SQL, mixed_shares, own_codes
from test_integration import store  # noqa: F401

SHARE, SECOND = "INE224E01028", "INE224E01036"


def test_the_page_names_the_share_s_own_code():
    said = {"symbol": "GATECHDVR", "nse_code": "GATECH", "name": "GACM Technologies Ltd"}
    assert profile(said, {"symbol": "GATECHDVR", "nse_code": "GATECHDVR"})["nse"] == "GATECHDVR"
    jain = profile({"nse_code": "JISLJALEQS", "bse_code": "500219"}, {"symbol": "JISLDVREQS", "nse_code": "JISLDVREQS", "bse_code": "570004", "provider_codes": "{}"})
    assert (jain["nse"], jain["bse"]) == ("JISLDVREQS", "570004") and profile({"bse_code": "1"}, {"symbol": "TCS", "bse_code": "2"})["bse"] == "1"
    assert profile({"symbol": "OLDCO", "nse_code": "NEWCO"}, {"symbol": "OLDCO", "nse_code": "NEWCO"})["nse"] == "NEWCO"       # a renamed company: as before
    assert profile({"nse_code": "TCS"}, {"symbol": "TCS", "nse_code": "TCS"})["nse"] == "TCS" and profile({"nse_code": "TCS"})["nse"] == "TCS"


# The 17 renames of task #932, as (old symbol, current symbol): the old rows carry the current symbol as their NSE code, or are BSE codes.
RENAMES = [("ABCOTS", "ABCIND"), ("LAL", "MONTEIL"), ("MAHSCOOTER", "BAJAJNIV"), ("NOVARTIND", "EVONILE"), ("ROML", "RAJCC"), ("SHUKRAPHAR", "SHUKRAMED"), ("SURANI", "SINGLON"),
           ("TAJGVK", "KRISHNAGVK"), ("UMIYA-MRO", "MROTEK"), ("VIRAT", "BRAHMVIRAT"), ("506854", "TANFACIND"), ("523586", "INDTONER"), ("530977", "SKCIL"), ("540078", "MITSU"),
           ("543831", "BRIGHTOUTD"), ("543931", "VEEFIN"), ("543971", "BONDADA")]


JAIN, JAIN_DVR = "INE175A01038", "IN9175A01010"
NSE = {"GATECH": {SHARE}, "GATECHDVR": {SECOND}, "JISLJALEQS": {JAIN}, "JISLDVREQS": {JAIN_DVR}, "TCS": {"INE467B01029"},
       **{new: {f"INE{i:03d}A01010"} for i, (_o, new) in enumerate(RENAMES)}}
BSE = {"531723": {SHARE}, "570005": {SECOND}, "500219": {JAIN}, "570004": {JAIN_DVR}, "532540": {"INE467B01029"}, "599999": {"INE999Z01019"}}
LISTED = {next(iter(v)): [k] for k, v in BSE.items()}
GIVEN = [("GATECH", "n", "GATECH", "570005", True), ("GATECHDVR", "n", "GATECH", "570005", True), ("JISLDVREQS", "n", None, "500219", True)]      # as the provider sends them


def test_each_share_gets_its_own_two_codes():
    rows = [*GIVEN, *[(o, "n", new, None, True) for o, new in RENAMES], *[(new, "n", new, None, True) for _o, new in RENAMES],
            ("505890", "n", "KENNAMET", "505890", True), ("599999", "n", None, "599999", True), ("TCS", "n", "TCS", "532540", True), ("TCS", "n", None, "532540", True)]
    assert own_codes(rows, NSE, BSE, LISTED) == {"GATECH": ("GATECH", "531723"), "GATECHDVR": ("GATECHDVR", "570005"), "JISLDVREQS": ("JISLDVREQS", "570004")}


def test_rows_that_are_right_and_lists_with_gaps_change_nothing():
    right = [("GATECH", "n", "GATECH", "531723", True), ("GATECHDVR", "n", "GATECHDVR", "570005", True), ("JISLJALEQS", "n", "JISLJALEQS", "500219", True), ("JISLDVREQS", "n", "JISLDVREQS", "570004", True)]
    assert own_codes(right, NSE, BSE, LISTED) == {}
    assert own_codes(GIVEN, {}, {}, {}) == {} and own_codes(GIVEN, {}, BSE, LISTED) == {}                           # a list is empty or missing
    assert own_codes(GIVEN[:1], NSE, BSE, {}) == {} and own_codes(GIVEN[:1], NSE, BSE, {SHARE: ["531723", "999999"]}) == {}      # BSE lists none, or two, with its ISIN
    assert own_codes(GIVEN, {**NSE, "GATECHDVR": {SHARE}}, {**BSE, "570005": {SHARE}}, LISTED).get("GATECHDVR") is None          # one ISIN under two symbols: one share


@pytest.mark.integration
async def test_an_empty_instrument_list_changes_nothing(store):  # noqa: F811
    await store.upsert_companies([{"symbol": "GATECHDVR", "name": "GACM Technologies Ltd", "nse_code": "GATECH"}])
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT nse_code FROM companies WHERE symbol = 'GATECHDVR'") == "GATECH"


async def _shares(store):
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ($1, $2, $3, $4, $5)", [
            ("NSE", "17888", "GATECH", SHARE, "EQ"), ("NSE", "17", "GATECHDVR", SECOND, "EQ"), ("BSE", "531723", "GATECH", SHARE, "B"), ("BSE", "570005", "GATECHDVR", SECOND, "B"),
            ("NSE", "10397", "JISLJALEQS", JAIN, "EQ"), ("NSE", "25684", "JISLDVREQS", JAIN_DVR, "EQ"), ("BSE", "500219", "JISLJALEQS", JAIN, "A"), ("BSE", "570004", "JISLDVREQS", JAIN_DVR, "B"),
            ("NSE", "11536", "TCS", "INE467B01029", "EQ"), ("BSE", "532540", "TCS", "INE467B01029", "A"), ("NSE", "21", "EVONEW", "INE234A01025", "EQ"), ("NSE", "22", "BONDCO", "INE333C07011", "N1")])
    given = [{"symbol": s, "name": "GACM Technologies Ltd", "nse_code": "GATECH", "bse_code": "570005"} for s in ("GATECH", "GATECHDVR")]
    given += [{"symbol": "JISLDVREQS", "name": "Jain Irrigation Systems Ltd", "nse_code": None, "bse_code": "500219"}, {"symbol": "TCS", "name": "Tcs Ltd", "nse_code": "TCS", "bse_code": "532540"},
              {"symbol": "EVOOLD", "name": "Before Ltd", "nse_code": "EVONEW", "bse_code": "500672"},                    # a renamed company's old row
              {"symbol": "BONDCO", "name": "Bond Ltd", "nse_code": "EVONEW", "bse_code": None},                          # only its bond trades: no share of its own
              {"symbol": "599999", "name": "Only On BSE Ltd", "nse_code": None, "bse_code": "599999"}]
    assert await store.upsert_companies(given) == len(given)
    return given


@pytest.mark.integration
async def test_each_share_gets_its_own_price_match_and_isin(store, caplog):  # noqa: F811
    caplog.set_level("INFO", "finlit.store")
    given = await _shares(store)
    await store.upsert_companies(given)                                                                                 # the same at every run
    assert any("GATECH is a share of its own" in r.getMessage() and "BSE 570005, are not used" in r.getMessage() for r in caplog.records)     # the old values are in the log
    async with store.pool.acquire() as conn:
        codes = {r["symbol"]: (r["nse_code"], r["bse_code"]) for r in await conn.fetch("SELECT symbol, nse_code, bse_code FROM companies")}
        assert codes == {"GATECH": ("GATECH", "531723"), "GATECHDVR": ("GATECHDVR", "570005"), "JISLDVREQS": ("JISLDVREQS", "570004"), "TCS": ("TCS", "532540"),
                         "EVOOLD": ("EVONEW", "500672"), "BONDCO": ("EVONEW", None), "599999": (None, "599999")}
        got = {r["symbol"]: r["isin"] for r in await conn.fetch(COMPANY_ISIN_SQL, ["GATECH", "GATECHDVR", "JISLDVREQS"])}
        assert got == {"GATECH": SHARE, "GATECHDVR": SECOND, "JISLDVREQS": JAIN_DVR}                                    # what the classification stores
        found = {i: x["symbol"] for i, x in (await isin.resolve(conn, [SHARE, SECOND, JAIN_DVR])).items()}
        assert found == {SHARE: "GATECH", SECOND: "GATECHDVR", JAIN_DVR: "JISLDVREQS"}                                  # a holdings file
        assert json.loads(await conn.fetchval("SELECT provider_codes FROM companies WHERE symbol = 'JISLDVREQS'")) == {"nse": None, "bse": "500219"}
    assert await mixed_shares(store) == {"GATECH", "GATECHDVR", "JISLDVREQS"}
    assert await dhan.security_map(store, ["GATECH", "GATECHDVR", "JISLDVREQS"]) == {"GATECH": ("NSE_EQ", "17888"), "GATECHDVR": ("NSE_EQ", "17"), "JISLDVREQS": ("NSE_EQ", "25684")}
    # the provider puts its codes right: nothing is corrected any more, and its quote is used again
    await store.upsert_companies([{**given[0], "bse_code": "531723"}, {**given[1], "nse_code": "GATECHDVR"}])
    assert await mixed_shares(store) == {"JISLDVREQS"}


# ---------------------------------------------------------------- the provider's quote for such a share
class _Provider:
    """Answers with the other share's price, as measured on 27 Dec 2026."""
    asked: list = []

    async def get(self, path, params=None, **k):
        self.asked.append((params or {}).get("symbol"))
        one = {"current_price": 23.80, "change": -0.3, "volume": 39436, "market_cap": 45.9, "tradetime": "2026-12-28T15:30:00"}
        return {s: one for s in ("JISLDVREQS", "TCS")}


class _Dhan:
    configured = True

    def __init__(self, price):
        self.price = price

    async def quotes(self, ids):
        return {("NSE_EQ", "25684"): {"last_price": self.price, "net_change": -0.2, "volume": 4424, "last_trade_time": "28/12/2026 15:29:00", "ohlc": {"open": 16.2}}} if self.price else {}


@pytest.mark.integration
async def test_the_quotes_job_keeps_the_held_price_without_dhan_and_takes_dhans_however_far(store):  # noqa: F811
    from finlit import jsonx, worker
    await _shares(store)
    held = {"price": 23.87, "previousClose": 23.93, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30", "volume": 25502}
    for s in ("JISLDVREQS", "TCS"):
        await store.save_snapshot(s, "consolidated", {"summary": {"meta": {"symbol": s, "generatedAt": "2026-12-24T14:00:00+05:30"}, "profile": {}, "quote": dict(held)}})
    both = [("JISLDVREQS", "consolidated"), ("TCS", "consolidated")]

    async def quote(s):
        return jsonx.loads((await store.get_section(s, "consolidated", "summary"))[0])["quote"]
    provider = _Provider()
    provider.asked = []
    await worker.refresh_quotes(provider, store, both, dhan_client=_Dhan(None))
    assert provider.asked == ["TCS"] and (await quote("TCS"))["price"] == 23.80                  # every other company: as before
    q = await quote("JISLDVREQS")
    assert (q["price"], q["asOf"], q["volume"]) == (23.87, held["asOf"], 25502)                     # the held price, with its own time
    await worker.refresh_quotes(provider, store, both, dhan_client=_Dhan(16.24))                    # 32% below the held price, which was the other share's
    q = await quote("JISLDVREQS")
    assert q["price"] == 16.24 and q["volume"] == 4424 and q["marketCapCr"] == round(46.06 * 16.24 / 23.87, 2)
    assert q["ownShare"] is True and "ownShare" not in await quote("TCS")
    from finlit.screener.listing import own_reports
    got = await own_reports(store, {"JISLDVREQS", "GATECH"})
    assert set(got) == {"JISLDVREQS"} and got["JISLDVREQS"]["quote"]["price"] == 16.24 and got["JISLDVREQS"]["range"] == {}      # GATECH has no stored report here


def test_the_price_list_takes_nothing_from_the_list_for_a_mixed_share():
    from finlit.screener.listing import hold_mixed
    row = lambda s: {"symbol": s, "price": 23.8, "change_pct": -1.0, "market_cap": 47.6, "high52": 42.8, "low52": 22.9, "volume": 39436, "traded_at": "today"}   # noqa: E731
    recs = [row("JISLDVREQS"), row("TCS"), row("GATECH"), row("GATECHDVR")]
    held = {"JISLDVREQS": {"symbol": "JISLDVREQS", "price": 16.2, "change_pct": 0.5, "volume": 10, "traded_at": "before"}, "GATECHDVR": {"price": 0.4}}
    reports = {"JISLDVREQS": {"range": {"high": 22.0, "low": 15.1}, "quote": {"price": 16.24, "marketCapCr": 32.48}}, "GATECHDVR": {"range": {}, "quote": {"price": 0.39, "marketCapCr": None}}}
    assert hold_mixed(recs, held, {"JISLDVREQS", "GATECH", "GATECHDVR"}, reports) == 3
    assert recs[0] == {"symbol": "JISLDVREQS", "price": 16.2, "change_pct": 0.5, "market_cap": 32.4, "high52": 22.0, "low52": 15.1, "volume": 10, "traded_at": "before"}      # 2 crore shares
    assert recs[1] == row("TCS")
    assert recs[2] == {**dict.fromkeys(row("GATECH")), "symbol": "GATECH"}                         # nothing held, no report: no price and no value, never the other share's
    assert recs[3]["price"] == 0.4 and recs[3]["market_cap"] is None                                # the page holds its value back: so does the list


def _report(symbol, held, candles, codes):
    """A build of made-up statements for one share: `candles` (day, close), `held` the quote its stored report has."""
    from finlit import snapshot
    bundle = {"symbol": symbol, "statement": "standalone", "symbol_row": {"symbol": symbol, "name": "Jain Irrigation Systems Ltd", "nse_code": symbol, "bse_code": "570004", "provider_codes": codes},
              "profile": {"symbol": symbol, "name": "Jain Irrigation Systems Ltd"}, "heldQuote": held, "quote": {symbol: {"current_price": 23.8, "high52": 42.81, "low52": 22.93, "tradetime": "2026-12-24T15:30:00"}},
              "daily_quotes": {"price": [{"quote_date": d, "open_price": c, "high_price": c, "low_price": c, "close_price": c, "volume": 100} for d, c in candles]}}
    return snapshot.build(bundle)


def test_a_high_older_than_a_year_leaves_the_range_and_page_screener_and_list_agree():
    """The held quote's range (42.81 from the ordinary share, or an old high of its own) would never have ended: no provider quote replaces it any more."""
    from datetime import date, timedelta
    from finlit.screener.compute import compute
    from finlit.screener.listing import hold_mixed
    end = date(2026, 12, 24)
    days = [end - timedelta(days=k) for k in range(500, -1, -1) if (end - timedelta(days=k)).weekday() < 5]
    closes = [(d.isoformat(), 30.0 if d < end - timedelta(days=366) else 20.0 + (k % 5) * 0.5) for k, d in enumerate(days)]      # 30 was its price until a year ago
    held = {"price": 23.87, "high52": 42.81, "low52": 9.5, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30"}
    built = _report("JISLDVREQS", held, closes, "{}")
    assert built["summary"]["range52"] == {"high": 22.0, "low": 20.0} and not {"high52", "low52"} & {k for k, v in built["summary"]["quote"].items() if v is not None}
    m = compute(built)
    assert (m["high_52w"], m["low_52w"]) == (22.0, 20.0)
    row = {"symbol": "JISLDVREQS", "price": 23.8, "change_pct": 0.1, "market_cap": 47.6, "high52": 42.81, "low52": 22.93, "volume": 1, "traded_at": "today"}
    hold_mixed([row], {}, {"JISLDVREQS"}, {"JISLDVREQS": {"range": built["summary"]["range52"], "quote": built["summary"]["quote"]}})
    assert (row["high52"], row["low52"]) == (22.0, 20.0)
    again = _report("JISLDVREQS", built["summary"]["quote"], closes, "{}")                  # the next night: still its own
    assert again["summary"]["range52"] == {"high": 22.0, "low": 20.0}
    assert _report("TCS", None, closes, None)["summary"]["range52"] == {"high": 42.81, "low": 22.93}      # every other company: the quote's own range, as before


def test_a_report_build_takes_the_candle_not_the_providers_quote():
    from finlit.normalize.market import newest_quote, own_share_quote
    candles = {"t": ["2026-12-23", "2026-12-24"], "c": [16.44, 16.24]}
    held = {"price": 23.87, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30"}
    q, why = newest_quote(*own_share_quote(held, candles), candles)
    assert (q["price"], q["previousClose"], q["asOf"], why) == (16.24, 16.44, "2026-12-24", "candle") and q["marketCapCr"] == round(46.06 * 16.24 / 23.87, 2)
    newer = {**held, "price": 24.1, "asOf": "2026-12-28T10:00:00+05:30"}
    assert newest_quote(*own_share_quote(newer, candles), candles)[0]["price"] == 16.24             # newer, but not known to be its own
    mine = {**newer, "price": 16.5, "ownShare": True}
    assert newest_quote(*own_share_quote(mine, candles), candles)[0]["price"] == 16.5               # today's live price from Dhan for its own symbol
    assert newest_quote(*own_share_quote(held, {}), {})[0]["price"] == 23.87                        # no candle: the page keeps its price
    assert newest_quote(*own_share_quote(None, candles), candles)[0]["price"] == 16.24
    assert newest_quote(*own_share_quote(None, {}), {})[0].get("price") is None


def test_the_step_to_its_own_price_is_no_bonus_and_keeps_the_market_value():
    """23.87 to 16.24 is a fall of 32%: to the rule for bonuses and splits (task #935, capmove) that would hold the market value back, and the provider's
    count that ends such a hold never comes for these shares."""
    from finlit.normalize.market import first_own, newest_quote, own_share_quote
    candles = {"t": ["2026-12-23", "2026-12-24"], "c": [16.44, 16.24]}
    held = {"price": 23.87, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30"}
    right = round(46.06 * 16.24 / 23.87, 2)
    put_aside = {"price": 16.24, "marketCapCr": None, "asOf": "2026-12-26T10:00:00+05:30", "capHold": {"since": "2026-12-26", "cap": 46.06, "shares": round(46.06 / 23.87, 6), "why": "jump"}}
    for h in (held, put_aside):
        q = newest_quote(*own_share_quote(h, candles), candles)[0]
        assert abs(q["marketCapCr"] - right) < 0.02 and not q.get("capHold")
        assert first_own(h)["asOf"] is None and "capHold" not in first_own(h)
    later = {"price": 16.24, "marketCapCr": right, "asOf": "2026-12-24", "ownShare": True, "capHold": {"since": "2026-12-24", "cap": 31, "shares": 2, "why": "action"}}
    assert own_share_quote(later, candles)[1] == later                                              # a hold of its own, on its own price, is kept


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


@pytest.mark.integration
async def test_the_second_copy_is_exact_made_once_and_can_be_put_back(store):  # noqa: F811
    text = (MIGRATION.parent / "349_second_share_codes.sql").read_text()
    async with store.pool.acquire() as conn:
        async def now():
            return [[r["j"] for r in await conn.fetch(f"SELECT to_jsonb(x)::text AS j FROM {t} x WHERE x.symbol = ANY($1) ORDER BY 1", ["JISLDVREQS", "GATECH"])]
                    for t in ("daily_candles", "price_daily", "companies")]
        await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ('JISLDVREQS', 'Jain', NULL, '500219'), ('GATECH', 'Gacm', 'GATECH', '570005')")
        await conn.execute("INSERT INTO daily_candles (symbol, day, close, exch) SELECT 'JISLDVREQS', current_date - g, 23.8 + g, 'BSE' FROM generate_series(1, 20) g")
        await conn.execute("INSERT INTO price_daily (symbol, day, close) SELECT 'JISLDVREQS', current_date - g, 23.8 + g FROM generate_series(1, 20) g")
        before = await now()
        await conn.execute(text)
        assert await now() == before and await conn.fetchval("SELECT count(*) FROM second_share_copy_936") == 43       # 20 + 20 + 2 rows and what was counted
        await conn.execute("UPDATE daily_candles SET close = 16.24 WHERE symbol = 'JISLDVREQS'")
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'JISLDVREQS' AND day < current_date - 5")
        await conn.execute("UPDATE companies SET nse_code = symbol, bse_code = '570004', provider_codes = '{}' WHERE symbol = 'JISLDVREQS'")
        await conn.execute("UPDATE companies SET bse_code = '531723', provider_codes = '{}' WHERE symbol = 'GATECH'")
        await conn.execute(text)
        assert await conn.fetchval("SELECT count(*) FROM second_share_copy_936") == 43                                  # the first copy stands
        await conn.execute("\n".join(line[5:] for line in text.splitlines() if line.startswith("--   ")))
        assert await now() == before


@pytest.mark.integration
async def test_with_task_935_the_step_holds_nothing_back_on_the_page_or_in_the_list(store, monkeypatch):  # noqa: F811
    """Together with the rules for a bonus or split and for the newest share count (#2738): after the first own price, 32% below, the market value of a
    mixed share is there on the page and in the list, on its own count; another company's same step is held back as before."""
    from finlit import jsonx, worker
    from finlit.screener import listing
    await _shares(store)
    held = {"price": 23.87, "previousClose": 23.93, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30", "volume": 25502}
    for s in ("JISLDVREQS", "TCS"):
        await store.save_snapshot(s, "consolidated", {"summary": {"meta": {"symbol": s, "generatedAt": "2026-12-24T14:00:00+05:30"}, "profile": {}, "quote": dict(held), "range52": {"high": 22.0, "low": 15.1}}})
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO listing_quotes (symbol, price, market_cap, high52, traded_at) SELECT s, 23.87, 46.06, 42.81, '2026-12-24T13:55:32+05:30' FROM unnest(ARRAY['JISLDVREQS', 'TCS']) s")

    class Both(_Dhan):
        async def quotes(self, ids):
            one = (await super().quotes(ids))[("NSE_EQ", "25684")]
            return {("NSE_EQ", "25684"): one, ("NSE_EQ", "11536"): {**one, "last_price": 16.4, "net_change": -7.4}}      # from 23.80: 31% down in a day
    await worker.refresh_quotes(_Provider(), store, [("JISLDVREQS", "consolidated"), ("TCS", "consolidated")], dhan_client=Both(16.24))

    async def quote(s):
        return jsonx.loads((await store.get_section(s, "consolidated", "summary"))[0])["quote"]
    mine, other = await quote("JISLDVREQS"), await quote("TCS")
    right = round(46.06 * 16.24 / 23.87, 2)
    assert (mine["price"], mine["marketCapCr"], mine.get("capHold")) == (16.24, right, None)
    assert other["price"] == 16.4 and other["marketCapCr"] is None and other["capHold"]["why"] == "jump"
    monkeypatch.setattr(listing, "MIN_QUOTES", 1)
    monkeypatch.setattr(listing, "MIN_SHARE", 0)

    async def same(client, store):
        return 0
    monkeypatch.setattr(worker, "refresh_universe", same)

    class Old(_Provider):                                                      # the list: the ordinary share's price beside another count
        async def get(self, path, params=None, **k):
            return {s: {"current_price": 23.80, "change": -0.3, "volume": 39436, "market_cap": 1700.0, "high52": 42.81, "low52": 22.9, "tradetime": "2026-12-28T15:30:00"} for s in ("JISLDVREQS", "TCS")}
    for dhan_now in (_Dhan(16.24), _Dhan(None)):                               # and once more on a day Dhan does not answer
        await listing.refresh_listing(Old(), store, force=True, dhan_client=dhan_now)
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT price::float8 AS price, market_cap::float8 AS cap, high52::float8 AS high, low52::float8 AS low, cap_hold FROM listing_quotes WHERE symbol = 'JISLDVREQS'")
            assert (r["price"], round(r["cap"], 2), r["high"], r["low"], r["cap_hold"]) == (16.24, right, 22.0, 15.1, None)
            assert await conn.fetchval("SELECT market_cap::float8 FROM listing_quotes WHERE symbol = 'TCS'") == 1700.0


def test_the_codes_the_provider_sends_since_27_dec_are_put_right_too():
    """JISLDVREQS came with no NSE code and BSE 500219 on 26 Dec, and with NSE JISLJALEQS and BSE 570004 a day later."""
    rows = [("JISLDVREQS", "n", "JISLJALEQS", "570004", True)]
    assert own_codes(rows, NSE, BSE, LISTED) == {"JISLDVREQS": ("JISLDVREQS", "570004")}
    assert own_codes([("JISLDVREQS", "n", "JISLJALEQS", "500219", True)], NSE, BSE, LISTED) == {"JISLDVREQS": ("JISLDVREQS", "570004")}
