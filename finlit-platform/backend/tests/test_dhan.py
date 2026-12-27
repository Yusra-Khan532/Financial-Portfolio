"""Dhan client (finlit/dhan.py). The response shapes follow Dhan's published v2 documentation; no live account was used."""
import json
from datetime import date

import httpx
import pytest

from finlit import dhan
from finlit.config import Settings
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

HEADER = "EXCH_ID,SEGMENT,SECURITY_ID,ISIN,INSTRUMENT,UNDERLYING_SECURITY_ID,UNDERLYING_SYMBOL,SYMBOL_NAME,DISPLAY_NAME,INSTRUMENT_TYPE,SERIES,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE,TICK_SIZE,EXPIRY_FLAG,BRACKET_FLAG,COVER_FLAG,ASM_GSM_FLAG,ASM_GSM_CATEGORY,BUY_SELL_INDICATOR,BUY_CO_MIN_MARGIN_PER,BUY_CO_SL_RANGE_MAX_PERC,BUY_CO_SL_RANGE_MIN_PERC,BUY_BO_MIN_MARGIN_PER,BUY_BO_PROFIT_RANGE_MAX_PERC,BUY_BO_PROFIT_RANGE_MIN_PERC,MTF_LEVERAGE,SM_UPPER_LIMIT,SM_LOWER_LIMIT,SM_FREEZE_QTY"


def row(exch, seg, sid, isin, inst, under, name, series, lot, asm="N", cat="NA", mtf="0"):
    return f"{exch},{seg},{sid},{isin},{inst},,{under},{name},{name.title()},ES,{series},{lot},,,,0.05,NA,N,N,{asm},{cat},A,0,0,0,0,0,0,{mtf},0,0,0"


FILE = "\n".join([
    HEADER,
    row("NSE", "E", "2885", "INE002A01018", "EQUITY", "RELIANCE", "RELIANCE INDUSTRIES LTD", "EQ", "1.0", mtf="4.5"),
    row("NSE", "E", "777", "INE000X01010", "EQUITY", "SMALLCO", "SMALL CO LTD", "SM", "1.0", asm="Y", cat="ASM LT Stage 2"),
    row("BSE", "E", "500325", "INE002A01018", "EQUITY", "RELIANCE", "RELIANCE INDUSTRIES LTD", "A", "1.0"),
    row("BSE", "E", "540084", "NA", "EQUITY", "SPICY", "SPICY ENTERTAINMENT", "X", "1.0"),
    row("NSE", "D", "49081", "NA", "FUTSTK", "RELIANCE", "RELIANCE FUT", "NA", "250.0"),
    row("NSE", "D", "49082", "NA", "OPTSTK", "RELIANCE", "RELIANCE OPT", "NA", "250.0"),
    row("NSE", "E", "", "INE0", "EQUITY", "NOID", "NO ID", "EQ", "1.0"),
])


def test_totp_matches_the_rfc_6238_vector():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"             # ASCII "12345678901234567890"
    assert dhan.totp(secret, at=59, digits=8) == "94287082"
    assert dhan.totp(secret, at=59) == "287082"
    assert dhan.totp(secret.lower().replace("GEZD", "GEZD "), at=1111111109, digits=8) == "07081804"   # spaces and case do not matter


def test_instrument_file_keeps_equities_marks_futures_and_surveillance():
    rows = {(r["exch"], r["security_id"]): r for r in dhan.parse_instruments(FILE.splitlines())}
    assert set(rows) == {("NSE", "2885"), ("NSE", "777"), ("BSE", "500325"), ("BSE", "540084")}   # derivatives and id-less rows are not equities
    ril = rows[("NSE", "2885")]
    assert ril["isin"] == "INE002A01018" and ril["fno"] and ril["lot_size"] == 250 and ril["mtf_leverage"] == 4.5 and ril["asm_gsm"] == "N" and ril["asm_gsm_cat"] is None
    assert rows[("NSE", "777")]["asm_gsm"] == "Y" and rows[("NSE", "777")]["asm_gsm_cat"] == "ASM LT Stage 2" and not rows[("NSE", "777")]["fno"]
    assert rows[("BSE", "500325")]["fno"] is False                 # futures are NSE's: the BSE listing of the same company is not marked
    assert rows[("BSE", "540084")]["isin"] is None and rows[("BSE", "540084")]["mtf_leverage"] is None


def client(handler, **kw):
    s = Settings(dhan_client_id="1000000001", dhan_pin="123456", dhan_totp_secret="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", **kw)
    return dhan.DhanClient(s, http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_token_is_made_once_with_pin_and_code_and_reused():
    calls = []

    def h(req):
        calls.append(req)
        assert req.url.host == "auth.dhan.co" and req.url.path == "/app/generateAccessToken"
        q = dict(req.url.params)
        assert q["dhanClientId"] == "1000000001" and q["pin"] == "123456" and len(q["totp"]) == 6
        return httpx.Response(200, json={"accessToken": "TOK", "expiryTime": "2099-01-01T00:00:00.000"})
    async with client(h) as c:
        assert await c.token() == "TOK" and await c.token() == "TOK"
    assert len(calls) == 1


async def test_a_refused_token_is_renewed_once_then_reported_without_secrets():
    n = {"auth": 0, "api": 0}

    def h(req):
        if req.url.host == "auth.dhan.co":
            n["auth"] += 1
            return httpx.Response(200, json={"accessToken": f"T{n['auth']}", "expiryTime": "2099-01-01T00:00:00.000"})
        n["api"] += 1
        return httpx.Response(401, json={"errorCode": "DH-901"}) if req.headers["access-token"] == "T1" else httpx.Response(200, json={"data": {"NSE_EQ": {"2885": {"last_price": 1420.5}}}})
    async with client(h) as c:
        assert await c.ltp({"NSE_EQ": [2885]}) == {"NSE_EQ": {"2885": 1420.5}}
    assert n == {"auth": 2, "api": 2}

    def bad(req):
        return httpx.Response(200, json={}) if req.url.host == "auth.dhan.co" else httpx.Response(500)
    async with client(bad) as c:
        with pytest.raises(dhan.DhanError) as e:
            await c.token()
    assert "123456" not in str(e.value) and "auth.dhan.co" not in str(e.value)


async def test_pasted_token_mode_and_the_unconfigured_state():
    seen = []

    def h(req):
        seen.append((req.headers["access-token"], req.headers["client-id"]))
        return httpx.Response(200, json={"data": {"NSE_EQ": {"1": {"last_price": 10}, "2": {"last_price": None}}}})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="PASTED"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    assert c.configured and await c.ltp({"NSE_EQ": [1, 2]}) == {"NSE_EQ": {"1": 10.0}}     # a missing price is left out, not zero
    assert seen == [("PASTED", "1000000001")]
    assert not dhan.DhanClient(Settings(dhan_client_id="x")).configured and not dhan.DhanClient(Settings()).configured
    with pytest.raises(dhan.DhanError):
        await c.ltp({"NSE_EQ": list(range(1001))})


async def test_daily_candles_are_read_in_order_and_unequal_arrays_are_refused():
    ts = [1768156800, 1768243200]                                   # 2026-01-12 00:00 IST and the next day
    body = {"open": [1, 2], "high": [2, 3], "low": [0.5, 1.5], "close": [1.5, 2.5], "volume": [100, 200], "timestamp": ts}

    def h(req):
        sent = json.loads(req.content)
        assert sent["securityId"] == "2885" and sent["exchangeSegment"] == "NSE_EQ" and sent["fromDate"] == "2026-01-01" and sent["toDate"] == "2026-01-20"
        return httpx.Response(200, json=body)
    async with client(h, dhan_access_token="") as c:
        c._token = {"token": "T", "exp": 9e12}
        got = await c.daily("2885", "NSE_EQ", date(2026, 1, 1), date(2026, 1, 20))
    assert [g["close"] for g in got] == [1.5, 2.5] and got[0]["day"] < got[1]["day"] and got[1]["volume"] == 200
    body["close"] = [1.5]
    async with client(h) as c:
        c._token = {"token": "T", "exp": 9e12}
        assert await c.daily("2885", "NSE_EQ", date(2026, 1, 1), date(2026, 1, 20)) == []


async def test_instruments_replace_the_table_and_a_short_file_changes_nothing(store):  # noqa: F811
    rows = [{"exch": "NSE", "security_id": str(i), "symbol": f"S{i}", "isin": None, "name": None, "series": "EQ", "asm_gsm": "N", "asm_gsm_cat": None,
             "mtf_leverage": None, "fno": False, "lot_size": None} for i in range(5200)]
    assert await dhan.save_instruments(store, rows) == 5200
    with pytest.raises(dhan.DhanError):
        await dhan.save_instruments(store, rows[:10])
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM dhan_instruments") == 5200


async def test_profile_returns_only_status_fields():
    def h(req):
        assert req.method == "GET" and req.url.path == "/v2/profile"
        return httpx.Response(200, json={"dhanClientId": "1000000001", "tokenValidity": "30/03/2026 15:37", "activeSegment": "Equity", "dataPlan": "Active",
                                          "dataValidity": "2026-12-05 09:37:52.0", "ddpi": "Active"})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="P"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    p = await c.profile()
    assert p["dataPlan"] == "Active" and "dhanClientId" not in p and "ddpi" not in p


# ------------------------------------------------------------------ live quotes

RAW = {"last_price": 1420.5, "net_change": 20.5, "volume": 523000, "ohlc": {"open": 1401, "high": 1425, "low": 1398.2, "close": 1400},
       "upper_circuit_limit": 1540, "lower_circuit_limit": 1260, "last_trade_time": "23/10/2026 15:29:58"}


def test_quote_conversion_reads_change_from_previous_close_and_drops_placeholders():
    q = dhan.to_quote(RAW)
    assert q["price"] == 1420.5 and q["previousClose"] == 1400.0 and q["change"] == 20.5 and q["changePct"] == round(20.5 / 1400 * 100, 2)
    assert (q["open"], q["high"], q["low"], q["volume"]) == (1401, 1425, 1398.2, 523000)
    assert q["upperCircuit"] == 1540 and q["lowerCircuit"] == 1260 and q["asOf"] == "2026-10-23T15:29:58+05:30"
    blank = dhan.to_quote({"last_price": 368.15, "net_change": 0, "volume": 0, "ohlc": {"open": 0, "high": 0, "low": 0, "close": 368.15},
                           "last_trade_time": "01/01/1980 00:00:00"})
    assert blank["price"] == 368.15 and blank["open"] is None and blank["volume"] is None and blank["asOf"] is None   # no trade yet: no zeros
    assert dhan.to_quote({"last_price": 0}) == {} and dhan.to_quote({}) == {}
    assert blank["changePct"] is None and blank["change"] is None                 # no move and no previous close: unknown, never 0.00%


def test_a_zero_net_change_is_worked_out_from_the_previous_close():
    # 6 Nov 2026: Dhan sent net_change 0 for shares and indices that moved; ohlc.close is the previous session's close.
    q = dhan.to_quote({**RAW, "net_change": 0})
    assert q["previousClose"] == 1400.0 and q["change"] == 20.5 and q["changePct"] == round(20.5 / 1400 * 100, 2)
    q = dhan.to_quote({**RAW, "net_change": None, "last_price": 1386.0})
    assert q["change"] == -14.0 and q["changePct"] == round(-14 / 1400 * 100, 2)
    q = dhan.to_quote({**RAW, "net_change": 0, "ohlc": {**RAW["ohlc"], "close": 0}})
    assert q["changePct"] is None and q["previousClose"] is None                   # nothing to compare with: a dash, not 0.00%


def test_plausibility_guard():
    assert dhan.plausible({"price": 1420.5, "previousClose": 1400}, {"price": 1395})
    assert not dhan.plausible({"price": 50, "previousClose": 49}, {"price": 1395})        # another company's price: refused
    assert dhan.plausible({"price": 10}, {})                                                 # nothing held yet: nothing to compare


class FakeDhan:
    configured = True

    def __init__(self, data=None, fail=False):
        self.data, self.fail, self.asked = data or {}, fail, []

    async def quotes(self, ids):
        self.asked.append(list(ids))
        if self.fail:
            raise dhan.DhanError("/marketfeed/quote: HTTP 503")
        return self.data


async def test_refresh_quotes_uses_dhan_first_and_finedge_when_dhan_is_wrong_or_down(ingested):  # noqa: F811
    from finlit import jsonx
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, series) VALUES ($1, $2, $3, $4)",
                               [("NSE", "25510", "RELIANCE", "D1"), ("NSE", "2885", "RELIANCE", "EQ"), ("BSE", "500325", "RELIANCE", "A")])
    assert await dhan.security_map(ingested, ["RELIANCE", "NOPE"]) == {"RELIANCE": ("NSE_EQ", "2885")}   # the share, not the debenture

    async def hold(price, mcap, as_of=None):
        body = jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])
        body["quote"].update(price=price, previousClose=price, marketCapCr=mcap, high52=1410.0)
        if as_of:
            body["quote"]["asOf"] = as_of
        await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": body})

    async def quote():
        return jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])["quote"]

    async with FinEdgeClient(make_settings()) as fe:
        await hold(1400.0, 1_900_000.0)
        fake = FakeDhan({("NSE_EQ", "2885"): RAW})
        assert await worker.refresh_quotes(fe, ingested, dhan_client=fake) == 1
        q = await quote()
        assert fake.asked == [[("NSE_EQ", "2885")]] and q["price"] == 1420.5 and q["upperCircuit"] == 1540
        assert q["marketCapCr"] == round(1_900_000.0 * 1420.5 / 1400.0, 2) and q["high52"] == 1425       # cap follows the price; new 52-week high

        # (for #899 the fallback is written only when its trade time is not older than the held quote's: the held one is set older here)
        await hold(1.0, 1.0, "2026-01-01T09:15:00+05:30")                          # held price far from Dhan's: Dhan refused, FinEdge used
        assert await worker.refresh_quotes(fe, ingested, dhan_client=FakeDhan({("NSE_EQ", "2885"): RAW})) == 1
        assert (await quote())["price"] == 1184.0

        await hold(1.0, 1.0, "2026-01-01T09:15:00+05:30")                          # Dhan down: FinEdge for everyone
        assert await worker.refresh_quotes(fe, ingested, dhan_client=FakeDhan(fail=True)) == 1
        assert (await quote())["price"] == 1184.0


def test_a_fallback_quote_is_written_only_when_its_trade_time_is_not_older():
    from finlit.worker import fallback_not_older
    held = "2026-12-28T11:00:00+05:30"
    assert fallback_not_older("2026-12-28T11:05:00+05:30", held) and fallback_not_older(held, held)
    assert not fallback_not_older("2026-12-26T15:59:00+05:30", held)                    # a frozen 26 Dec price after FinEdge ends
    assert not fallback_not_older(None, held) and not fallback_not_older("", held) and not fallback_not_older("not a time", held)
    assert fallback_not_older("2026-12-28T11:05:00+05:30", None)                        # a held quote with no time gives way


class FallbackQuotes:
    """The fallback behind Dhan (FinEdge today; after 26 Dec the platform or FinLit's frozen copy), faked: one answer for any symbol, or a refusal."""
    def __init__(self, price=None, tradetime=None, refuse=False):
        self.price, self.tradetime, self.refuse, self.asked = price, tradetime, refuse, 0

    async def get(self, path, params=None, **kw):
        from finlit.finedge import FinEdgeError
        self.asked += 1
        if self.refuse:
            raise FinEdgeError(path, 401, "key refused")
        row = {"current_price": self.price, "change": 1.0}
        if self.tradetime:
            row["tradetime"] = self.tradetime
        return {params["symbol"]: row}


async def test_a_closing_price_keeps_a_change_that_fits_it(ingested):  # noqa: F811
    """24 Dec 2026: after the close Dhan sends the day's close as its previous close, so no change. The stored report kept the change of the earlier
    price beside the closing price; now the change is worked out against the same day's previous close, or left out for another day's."""
    from finlit import jsonx, worker
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.execute("INSERT INTO dhan_instruments (exch, security_id, symbol, series) VALUES ('NSE', '2885', 'RELIANCE', 'EQ')")
    closing = {"last_price": 1230.0, "net_change": 0, "ohlc": {"open": 1235.0, "high": 1236.0, "low": 1223.0, "close": 1230.0},
               "last_trade_time": "24/12/2026 15:29:58"}
    for held_at, want in (("2026-12-24T14:03:13+05:30", (-5.0, -0.4, 1235.0)), ("2026-12-23T15:29:58+05:30", (None, None, None))):
        body = jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])
        body["quote"].update(price=1224.6, change=-10.4, changePct=-0.84, previousClose=1235.0, asOf=held_at)
        await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": body})
        assert await worker.refresh_quotes(FallbackQuotes(refuse=True), ingested, dhan_client=FakeDhan({("NSE_EQ", "2885"): closing})) == 1
        q = jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])["quote"]
        assert (q["price"], q["asOf"]) == (1230.0, "2026-12-24T15:29:58+05:30")
        assert (q.get("change"), q.get("changePct"), q.get("previousClose")) == want, held_at


async def test_after_finedge_ends_a_dhan_miss_never_writes_an_older_or_timeless_price(ingested):  # noqa: F811
    """For #899: on a Dhan miss or outlier the job asks the fallback. A fallback answer older than the price held (a frozen copy), or with no trade
    time, or a refusal, leaves the held price and its own time as they were; a newer fallback answer is written."""
    from finlit import jsonx
    from finlit import worker
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.execute("INSERT INTO dhan_instruments (exch, security_id, symbol, series) VALUES ('NSE', '2885', 'RELIANCE', 'EQ')")

    async def hold(price, as_of):
        body = jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])
        body["quote"].update(price=price, previousClose=price, asOf=as_of)
        await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": body})

    async def quote():
        return jsonx.loads((await ingested.get_section("RELIANCE", "consolidated", "summary"))[0])["quote"]

    miss = FakeDhan({})                                                                 # Dhan has no price for it
    held = "2026-12-28T11:00:00+05:30"
    for fb in (FallbackQuotes(1300.0, "2026-12-26T15:59:00Z"),                         # (a) older: the frozen 26 Dec copy
               FallbackQuotes(refuse=True),                                             # (b) the fallback refuses
               FallbackQuotes(1300.0, None)):                                           # (d) no trade time at all
        await hold(1250.0, held)
        assert await worker.refresh_quotes(fb, ingested, dhan_client=miss) == 0 and fb.asked == 1
        q = await quote()
        assert (q["price"], q["asOf"]) == (1250.0, held), fb.__dict__
    fb = FallbackQuotes(1310.0, "2026-12-28T11:05:00Z")                                 # (c) newer: written
    await hold(1250.0, held)
    assert await worker.refresh_quotes(fb, ingested, dhan_client=miss) == 1
    q = await quote()
    assert q["price"] == 1310.0 and q["asOf"] == "2026-12-28T11:05:00+05:30"


async def test_processes_share_one_token_through_redis_and_never_renew_together(store):  # noqa: F811
    made = []

    def h(req):
        made.append(1)
        return httpx.Response(200, json={"accessToken": f"T{len(made)}", "expiryTime": "2099-01-01T00:00:00.000"})
    await store.redis.delete(dhan.TOKEN_KEY, dhan.TOKEN_KEY + ":lock")
    s = Settings(dhan_client_id="1000000001", dhan_pin="123456", dhan_totp_secret="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ")
    a = dhan.DhanClient(s, store.redis, http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    b = dhan.DhanClient(s, store.redis, http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    import asyncio
    ta, tb = await asyncio.gather(a.token(), b.token())
    assert ta == tb == "T1" and len(made) == 1                     # one token for both processes
    assert await a.token(force=True) == "T2" and len(made) == 2     # a refusal renews ...
    assert await b.token(force=True) == "T2" and len(made) == 2     # ... and the other process takes that new one instead of renewing again
    await a.aclose(); await b.aclose()
    await store.redis.delete(dhan.TOKEN_KEY)


async def test_refresh_instruments_reloads_when_the_index_or_option_tables_are_empty(store, monkeypatch):  # noqa: F811
    """A recent run is skipped only when it also left the index and option-lot tables filled (a run from before they existed must reload)."""
    from finlit import worker
    from finlit.mf import record_run
    from test_integration import make_settings
    calls = []

    async def fetch(client=None, indices=None, on_row=None, commodities=None):
        calls.append(1)
        raise dhan.DhanError("stop here")
    monkeypatch.setattr(dhan, "fetch_instruments", fetch)
    await record_run(store, "refresh-instruments", {"status": "ok", "equities": 1})
    assert await worker.main(["refresh-instruments", "--max-age-hours", "20"], settings=make_settings()) == 1 and calls == [1]   # tables empty: it ran
    await record_run(store, "refresh-instruments", {"status": "ok", "equities": 1})      # the failed attempt above recorded itself
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO dhan_indices (exch, security_id, symbol) VALUES ('NSE', '13', 'NIFTY') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO dhan_option_lots (exch, instrument, underlying, underlying_id, expiry, lot_size) VALUES ('NSE', 'OPTIDX', 'NIFTY', '13', '2026-11-09', 65) ON CONFLICT DO NOTHING")
    assert await worker.main(["refresh-instruments", "--max-age-hours", "20"], settings=make_settings()) == 0 and calls == [1]   # filled: skipped
    async with store.pool.acquire() as conn:                     # leave the shared test database as found
        await conn.execute("DELETE FROM dhan_indices")
        await conn.execute("DELETE FROM dhan_option_lots")


async def test_statement_history_boot_commands_run_end_to_end(store):  # noqa: F811
    """Both boot steps are real worker commands that finish: a step that crashes at boot only shows up later as missing data."""
    from finlit import worker
    from test_integration import make_settings
    assert await worker.main(["history-probe", "RELIANCE"], settings=make_settings()) == 0
    assert await worker.main(["refresh-short-history"], settings=make_settings()) in (0, None)


@pytest.mark.asyncio
async def test_a_refused_request_says_what_dhan_said_and_never_a_credential():
    def h(req):
        return httpx.Response(400, json={"errorType": "Input_Exception", "errorCode": "DH-905", "errorMessage": "toDate cannot be in the future"})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="SECRETTOKEN"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    with pytest.raises(dhan.DhanError) as e:
        await c.daily("2885", "NSE_EQ", date(2026, 10, 1), date(2026, 11, 4))
    assert "HTTP 400" in str(e.value) and "DH-905" in str(e.value) and "toDate cannot be in the future" in str(e.value)
    assert "SECRETTOKEN" not in str(e.value)


@pytest.mark.asyncio
async def test_dhan_saying_invalid_token_with_a_400_renews_the_token_once_and_the_call_then_works():
    calls = {"gen": 0, "hist": 0}

    def h(req):
        if "generateAccessToken" in str(req.url):
            calls["gen"] += 1
            return httpx.Response(200, json={"accessToken": f"TOKEN{calls['gen']}", "expiryTime": "2099-01-01T00:00:00"})
        calls["hist"] += 1
        if req.headers["access-token"] == "TOKEN1":
            return httpx.Response(400, json={"errorType": "Invalid_Authentication", "errorCode": "DH-906", "errorMessage": "Invalid Token"})
        return httpx.Response(200, json={"open": [], "high": [], "low": [], "close": [], "volume": [], "timestamp": []})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_pin="123456", dhan_totp_secret="JBSWY3DPEHPK3PXP"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    assert await c.daily("2885", "NSE_EQ", date(2026, 10, 1), date(2026, 11, 4)) == []
    assert calls == {"gen": 2, "hist": 2}


# ------------------------------------------------------------------ what a failure keeps (#899, 27 Dec 2026: /marketfeed 502 since 25 Dec)

async def test_a_gateway_502_names_its_content_type_and_server_and_never_the_token_or_body(monkeypatch):
    async def no_wait(_s):
        return None
    monkeypatch.setattr(dhan.asyncio, "sleep", no_wait)
    calls = []

    def h(req):
        calls.append(req.url.path)
        return httpx.Response(502, headers={"content-type": "text/html; charset=utf-8", "server": "awselb/2.0"}, text="<html>SECRET-PAGE 502 Bad Gateway</html>")
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="TOKEN-XYZ"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    with pytest.raises(dhan.DhanError) as e:
        await c.ltp({"NSE_EQ": [2885]})
    text = str(e.value)
    assert text == "/marketfeed/ltp: HTTP 502 (not Dhan's JSON: text/html, server awselb/2.0)"
    assert len(calls) == 4                                                    # retried three times before giving up, as before
    assert "TOKEN-XYZ" not in text and "SECRET-PAGE" not in text and "1000000001" not in text


async def test_dhan_s_own_json_error_is_still_named_by_its_code(monkeypatch):
    async def no_wait(_s):
        return None
    monkeypatch.setattr(dhan.asyncio, "sleep", no_wait)

    def h(req):
        return httpx.Response(502, json={"errorCode": "DH-908", "errorMessage": "internal server error"})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="P"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    with pytest.raises(dhan.DhanError, match=r"^/marketfeed/quote: HTTP 502 \(DH-908: internal server error\)$"):
        await c.quotes([("NSE_EQ", "2885")])


async def test_a_failed_check_keeps_what_it_proved_before_the_failure(monkeypatch):
    async def no_wait(_s):
        return None
    monkeypatch.setattr(dhan.asyncio, "sleep", no_wait)

    async def instruments():
        return [{"exch": "NSE", "symbol": "RELIANCE", "security_id": "2885"}] + [{"exch": "NSE", "symbol": f"S{i}", "security_id": str(i)} for i in range(5)]
    monkeypatch.setattr(dhan, "fetch_instruments", instruments)

    def h(req):
        if req.url.path == "/v2/profile":
            return httpx.Response(200, json={"tokenValidity": "28/12/2026 06:00", "activeSegment": "Equity", "dataPlan": "Active", "dataValidity": "2027-01-20 10:00:00.0"})
        return httpx.Response(502, headers={"content-type": "text/html"}, text="bad gateway")
    s = Settings(dhan_client_id="1000000001", dhan_access_token="TOKEN-XYZ")
    monkeypatch.setattr(dhan, "DhanClient", lambda settings, redis=None, _C=dhan.DhanClient: _C(settings, redis, http=httpx.AsyncClient(transport=httpx.MockTransport(h))))
    with pytest.raises(dhan.CheckFailed) as e:
        await dhan.check(s)
    assert isinstance(e.value, dhan.DhanError) and e.value.step == "ltp" and str(e.value).startswith("/marketfeed/ltp: HTTP 502")
    assert e.value.partial["token"] == "ok" and e.value.partial["account"]["dataPlan"] == "Active" and e.value.partial["instruments"] == 6
    assert "TOKEN-XYZ" not in json.dumps(e.value.partial) and "TOKEN-XYZ" not in str(e.value)   # the token itself is never kept, only "ok"


async def test_the_failed_dhan_check_run_record_keeps_the_step_and_the_data_plan(store, monkeypatch):  # noqa: F811
    async def check(settings=None, redis=None):
        raise dhan.CheckFailed("/marketfeed/ltp: HTTP 502 (not Dhan's JSON: text/html)", "ltp",
                               {"configured": True, "token": "ok", "account": {"dataPlan": "Active", "dataValidity": "2027-01-20 10:00:00.0"}, "instruments": 5200})
    monkeypatch.setattr(dhan, "check", check)
    from finlit import worker
    from finlit.mf import _meta
    assert await worker.main(["dhan-check"], settings=make_settings()) == 1
    async with store.pool.acquire() as conn:
        rec = await _meta(conn, "run:dhan-check")
    assert {k: rec[k] for k in ("status", "error", "step", "token", "data_plan", "data_valid_until", "instruments")} == {
        "status": "failed", "error": "/marketfeed/ltp: HTTP 502 (not Dhan's JSON: text/html)", "step": "ltp", "token": "ok", "data_plan": "Active",
        "data_valid_until": "2027-01-20 10:00:00.0", "instruments": 5200}
