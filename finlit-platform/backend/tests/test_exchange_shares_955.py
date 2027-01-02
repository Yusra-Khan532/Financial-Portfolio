"""Task #955: NSE's ordinary shares that the provider's list lacks come into the company list (finlit/exchange_shares.py), and Jain Irrigation's ordinary
share is built from the company's statements with its own price and count. ISINs are real where a company is named."""
import json
from datetime import date

import pytest

from finlit import dhan, exchange_shares as xs, share_classes, snapshot
from finlit.finedge import FinEdgeError, bundle_requests
from finlit.screener import listing
from finlit.store import mixed_shares
from test_integration import store  # noqa: F401

JAIN, JAIN_DVR, LAXMI, ANJALI, DTIL, TCS = "INE175A01038", "IN9175A01010", "INE801V01019", "INE1L8901028", "INE341R01014", "INE467B01029"


def _i(exch, sid, sym, isin, series="EQ", kind="ES", name=None):
    return {"exch": exch, "security_id": sid, "symbol": sym, "isin": isin, "series": series, "inst_type": kind, "name": name or sym.title()}


LISTS = [_i("NSE", "1", "TCS", TCS), _i("BSE", "532540", "TCS", TCS, "A"), _i("NSE", "2", "JISLJALEQS", JAIN, name="Jain Irrigation Systems"), _i("BSE", "500219", "JISLJALEQS", JAIN, "A"),
         _i("NSE", "3", "JISLDVREQS", JAIN_DVR, name="Jain Irrigation Systems DVR"), _i("BSE", "570004", "JISLDVREQS", JAIN_DVR, "B"), _i("NSE", "4", "LAXMICOT", LAXMI, name="Laxmi Cotspin"), _i("BSE", "202410", "LAXMICOT", LAXMI, "NS"),
         _i("NSE", "5", "ANJALILAB", ANJALI), _i("NSE", "6", "DTIL", DTIL), _i("BSE", "538902", "DTIL", DTIL, "B"),
         # never a company's ordinary share
         _i("NSE", "7", "CAMLIN-RE1", "INE052I20024", "BE", "Other"), _i("NSE", "8", "NIFTYBEES", "INF204KB14I2", "EQ", "ETF"), _i("NSE", "9", "LAXMICOT", "INE801V07016", "N1", "DEB"),
         _i("NSE", "10", "RIGHTS-RE", "INE294B20019", "BE", "ES"), _i("NSE", "11", "BADDIGIT", "INE801V01018", "EQ", "ES"), _i("NSE", "12", "OLAPP", "INE467B01037", "E1", "ES"),
         _i("BSE", "530959", "DIANATEA", "INE012E01035", "XT")]
GIVEN = [{"symbol": "TCS", "name": "Tcs Ltd", "nse_code": "TCS", "bse_code": "532540"}, {"symbol": "DPL", "name": "Dhunseri Tea & Industries Ltd", "nse_code": "DPL", "bse_code": "538902"},
         {"symbol": "JISLDVREQS", "name": "Jain Irrigation Systems Ltd", "nse_code": "JISLJALEQS", "bse_code": "570004"}]


async def _lists(conn, rows=LISTS):
    await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series, inst_type, name) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                           [tuple(r[k] for k in ("exch", "security_id", "symbol", "isin", "series", "inst_type", "name")) for r in rows])


class _Client:
    def __init__(self, rows=GIVEN):
        self.rows = rows

    async def stock_symbols(self):
        if self.rows is None:
            raise FinEdgeError("/stock-symbols", 410, "the plan has ended")
        return self.rows


async def _companies(conn):
    return {r["symbol"]: dict(r) for r in await conn.fetch("SELECT symbol, name, nse_code, bse_code, provider_codes FROM companies")}


def test_sorting_out_is_by_isin_and_by_nse_s_list_of_changes():
    rows = [_i("NSE", "1", "NEWNAME", LAXMI), _i("NSE", "2", "DTIL", DTIL), _i("BSE", "9", "X", LAXMI), _i("NSE", "3", "ANJALILAB", ANJALI), _i("NSE", "4", "ANJALILAB", ANJALI, "BE")]
    got = xs.sort_out(rows, {DTIL: "DPL"}, {"NEWNAME": "OLDNAME"})
    assert [r["symbol"] for r in got["add"]] == ["ANJALILAB"] and got["bse"] == []
    assert [(r["symbol"], r["at"]) for r in got["under"]] == [("DTIL", "DPL"), ("NEWNAME", "OLDNAME")]


@pytest.mark.integration
async def test_the_missing_shares_come_in_once_and_nothing_else(store, caplog):  # noqa: F811
    from finlit.worker import refresh_universe
    caplog.set_level("INFO", "finlit.exchange_shares")
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await refresh_universe(_Client(), store)
        first = await _companies(conn)
        assert set(first) == {"TCS", "DPL", "JISLDVREQS", "JISLJALEQS", "LAXMICOT", "ANJALILAB"}
        jain, dvr = first["JISLJALEQS"], first["JISLDVREQS"]
        assert dvr["name"] == "Jain Irrigation Systems DVR" and xs.page_name("Future Enterprises DVR") == "Future Enterprises DVR"      # two pages, two titles
        assert (jain["name"], jain["nse_code"], jain["bse_code"]) == ("Jain Irrigation Systems Ltd", "JISLJALEQS", "500219")
        assert (dvr["nse_code"], dvr["bse_code"]) == ("JISLDVREQS", "570004") and json.loads(dvr["provider_codes"]) == {"nse": "JISLJALEQS", "bse": "570004"}      # as before this task
        assert json.loads(jain["provider_codes"])["symbol"] == "JISLDVREQS" and first["LAXMICOT"]["name"] == "Laxmi Cotspin Ltd" == xs.page_name("Laxmi Cotspin Limited") == xs.page_name("Laxmi Cotspin ltd.") and first["TCS"]["provider_codes"] is None
        assert first["LAXMICOT"]["bse_code"] is None                                                 # 202410: only permitted to trade on BSE, not listed there
        said = " ".join(r.getMessage() for r in caplog.records)
        assert "3 NSE shares added" in said and "DTIL (here DPL)" in said and "BSE only 1: 530959 DIANATEA" in said
        assert await mixed_shares(store) == {"JISLDVREQS", "JISLJALEQS", "LAXMICOT", "ANJALILAB"}
        assert (await dhan.security_map(store, ["JISLJALEQS", "JISLDVREQS"])) == {"JISLJALEQS": ("NSE_EQ", "2"), "JISLDVREQS": ("NSE_EQ", "3")}
        await refresh_universe(_Client(), store)                                                     # the next night: nothing twice, nothing lost
        assert await _companies(conn) == first
        await refresh_universe(_Client([*GIVEN, {"symbol": "ANJALILAB", "name": "Anjali Labtech Ltd", "nse_code": "ANJALILAB", "bse_code": "545086"}]), store)
        now = (await _companies(conn))["ANJALILAB"]                                                      # the provider has it now: an ordinary row, its quote is used
        assert (now["name"], now["provider_codes"]) == ("Anjali Labtech Ltd", None)


@pytest.mark.integration
async def test_it_works_after_the_provider_has_ended(store):  # noqa: F811
    from finlit.worker import refresh_universe
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await store.upsert_companies(GIVEN)
        with pytest.raises(FinEdgeError):
            await refresh_universe(_Client(None), store)
        assert {"JISLJALEQS", "LAXMICOT", "ANJALILAB"} <= set(await _companies(conn))


@pytest.mark.integration
@pytest.mark.parametrize("later, stays_marked", [
    ({"symbol": "ANJALILAB", "nse_code": "ANJALILAB", "bse_code": "545086"}, False),      # the platform's rule: the NSE symbol ...
    ({"symbol": "545086", "nse_code": None, "bse_code": "545086"}, True),                  # ... else the BSE code
    ({"symbol": "545086", "nse_code": "ANJALILAB", "bse_code": None}, True),
    ({"symbol": "ANJALI", "nse_code": "", "bse_code": "545086"}, True)])
async def test_ours_first_the_platform_s_row_later_is_one_company(store, later, stays_marked):  # noqa: F811
    from finlit.worker import refresh_universe
    async with store.pool.acquire() as conn:
        await _lists(conn, [*LISTS, _i("BSE", "545086", "ANJALILAB", ANJALI, "B")])
        await refresh_universe(_Client(), store)
        before = await _companies(conn)
        assert before["ANJALILAB"]["bse_code"] == "545086"
        for _ in range(2):
            await refresh_universe(_Client([*GIVEN, {**later, "name": "Anjali Labtech Ltd"}]), store)
            now = await _companies(conn)
            assert set(now) == set(before) and (now["ANJALILAB"]["provider_codes"] is not None) == stays_marked
            assert {k: v for k, v in now.items() if k != "ANJALILAB"} == {k: v for k, v in before.items() if k != "ANJALILAB"}
        # by the ISIN alone: BSE's code was not known when the row was made
        await conn.execute("UPDATE companies SET bse_code = NULL, provider_codes = '{\"added\": \"2026-12-28\"}' WHERE symbol = 'ANJALILAB'")
        await refresh_universe(_Client([*GIVEN, {**later, "name": "Anjali Labtech Ltd"}]), store)
        assert set(await _companies(conn)) == set(before)


@pytest.mark.integration
async def test_a_company_in_the_list_before_us_is_never_left_out(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await store.upsert_companies(GIVEN)
        await xs.add_missing(store)
        assert await xs.meet(store, GIVEN) == GIVEN and await xs.meet(store, []) == []          # JISLDVREQS carries JISLJALEQS as its NSE code, and stays


@pytest.mark.integration
async def test_a_renamed_company_and_a_broken_list_add_nothing(store, caplog):  # noqa: F811
    async with store.pool.acquire() as conn:
        await store.upsert_companies([{"symbol": "OLDCO", "name": "Before Ltd", "nse_code": "OLDCO"}])
        await conn.execute("INSERT INTO world_meta (key, value) VALUES ('nse_symbol_changes', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                           json.dumps([{"old": "OLDCO", "new": "NEWCO", "date": "2026-12-28"}]))
        await _lists(conn, [_i("NSE", "1", "NEWCO", LAXMI)])
        assert (await xs.add_missing(store))["under"] == ["NEWCO (here OLDCO)"] and set(await _companies(conn)) == {"OLDCO"}
        await conn.execute("DELETE FROM dhan_instruments")
        many = [f"INE{n:03d}A01" for n in range(xs.CAP + 1)]
        whole = [next(i for d in range(10) for i in [f"{m}01{d}"] if xs.valid(i)) for m in many]
        await _lists(conn, [_i("NSE", str(n), f"NEW{n}", i) for n, i in enumerate(whole)])
        assert (await xs.add_missing(store))["refused"] == xs.CAP + 1 and set(await _companies(conn)) == {"OLDCO"} and "none added" in caplog.text


@pytest.mark.integration
async def test_a_new_company_with_two_share_classes_is_named(store, caplog):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _lists(conn, [*LISTS, _i("NSE", "90", "NEWCLASS", "INE801V01027"), _i("NSE", "91", "PARTLY", "IN9467B01013", "E1")])
        assert await xs.two_classes(conn) == ["LAXMICOT and NEWCLASS"]                              # Jain Irrigation has its row; a partly paid line is no class
        assert (await xs.add_missing(store))["classes"] == ["LAXMICOT and NEWCLASS"] and "LAXMICOT and NEWCLASS" in caplog.text


@pytest.mark.integration
async def test_looking_writes_nothing_and_a_failure_stops_nothing(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await store.upsert_companies(GIVEN)
        before = await _companies(conn)
        async with conn.transaction(readonly=True):
            assert [r["symbol"] for r in (await xs.look(conn))["add"]] == ["ANJALILAB", "JISLJALEQS", "LAXMICOT"]

        async def broken(_c):
            raise RuntimeError("no list")
        monkeypatch.setattr(xs, "look", broken)
        assert (await xs.add_missing(store))["added"] == [] and await _companies(conn) == before


@pytest.mark.integration
async def test_the_price_list_has_the_added_share_with_the_exchange_s_price_and_its_own_count(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(listing, "MIN_QUOTES", 1)

    class Client(_Client):
        async def get(self, path, params=None, **k):
            return {s: {"current_price": 16.5, "change": 1.0, "volume": 10, "market_cap": 31.9, "tradetime": "2026-12-28T15:30:00"} for s in ("TCS", "DPL", "JISLDVREQS")}

    class Quotes:
        configured = True

        async def quotes(self, ids):
            assert ("NSE_EQ", "2") in ids
            return {("NSE_EQ", "2"): {"last_price": 23.94, "net_change": 0.12, "volume": 1717817, "last_trade_time": "28/12/2026 15:29:00", "ohlc": {"open": 23.6}}}
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await listing.refresh_listing(Client(), store, force=True, dhan_client=Quotes())
        got = {r["symbol"]: (r["price"], r["cap"]) for r in await conn.fetch("SELECT symbol, price::float8 AS price, market_cap::float8 AS cap FROM listing_quotes")}
    price, cap = got["JISLJALEQS"]
    assert price == 23.94 and round(cap, 2) == share_classes.own_value("JISLJALEQS", 23.94)
    assert got["LAXMICOT"] == (None, None)                                                            # no quote yet: no price, never another's


# ---------------------------------------------------------------- the report of the share the provider keeps under the DVR
def test_its_statements_are_asked_for_under_the_other_key_and_its_prices_never():
    own, dvr = bundle_requests("JISLJALEQS", "consolidated"), bundle_requests("JISLDVREQS", "consolidated")
    assert own == {k: v for k, v in dvr.items() if k not in xs.SHARE_PARTS} and set(dvr) - set(own) == set(xs.SHARE_PARTS)
    assert "JISLDVREQS" in own["pl_annual"][0] and set(bundle_requests("TCS", "consolidated")) == set(dvr)


def _build(symbol, close, codes, **more):
    return snapshot.build({"symbol": symbol, "statement": "consolidated", "symbol_row": {"symbol": symbol, "name": "Jain Irrigation Systems Ltd", "nse_code": symbol, "bse_code": "500219", "provider_codes": codes},
                           "profile": {"symbol": "JISLDVREQS", "nse_code": "JISLJALEQS", "bse_code": "570004", "name": "Jain Irrigation Systems Ltd", "market_cap": 31.9},
                           "daily_quotes": {"price": [{"quote_date": f"2026-12-{d:02d}", "close_price": close, "volume": 5} for d in (22, 23, 24, 28)]}, **more})


def test_its_report_names_itself_and_takes_its_own_price_and_count():
    s = _build("JISLJALEQS", 23.94, '{"added": "2026-12-28", "symbol": "JISLDVREQS"}')["summary"]
    assert (s["profile"]["symbol"], s["profile"]["nse"], s["profile"]["bse"]) == ("JISLJALEQS", "JISLJALEQS", "500219")
    assert s["quote"]["price"] == 23.94 and s["quote"]["marketCapCr"] == round(23.94 * 71.4609991, 2)      # never the 31.9 of the other share
    assert s["profile"]["marketCapCr"] == s["quote"]["marketCapCr"] and s["profile"]["shareClasses"] is True


def test_its_market_value_is_on_nse_s_count_and_its_multiples_on_all_shares():
    today = date(2026, 12, 29)
    own = share_classes.own_value("JISLJALEQS", 23.94, today)
    assert own == 1710.78 and share_classes.whole_value("JISLJALEQS", 23.94, own, today) == round(23.94 * 73.3904295, 4)
    assert share_classes.own_value("JISLJALEQS", 11.97, today) is None                       # half the price: a bonus or split, the count is read again
    assert share_classes.own_value("JISLJALEQS", 23.94, date(2027, 4, 1)) is None and share_classes.own_value("JISLDVREQS", 16.55, today) is None


class _Platform:
    """A provider that files Jain Irrigation's statements under `at` alone; everything else is not found there."""
    def __init__(self, at, status=404):
        from finlit.config import Settings
        from finlit.finedge import FinEdgeClient
        self.asked = []
        me = self

        class Client(FinEdgeClient):
            async def get(self, path, params=None, *a, **k):
                me.asked.append(path)
                if path.startswith("/financials/") and at and path.endswith("/" + at):
                    return {"financials": [{"period_end": "2026-03-31", "revenue": 1.0}], "stock_symbol": at}
                raise FinEdgeError(path, status, "not here")
        self.client = Client(Settings(finedge_api_key="none"))


async def test_the_statements_are_found_under_whichever_share_the_platform_files_them(monkeypatch):
    monkeypatch.setattr(share_classes, "_ANSWERS", {})
    old = _Platform("JISLDVREQS")                                                                       # today's provider: as expected, nothing is asked twice
    got = await old.client.fetch_bundle("JISLJALEQS")
    assert got["pl_annual"]["stock_symbol"] == "JISLDVREQS" and not [p for p in old.asked if p.endswith("/JISLJALEQS")] and share_classes._ANSWERS == {}
    new = _Platform("JISLJALEQS")                                                                       # the platform files them under the ordinary share
    for share in ("JISLDVREQS", "JISLJALEQS"):
        got = await new.client.fetch_bundle(share)
        assert {got[k]["stock_symbol"] for k in ("pl_annual", "bs_annual", "cf_annual", "pl_quarterly")} == {"JISLJALEQS"} and "pl_annual" not in got["errors"]
    assert share_classes._ANSWERS == {"Jain Irrigation Systems": "JISLJALEQS"} and bundle_requests("JISLDVREQS", "consolidated")["pl_annual"][0].endswith("/JISLJALEQS")
    assert bundle_requests("JISLDVREQS", "consolidated")["daily_quotes"][0].endswith("/JISLDVREQS")          # its prices never move
    got = await old.client.fetch_bundle("JISLDVREQS")                                                   # and back again
    assert got["pl_annual"]["stock_symbol"] == "JISLDVREQS" and share_classes._ANSWERS == {}
    busy = _Platform(None, status=503)                                                                  # no answer is no proof: nothing else is tried
    await busy.client.fetch_bundle("JISLDVREQS")
    assert not [p for p in busy.asked if p.endswith("/JISLJALEQS")]
    nobody = _Platform(None)
    got = await nobody.client.fetch_bundle("TCS")
    assert not [p for p in nobody.asked if "JISL" in p] and share_classes._ANSWERS == {}


@pytest.mark.integration
async def test_a_page_of_a_price_and_a_name_is_not_offered_to_search_engines(store):  # noqa: F811
    from finlit import seo, seofacts, sitemapdays

    class App:
        class state:
            pass
    App.state.store = store
    fact = {"price": 11.5, "metrics": {}}
    async with store.pool.acquire() as conn:
        await _lists(conn)
        await store.upsert_companies(GIVEN)
        await xs.add_missing(store)
        await conn.execute("INSERT INTO scores (symbol, statement, model, price) SELECT s, 'consolidated', 'v1', 11.5 FROM unnest(ARRAY['LAXMICOT', 'JISLJALEQS', 'TCS', 'DPL']) s")
        for sym, f in (("LAXMICOT", fact), ("JISLJALEQS", {**fact, "fundamentalsAsOf": "FY26"}), ("TCS", fact)):      # a price-only report, a whole one, an old company's
            await conn.execute("INSERT INTO seo_facts (symbol, statement, facts, built_at) VALUES ($1, 'consolidated', $2::jsonb, now())", sym, json.dumps(f))

        async def robots(sym):
            name, sector, facts, group = await seofacts.page(App, sym)
            r = seo.render_company("https://finlitventures.com", sym, name, sector, facts, group)
            assert r.status == 200
            return r.robots, r.follow
        assert await robots("LAXMICOT") == ("noindex", True) and await robots("ANJALILAB") == ("noindex", True)
        assert await robots("JISLJALEQS") == ("index", False) and await robots("TCS") == ("index", False)
        assert [s for s, _ in (await sitemapdays.companies(store))[0]] == ["DPL", "JISLJALEQS", "TCS"]                  # DPL: no record at all, today's rule
        await conn.execute("UPDATE seo_facts SET facts = facts || '{\"fundamentalsAsOf\": \"FY26\"}' WHERE symbol = 'LAXMICOT'")
        assert "LAXMICOT" in [s for s, _ in (await sitemapdays.companies(store))[0]]                                     # its first statements bring it in
        await conn.execute(sitemapdays.COMPANY_DATES)
