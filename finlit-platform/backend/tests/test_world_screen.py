"""Global Desk Part 7 (docs/WORLD.md, task #588): the world markets screen (world/screen.py, world/screen_feeds.py, world/screen_api.py, table
world_quotes_live, migration 207).

The readers on answers recorded on 7 Dec 2026 (Yahoo Finance's spark list, NSE IX's market watch, status, daily reports and futures bhavcopy, Cboe's
VIX history, CCIL's yields page, Coinbase's 24-hour stats, the World Bank's API); each tile choosing its source, or a dash with the reason; the
GIFT Nifty 15-minute rule; a market shut for the weekend or a holiday; the job end to end against a fake network (each request with FinLit's own
User-Agent); the route and its cache; the register, the job's declaration and the wording of every line FinLit writes. Every clock is fixed."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest

from finlit import wording
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import channel_data, register, screen, screen_api, series, topics
from finlit.world import gauges as G
from finlit.world import screen_feeds as F
from finlit.world.adapters import http as adapters_http
from finlit.world.adapters.http import Http
from finlit.world.register_data import SOURCES
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures" / "world" / "screen"
SEED = {s["id"]: s for s in SOURCES}
NOW = datetime(2026, 12, 7, 6, 15, tzinfo=timezone.utc)      # Monday 11:45 IST: Asia trading, Europe and New York shut, GIFT Nifty in session 1
PRODUCT = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*/\d[A-Za-z0-9._-]*( \(.+\))?$")


def _spark():
    return json.loads((FIX / "yahoo_spark.json").read_text())


def _one(sym):
    return next(r for r in _spark()["spark"]["result"] if r["symbol"] == sym)


# ------------------------------------------------------------------------------------------------ the readers
def test_spark_gives_price_previous_close_state_and_only_finished_sessions():
    q = F.parse_spark(_spark(), NOW)
    assert set(q) == {"^GSPC", "EURUSD=X", "BTC-USD", "ES=F", "^VIX"}
    sp = q["^GSPC"]                      # Friday's close, read on Monday morning before New York opens
    assert sp.price == 7297.07 and sp.prev == 7405.98 and sp.prev_date == date(2026, 12, 3) and sp.state == "closed"
    assert sp.closes[date(2026, 12, 4)] == 7297.07 and sp.extra["tz"] == "America/New_York"
    es = q["ES=F"]                       # the futures trade: Monday's price is not a close yet
    assert es.state == "open" and es.price == 7271.25 and es.prev == 7305.0 and date(2026, 12, 7) not in es.closes
    fx = q["EURUSD=X"]
    assert fx.state == "open" and max(fx.closes) == date(2026, 12, 4)
    assert q["^VIX"].state == "closed" and q["^VIX"].prev == 18.46


def test_a_market_shut_inside_its_hours_reads_closed_and_its_last_day_is_a_close():
    r = _one("^GSPC")
    during = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)          # inside Monday's regular hours (14:30 to 21:00 UTC)
    q = F.parse_spark_one(r, during)                                    # but the last price is Friday's: a holiday, or no trading
    assert q.state == "closed" and q.closes[date(2026, 12, 4)] == 7297.07
    r["response"][0]["meta"]["regularMarketTime"] = int(datetime(2026, 12, 7, 14, 50, tzinfo=timezone.utc).timestamp())
    q = F.parse_spark_one(r, during)                                    # a price ten minutes old: trading, and today is not a close
    assert q.state == "open" and date(2026, 12, 7) not in q.closes and q.prev == 7297.07
    q = F.parse_spark_one(r, datetime(2026, 12, 7, 21, 30, tzinfo=timezone.utc))    # after the close the day's price is its close
    assert q.state == "closed" and q.closes[date(2026, 12, 7)] == 7297.07
    assert F.parse_spark_one({"response": [{"meta": {"regularMarketPrice": None}}]}, NOW) is None
    assert F.parse_spark({"nothing": 1}, NOW) == {}


def test_gift_nifty_market_watch_status_and_settlement():
    q = F.parse_nseix(json.loads((FIX / "nseix_market_watch.json").read_text()), NOW)
    assert q.price == 25881.5 and q.prev == 25886.5 and q.at == datetime(2026, 12, 7, 6, 10, 44, tzinfo=timezone.utc)
    assert q.extra["contract"] == "NIFTY 29-Dec-2026 futures" and q.extra["tz"] == "Asia/Kolkata" and q.extra["change"] == -5.0
    later = F.parse_nseix(json.loads((FIX / "nseix_market_watch.json").read_text()), datetime(2026, 12, 30, 4, 0, tzinfo=timezone.utc))
    assert later.extra["expiry"] == "2027-01-25"                        # the December contract has expired: the next month's
    assert F.parse_nseix({"MBP_data_Market_Watch": []}, NOW) is None
    assert F.parse_nseix_status(json.loads((FIX / "nseix_status.json").read_text()))[0] == "open"
    assert F.parse_nseix_status({"marketstatus": "Market Closed"})[0] == "closed" and F.parse_nseix_status(None)[0] == "unknown"
    links = F.bhavcopy_links(json.loads((FIX / "nseix_daily_reports.json").read_text()))
    assert [d for d, _u in links] == [date(2026, 12, 4), date(2026, 12, 3)]
    assert all(urlparse(u).hostname == "www.nseix.com" for _d, u in links)
    s = F.parse_bhavcopy((FIX / "nseix_bhavcopy_041226.csv").read_text(), date(2026, 12, 4))
    assert s.price == 25835.5 and s.prev == 25770.0 and s.closes == {date(2026, 12, 4): 25835.5}   # Nifty, not Bank Nifty or Nifty IT
    assert F.parse_bhavcopy((FIX / "nseix_bhavcopy_041226.csv").read_text(), date(2029, 1, 1)) is None


def test_cboe_ccil_coinbase_and_world_bank_readers():
    vix = F.parse_cboe((FIX / "cboe_vix.csv").read_text())
    assert vix[date(2026, 12, 4)] == 21.67 and vix[date(2026, 12, 3)] == 18.46 and len(vix) == 30
    d, y, sec = F.parse_ccil((FIX / "ccil_yields.html").read_text())
    assert (d, y, sec) == (date(2026, 12, 4), 7.3319, "6.94% GS 2036")   # the central government bond, never the state bond of 8.05%
    assert F.parse_ccil("<table id='dtTable'><tr><td>x</td></tr></table>") is None
    assert F.parse_coinbase(json.loads((FIX / "coinbase_eth_stats.json").read_text())) == (1489.57, 1389.61)
    assert F.parse_coinbase({"last": "0", "open": "1"}) is None
    wb = F.latest_two(json.loads((FIX / "worldbank_growth.json").read_text())[1])
    assert wb["IND"] == [[2025, 7.5667], [2024, 7.0993]] and set(wb) == {"IND", "CHN", "BRA", "IDN"}


# ------------------------------------------------------------------------------------------------ the catalogue
def test_every_tile_reads_register_rows_named_by_topic_and_links_a_real_driver():
    for t in screen.all_tiles():
        assert t["chain"], t["key"]
        for sid, sym, note in t["chain"]:
            assert sid in SEED and SEED[sid]["status"] == "active", (t["key"], sid)
            assert topics.topic(SEED[sid]["group"])[1], SEED[sid]["group"]
            assert re.fullmatch(r"[a-z0-9_]+", sym) and note.strip()
            if sid == "yahoo-chart":
                assert sym in screen.YAHOO, sym
        assert t["driver"] is None or t["driver"] in channel_data.DRIVER_NOTES, t["key"]
    assert topics.topic("em-economies")[0] == "economy" and SEED["worldbank-wdi"]["part"] == 7
    assert {c for _y, c in screen.YAHOO.values()} <= {"index", "fund", "commodity", "fx", "rate", "stock", "count", "future", "crypto"}
    assert len({y for y, _c in screen.YAHOO.values()}) <= 4 * F.SPARK_MAX            # at most 4 spark calls every 10 minutes
    assert {t["tab"] for t in screen.TILES} == {i for i, *_ in screen.TABS}
    keys = [t["key"] for t in screen.all_tiles()]
    assert len(keys) == len(set(keys))
    # what the brief asks for is all there: indices, US futures, currencies, rates, commodities, crypto, GIFT Nifty and the US VIX
    for k in ("sp500", "esf", "nqf", "usdinr", "dxy_ice", "us2y", "us10y", "in10y", "brent", "gold", "copper", "btc", "eth", "usvix", "giftnifty"):
        assert k in keys, k


def test_every_line_finlit_writes_describes_and_never_advises():
    proxy = screen.gift_block({"value": None, "asOf": None}, [], None, None, NOW)
    gift = screen.gift_block({"value": 25900.0, "asOf": NOW.isoformat(), "asOfKind": "time"}, [], None, (date(2026, 12, 4), 25800.0), NOW)
    adr = screen.adr_block({"date": date(2026, 12, 4), "inputs": {"rupee": {"rate": 90.0}, "adrs": []}}, {}, "Computed by FinLit")
    texts = [screen.DISCLAIMER, screen.EM_LINE, proxy["proxy"]["line"], proxy["proxy"]["label"], gift["vsNifty"]["note"], adr["note"],
             screen.adr_block(None, {}, "x")["why"], *(x for tab in screen.TABS for x in tab[1:]),
             *(i[1] for i in screen.EM_INDICATORS.values()), *screen.JOB_OF.values()]
    for t in screen.all_tiles():
        texts += [t["label"], t["india"], t["group"], *(n for _s, _y, n in t["chain"])]
        assert len(t["india"]) <= 240 and t["india"].endswith("."), t["key"]
    for t in texts:
        assert not wording.problems(t), (wording.problems(t), t)


# ------------------------------------------------------------------------------------------------ choosing the source of a tile
def _reg(**off):
    return {sid: {**s, "enabled": not off.get(sid.replace("-", "_"), False)} for sid, s in SEED.items()}


def _live(sym, sid, price, prev, at, fetched, state="open", extra=None):
    return {(sym, sid): {"price": price, "prev": prev, "prev_date": None, "at": at, "state": state, "extra": extra or {"tz": "UTC"}, "fetched_at": fetched}}


def _days(n, last, step=1.0, end=date(2026, 12, 4)):
    return [(end - timedelta(days=n - 1 - i), last - step * (n - 1 - i)) for i in range(n)]


def test_a_fresh_live_price_serves_first_with_its_moves_and_an_old_one_gives_way_to_the_close():
    t = screen.BY_KEY["brent"]
    daily = {"brent_f": {"yahoo-chart": _days(40, 90.0)}, "brent": {"eia-spot-hist": _days(40, 88.0, end=date(2026, 12, 1))}}
    live = _live("brent_f", "yahoo-chart", 93.0, 90.0, NOW - timedelta(minutes=16), NOW - timedelta(minutes=4))
    out = screen.serve(t, live, daily, _reg(), NOW, {}, env={})
    assert out["value"] == 93.0 and out["source"] == "Yahoo Finance" and out["delay"] == "Delayed 15 min" and out["state"] == "open"
    assert out["class"] == "future" and out["instrument"] == "ICE Brent futures, front month"
    assert out["d1"] == round((93 / 90 - 1) * 100, 2) and out["asOfKind"] == "time"
    # the week: against the close on or before 30 Nov (90 - 4 = 86); the month: on or before 7 Nov (90 - 27 = 63)
    assert out["w1"] == round((93 / 86 - 1) * 100, 2) and out["m1"] == round((93 / 63 - 1) * 100, 2) and out["line"][-1] == ("2026-12-07", 93.0)
    assert out["india"].startswith("India imports") and out["driverUrl"] == "/world/drivers/crude-oil"
    old = _live("brent_f", "yahoo-chart", 93.0, 90.0, NOW - timedelta(hours=2), NOW - timedelta(minutes=45))
    out = screen.serve(t, old, daily, _reg(), NOW, {}, env={})       # the job has not written for 45 minutes: the stored close serves
    assert out["value"] == 90.0 and out["asOf"] == "2026-12-04" and out["asOfKind"] == "day" and out["state"] == "closed"
    out = screen.serve(t, live, daily, _reg(yahoo_chart=True), NOW, {}, env={})     # Yahoo Finance paused: the EIA's spot price
    assert out["value"] == 88.0 and out["source"] == "U.S. EIA" and out["asOf"] == "2026-12-01" and out["class"] == "commodity"


def test_a_tile_without_a_figure_shows_a_dash_and_the_reason_never_a_guess():
    dash = screen.serve(screen.BY_KEY["copper"], {}, {}, _reg(), NOW, {}, env={})
    assert dash["value"] is None and dash["d1"] is None and dash["why"] == "No figure stored yet; the world-screen job reads it every few minutes."
    assert dash["class"] == "future" and dash["instrument"] == "COMEX copper futures, front month" and dash["india"]
    dash = screen.serve(screen.BY_KEY["copper"], {}, {}, _reg(), NOW, {"yahoo-chart": "Yahoo Finance: 4 symbols: answered HTTP 429"}, env={})
    assert dash["why"] == "Yahoo Finance: Yahoo Finance: 4 symbols: answered HTTP 429" or "429" in dash["why"]
    dash = screen.serve(screen.BY_KEY["copper"], {}, {}, _reg(yahoo_chart=True), NOW, {}, env={})
    assert dash["why"] == "FinLit has paused Yahoo Finance chart endpoint for now."
    dash = screen.serve(screen.BY_KEY["us10y"], {}, {}, _reg(), NOW, {}, env={})
    assert dash["why"] == "No figure stored yet; the world-markets job reads it every hour."
    old = {"in10y": {"ccil-yields": [(date(2026, 11, 20), 7.1)]}}
    dash = screen.serve(screen.BY_KEY["in10y"], {}, old, _reg(), NOW, {}, env={})
    assert dash["value"] is None and "20 Nov 2026" in dash["why"] and "more than 10 days old" in dash["why"]
    # the zero-budget spec: "A tile whose sources all fail shows its last value greyed, with its age": held beside the dash, never as the value
    assert dash["last"] == {"value": 7.1, "asOf": "2026-11-20", "source": "CCIL", "unit": "%", "ageDays": 17}
    assert screen.serve(screen.BY_KEY["copper"], {}, {}, _reg(), NOW, {}, env={})["last"] is None        # nothing held: no last value
    assert "last" not in screen.serve(screen.BY_KEY["in10y"], {}, {"in10y": {"ccil-yields": [(date(2026, 12, 4), 7.3)]}}, _reg(), NOW, {}, env={})
    keyed = screen.serve(screen.BY_KEY["dax"], {}, {}, _reg(yahoo_chart=True), NOW, {}, env={})
    assert keyed["why"].startswith("FinLit has paused") or "market-data key" in keyed["why"]
    keyed = screen.serve(screen._t("x", "x", "indices", "x", "pts", (("twelvedata-free", "dax", "daily close"),), "x."), {}, {}, _reg(), NOW, {}, env={})
    assert "market-data key" in keyed["why"] and "TWELVEDATA_API_KEY" not in keyed["why"]


def test_a_yield_moves_in_percentage_points_and_a_monthly_price_by_month_and_year():
    t = screen.BY_KEY["us10y"]
    out = screen.serve(t, {}, {"us10y": {"fed-h15": [(date(2026, 11, 3), 4.9), (date(2026, 12, 2), 5.0), (date(2026, 12, 3), 5.08)]}}, _reg(), NOW, {}, env={})
    assert out["value"] == 5.08 and out["d1"] == 0.08 and out["m1"] == 0.18 and out["source"] == "Federal Reserve (H.15)"
    pk = [(date(2025, m, 1), 1000.0) for m in range(11, 13)] + [(date(2026, m, 1), 1000.0 + 10 * m) for m in range(1, 12)]
    out = screen.serve(screen.BY_KEY["palm_oil"], {}, {"pk_palm_oil": {"worldbank-pinksheet": pk}}, _reg(), NOW, {}, env={})
    assert out["value"] == 1110.0 and out["asOfKind"] == "month" and out["d1Label"] == "1 month" and out["d1"] == round((1110 / 1100 - 1) * 100, 2)
    assert out["y1"] == 11.0 and out["w1"] is None and out["m1"] is None and len(out["line"]) == 13 and out["delay"] == "Monthly average"


def test_crypto_moves_over_24_hours_and_takes_its_history_from_the_daily_closes():
    live = _live("btc", "coinbase-ticker", 48050.97, 43575.48, NOW, NOW)
    out = screen.serve(screen.BY_KEY["btc"], live, {"btc": {"yahoo-chart": _days(40, 45000.0, 100.0, end=date(2026, 12, 6))}}, _reg(), NOW, {}, env={})
    assert out["source"] == "Coinbase" and out["d1Label"] == "24 h" and out["d1"] == round((48050.97 / 43575.48 - 1) * 100, 2)
    assert out["historySource"] == "Yahoo Finance" and out["w1"] is not None and out["delay"] == "Live (24-hour move)"


# ------------------------------------------------------------------------------------------------ GIFT Nifty, the ADRs, the emerging markets
def _gift(age_min, kind="time"):
    at = NOW - timedelta(minutes=age_min)
    return {"key": "giftnifty", "value": 25881.5, "asOf": at.isoformat(timespec="minutes") if kind == "time" else "2026-12-04", "asOfKind": kind,
            "extra": {"status": "Session 1 Normal Market Open"}}


def test_gift_nifty_older_than_15_minutes_shows_the_overnight_india_proxies():
    proxies = [{"key": "inda", "label": "India fund (INDA)", "value": 52.59, "d1": 0.13}]
    gauge = {"id": "overnight_india", "value": 0.42}
    fresh = screen.gift_block(_gift(10), proxies, gauge, (date(2026, 12, 4), 25800.0), NOW)
    assert fresh["stale"] is False and "proxy" not in fresh and fresh["ageMin"] == 10 and fresh["status"].startswith("Session 1")
    assert fresh["vsNifty"]["gap"] == 81.5 and fresh["vsNifty"]["gapPct"] == round((25881.5 / 25800 - 1) * 100, 2)
    old = screen.gift_block(_gift(16), proxies, gauge, None, NOW)
    assert old["stale"] is True and old["proxy"]["label"] == "Overnight India proxies" and old["proxy"]["gauge"] == gauge
    assert old["proxy"]["rows"][0]["key"] == "inda" and "vsNifty" not in old
    assert screen.gift_block(_gift(0, kind="day"), proxies, gauge, None, NOW)["stale"] is True     # a settlement only: the proxies too
    assert screen.gift_block({"value": None}, [], None, None, NOW)["stale"] is True
    far = screen.gift_block(_gift(5), proxies, gauge, (date(2026, 11, 27), 25800.0), NOW)     # the index store has not moved for 10 days
    assert "vsNifty" not in far and far["vsNiftyWhy"] == ("The Nifty 50's close of 4 Dec 2026 is not in FinLit's store yet (the last one held is of 27 Nov 2026), "
                                                          "so no gap is worked out.")
    assert screen.GIFT_STALE_MIN == 15


def test_each_adr_beside_its_nse_close_in_rupees():
    row = {"date": date(2026, 12, 4), "inputs": json.dumps({"date": "2026-12-04", "rupee": {"rate": 90.0}, "adrs": [
        {"adr": "HDB", "nse": "HDFCBANK", "ratio": 3, "adrClose": 30.0, "nseClose": 880.0, "nseDate": "2026-12-04"},
        {"adr": "INFY", "nse": "INFY", "ratio": 1, "adrClose": 12.0, "nseClose": None, "nseDate": None}]})}
    out = screen.adr_block(row, {"adr_hdb": {"label": "HDFC Bank ADR"}}, "Computed by FinLit")
    hdb, infy = out["rows"]
    # 30 x 90 / 3 = 900 rupees a share against 880: +2.27%
    assert hdb["rupees"] == 900.0 and hdb["premium"] == 2.27 and hdb["label"] == "HDFC Bank ADR" and out["rupee"] == 90.0
    assert infy["rupees"] == 1080.0 and infy["premium"] is None                     # no NSE close: no premium, never a guess
    assert screen.adr_block(None, {}, "c")["rows"] == []
    old = screen.adr_block(row, {}, "c", stale="The newest figure is from 4 Dec 2026, more than 5 days old; the gauge shows again when newer inputs arrive.")
    assert old["rows"] == [] and old["why"].startswith("The newest figure is from 4 Dec 2026")      # the table never disagrees with the gauge


def test_emerging_markets_keep_the_latest_two_years_and_each_index():
    kept = {"countries": {"IND": {"growth": [[2025, 7.5667], [2024, 7.0993]]}}, "at": "2026-12-07T06:00+00:00"}
    out = screen.em_block(kept, {"em_ind": {"key": "em_ind", "value": 25738.05, "india": "x"}}, _reg())
    ind = out["rows"][0]
    assert ind["iso3"] == "IND" and ind["growth"] == {"year": 2025, "value": 7.5667, "prev": 7.0993, "prevYear": 2024}
    assert ind["index"]["value"] == 25738.05 and "india" not in ind["index"]
    chl = next(r for r in out["rows"] if r["iso3"] == "CHL")
    assert chl["index"] is None and chl["indexWhy"] and "growth" not in chl
    assert len(out["rows"]) == 17 and out["credit"].startswith("Source: World Bank") and out["why"] is None
    assert screen.em_block(None, {}, _reg())["why"].startswith("The World Bank figures are read once a week")


# ------------------------------------------------------------------------------------------------ the job, against a fake network
def _network(calls, broken=(), yahoo_429=False):
    spark, mw, st = (FIX / "yahoo_spark.json").read_text(), (FIX / "nseix_market_watch.json").read_text(), (FIX / "nseix_status.json").read_text()
    dr, bhav = (FIX / "nseix_daily_reports.json").read_text(), (FIX / "nseix_bhavcopy_041226.csv").read_text()
    wb = (FIX / "worldbank_growth.json").read_text()

    def handle(request: httpx.Request) -> httpx.Response:
        host = urlparse(str(request.url)).hostname
        calls.append((host, request.url.path, request.headers.get("user-agent")))
        if host in broken:
            return httpx.Response(503)
        if host == "query1.finance.yahoo.com":
            return httpx.Response(429) if yahoo_429 else httpx.Response(200, text=spark)
        if host == "query2.finance.yahoo.com":
            return httpx.Response(200, text=spark)
        if host == "www.nseix.com":
            p = request.url.path
            if p.endswith("streamer-market-watch/"):
                return httpx.Response(200, text=mw)
            if p.endswith("derivatives-market-status"):
                return httpx.Response(200, text=st)
            if p.endswith("daily-reports"):
                return httpx.Response(200, text=dr)
            if p.endswith("G_T_Bhavcopy_FO_041226.CSV"):
                return httpx.Response(200, text=bhav)
            return httpx.Response(404)
        if host == "cdn.cboe.com":
            return httpx.Response(200, text=(FIX / "cboe_vix.csv").read_text())
        if host == "www.ccilindia.com":
            return httpx.Response(200, text=(FIX / "ccil_yields.html").read_text())
        if host == "api.exchange.coinbase.com":
            name = "btc" if "BTC" in request.url.path else "eth"
            return httpx.Response(200, text=(FIX / f"coinbase_{name}_stats.json").read_text())
        if host == "api.worldbank.org":
            return httpx.Response(200, text=wb)
        return httpx.Response(404)
    return httpx.MockTransport(handle)


async def _clean(conn):
    await conn.execute("DELETE FROM world_quotes_live")
    await conn.execute("DELETE FROM macro_meta WHERE key = ANY($1::text[])", [screen.META, screen.EM_META])
    await conn.execute("DELETE FROM world_quotes_daily WHERE symbol = ANY($1::text[]) AND source = ANY($2::text[])",
                       ["giftnifty", "usvix", "in10y", "sp500", "esf", "eurusd", "btc"], ["nseix-bhavcopy", "cboe-vix-csv", "ccil-yields", "yahoo-chart"])
    await conn.execute("UPDATE world_sources SET enabled = true WHERE id = ANY($1::text[])", list(screen.FEED_OF.values()))


@pytest.mark.integration
async def test_the_job_stores_live_prices_and_finished_sessions_with_finlits_user_agent(store, monkeypatch):  # noqa: F811
    monkeypatch.delenv("AMFI_RELAY_URL", raising=False)
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await _clean(conn)
    calls: list = []
    async with httpx.AsyncClient(transport=_network(calls)) as c:    # no User-Agent on the client: the job names FinLit itself
        out = await screen.refresh(store, client=c, now=NOW, gap_s=0)
    assert set(out["asked"]) == {"yahoo", "nseix", "bhavcopy", "cboe", "ccil", "coinbase", "worldbank"}
    assert out["status"] == "partial"                    # Yahoo gave 5 of 64 symbols and the 3 Dec bhavcopy was not there: both say so
    assert "no price for" in out["why"]["yahoo"] and "2026-12-03" in out["why"]["bhavcopy"]
    for host, path, ua in calls:
        if host == "www.nseix.com":
            assert ua == series.UA_PLAIN, path                 # NSE IX's firewall drops an address in the User-Agent
        else:
            assert ua == adapters_http.UA, host               # the adapters' FinLit product/version User-Agent, on every other request
    async with store.pool.acquire() as conn:
        live = {(r["symbol"], r["source"]): r for r in await conn.fetch("SELECT * FROM world_quotes_live")}
        daily = {(r["symbol"], r["source"], r["date"]): (r["close"], r["class"]) for r in await conn.fetch(
            "SELECT symbol, source, date, close, class FROM world_quotes_daily WHERE symbol = ANY($1::text[])", ["giftnifty", "usvix", "in10y", "sp500", "esf"])}
        health = await conn.fetchrow("SELECT last_success_at, items_last FROM world_sources WHERE id = 'cboe-vix-csv'")
        em = await conn.fetchval("SELECT body FROM macro_meta WHERE key = $1", screen.EM_META)
    g = live[("giftnifty", "nseix-live")]
    assert g["price"] == 25881.5 and g["state"] == "open" and g["fetched_at"] == NOW
    assert live[("btc", "coinbase-ticker")]["price"] == 48050.97 and live[("btc", "yahoo-chart")]["price"] == 48152.54
    assert live[("esf", "yahoo-chart")]["state"] == "open" and live[("sp500", "yahoo-chart")]["state"] == "closed"
    assert daily[("giftnifty", "nseix-bhavcopy", date(2026, 12, 4))] == (25835.5, "index")     # the store's classes; the tile says future
    assert daily[("sp500", "yahoo-chart", date(2026, 12, 4))] == (7297.07, "index") and ("esf", "yahoo-chart", date(2026, 12, 7)) not in daily
    assert daily[("esf", "yahoo-chart", date(2026, 12, 4))][1] == "index"
    assert daily[("usvix", "cboe-vix-csv", date(2026, 12, 4))] == (21.67, "index") and daily[("in10y", "ccil-yields", date(2026, 12, 4))] == (7.3319, "rate")
    assert health["last_success_at"] == NOW and health["items_last"] == 30
    assert (json.loads(em) if isinstance(em, str) else em)["countries"]["IND"]["growth"][0] == [2025, 7.5667]
    # five minutes later only GIFT Nifty and Coinbase are due (the 3 Dec settlement is asked again within half an hour, not every run)
    calls.clear()
    async with httpx.AsyncClient(transport=_network(calls), headers={"User-Agent": series.UA}) as c:
        again = await screen.refresh(store, client=c, now=NOW + timedelta(minutes=5), gap_s=0)
    assert set(again["asked"]) == {"nseix", "coinbase"} and {h for h, *_ in calls} == {"www.nseix.com", "api.exchange.coinbase.com"}
    async with store.pool.acquire() as conn:
        kept = await conn.fetchval("SELECT body FROM macro_meta WHERE key = $1", screen.META)
        await _clean(conn)
    kept = json.loads(kept) if isinstance(kept, str) else kept
    assert again["status"] == "ok" and "no price for" in kept["why"]["yahoo"]    # the last Yahoo reason stays beside its dashes until Yahoo is asked again


@pytest.mark.integration
async def test_a_paused_source_is_never_asked_and_a_silent_one_leaves_its_reason(store, monkeypatch):  # noqa: F811
    monkeypatch.delenv("AMFI_RELAY_URL", raising=False)
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await conn.execute("UPDATE world_sources SET enabled = false WHERE id = 'coinbase-ticker'")
    calls: list = []
    try:
        async with httpx.AsyncClient(transport=_network(calls, broken=("www.nseix.com",), yahoo_429=True)) as c:
            out = await screen.refresh(store, client=c, now=NOW, gap_s=0)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE world_sources SET enabled = true WHERE id = 'coinbase-ticker'")
    hosts = [h for h, *_ in calls]
    assert "api.exchange.coinbase.com" not in hosts and out["why"]["coinbase"] == "FinLit has paused coinbase-ticker for now."
    assert hosts.count("query2.finance.yahoo.com") >= 1 and out["stored"]["yahoo"] == 5      # Yahoo's 429: its second host answered
    assert out["status"] == "partial" and "HTTP 503" in out["why"]["nseix"]
    async with store.pool.acquire() as conn:
        err = await conn.fetchrow("SELECT last_error_at, last_error FROM world_sources WHERE id = 'nseix-live'")
        await _clean(conn)
    assert err["last_error_at"] == NOW and "503" in err["last_error"]


async def test_world_bank_not_answering_is_asked_once_not_six_times():
    seen = []

    def handle(request):
        seen.append(request.url.path)
        raise httpx.ConnectTimeout("slow")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as c:
        got, failed = await F.world_bank(Http(client=c, gap_s=0), ["IND"], {k: v[0] for k, v in screen.EM_INDICATORS.items()})
    assert got == {} and failed == list(screen.EM_INDICATORS) and len(seen) == 1


# ------------------------------------------------------------------------------------------------ the route
@pytest.mark.integration
async def test_the_public_route_answers_every_tile_or_a_dash_and_why(app, anon, monkeypatch):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    monkeypatch.setattr(screen_api, "_now", lambda: NOW)
    async with st.pool.acquire() as conn:
        await _clean(conn)
        await conn.executemany(screen._LIVE, [
            ("sp500", "yahoo-chart", 7297.07, 7405.98, date(2026, 12, 3), datetime(2026, 12, 4, 21, 45, tzinfo=timezone.utc), "closed", "{}", NOW),
            ("giftnifty", "nseix-live", 25881.5, 25886.5, None, NOW - timedelta(minutes=20), "open", json.dumps({"tz": "Asia/Kolkata"}), NOW)])
        await conn.execute("INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class) VALUES ('in10y', $1, 7.3319, NULL, 'ccil-yields', 'rate') "
                           "ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close", date(2026, 12, 4))
        await conn.execute("INSERT INTO flows_index (code, d, close) VALUES ('NIF50', $1, 25800) ON CONFLICT (code, d) DO NOTHING", date(2026, 12, 4))
        nifty = max((await G.index_closes(conn, NOW.date() - timedelta(days=10))).items())
    await screen_api.forget(st)
    r = await anon.get("/api/world/markets")
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    b = r.json()
    tiles = {t["key"]: t for t in b["tiles"]}
    assert list(tiles) == [t["key"] for t in screen.TILES] and [t["id"] for t in b["tabs"]] == [i for i, *_ in screen.TABS]
    sp = tiles["sp500"]
    assert sp["value"] == 7297.07 and sp["d1"] == -1.47 and sp["source"] == "Yahoo Finance" and sp["state"] == "closed" and sp["india"]
    assert tiles["in10y"]["value"] == 7.3319 and tiles["in10y"]["source"] == "CCIL" and tiles["in10y"]["asOf"] == "2026-12-04"
    for t in b["tiles"]:
        assert t["value"] is not None or t["why"], t["key"]                          # a dash always says why
        assert t["india"] and t["label"]
    gift = b["gift"]
    assert gift["value"] == 25881.5 and gift["stale"] is True and gift["ageMin"] == 20 and gift["proxy"]["label"] == "Overnight India proxies"
    assert gift["vsNifty"]["niftyClose"] == nifty[1] and gift["vsNifty"]["gap"] == round(25881.5 - nifty[1], 2)
    assert [g["id"] for g in b["gauges"]] == [f.id for f in G.FORMULAS] and all("explain" not in g for g in b["gauges"])
    assert len(b["em"]["rows"]) == 17 and b["disclaimer"] == screen.DISCLAIMER and b["summary"]["tiles"] == len(screen.TILES)
    # one cached answer: a second reader gets the same body until the job clears it
    async with st.pool.acquire() as conn:
        await conn.execute("UPDATE world_quotes_live SET price = 1 WHERE symbol = 'sp500'")
    assert (await anon.get("/api/world/markets")).json()["tiles"][0]["value"] == 7297.07
    await screen_api.forget(st)
    assert (await anon.get("/api/world/markets")).json()["tiles"][0]["value"] == 1
    async with st.pool.acquire() as conn:
        await _clean(conn)
        await conn.execute("DELETE FROM world_quotes_daily WHERE symbol = 'in10y' AND source = 'ccil-yields'")
    await screen_api.forget(st)


# ------------------------------------------------------------------------------------------------ the job's declaration and the User-Agent
def test_the_world_screen_job_is_declared():
    job = next(j for j in build_jobs({}) if j.name == "world-screen")
    assert job.args == ("refresh-world-screen", "--max-minutes", "2") and job.interval_min == 5 and job.max_runtime_min == 5
    assert job.weight_mb == 170 and job.sla.kind == "hours" and job.sla.hours == 1 and LIMIT_POLICY["world-screen"].startswith("deadline")   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert "world-screen" in (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()


def test_the_nse_ix_user_agent_is_finlits_name_without_the_address_scheme():
    assert PRODUCT.match(series.UA_PLAIN) and series.UA_PLAIN.startswith("FinLit/") and "://" not in series.UA_PLAIN
    assert series.UA_PLAIN.split("(", 1)[1].split(";")[0] == "finlitventures.com" and "Mozilla" not in series.UA_PLAIN
    assert all(urlparse(u).hostname == "www.nseix.com" for u in (F.NSEIX_WATCH, F.NSEIX_STATUS, F.NSEIX_REPORTS))


# ------------------------------------------------------------------------------------------------ task #660 (W4): the gap is against the last session's close only
def test_the_gift_gap_is_against_the_last_completed_session_only():
    """28 Dec 2026, 21:00 IST: the gap was +161 points from the close of 24 Dec, while the Dashboard had 28 Dec's (Friday 25 Dec was a holiday)."""
    now = datetime(2026, 12, 28, 15, 30, tzinfo=timezone.utc)
    g = {"value": 25441.5, "asOf": now.isoformat(), "asOfKind": "time"}
    assert screen.nifty_session(now) == date(2026, 12, 28)
    assert screen.nifty_session(datetime(2026, 12, 28, 4, 0, tzinfo=timezone.utc)) == date(2026, 12, 24)        # the morning after the holiday weekend
    old = screen.gift_block(g, [], None, (date(2026, 12, 24), 25280.4), now)
    assert "vsNifty" not in old and "28 Dec 2026 is not in FinLit's store yet (the last one held is of 24 Dec 2026)" in old["vsNiftyWhy"]
    assert "close of 28 Dec 2026 is not" in screen.gift_block(g, [], None, None, now)["vsNiftyWhy"]
    good = screen.gift_block(g, [], None, (date(2026, 12, 28), 25390.65), now)
    assert good["vsNifty"]["gap"] == 50.85 and good["vsNifty"]["niftyDate"] == "2026-12-28"
    settled = screen.gift_block({"value": 25447.0, "asOf": "2026-12-25", "asOfKind": "day"}, [], None, (date(2026, 12, 28), 25390.65), now)
    assert "vsNifty" not in settled and settled["vsNiftyWhy"].startswith("GIFT Nifty's price here is the settlement of 25 Dec 2026, older than")


def test_the_session_close_comes_from_the_rows_the_dashboard_shows():
    from finlit.indices import IST, close_of
    d28, eve, morn = date(2026, 12, 28), datetime(2026, 12, 28, 21, 0, tzinfo=IST), datetime(2026, 12, 29, 7, 0, tzinfo=IST)
    row = {"code": "NIF50", "name": "Nifty 50", "exchange": "NSE", "date": "2026-12-24", "close": 25280.4, "points": 10.0, "changePct": 0.1}
    feed = {"items": [row], "key": ["NIF50"]}
    dh = {"t": "2026-12-28T15:52:00+05:30", "q": {"NIF50": {"close": 25390.65, "points": 110.25, "changePct": 0.44, "open": 1, "high": 1, "low": 1, "date": "2026-12-28", "time": "2026-12-28T15:30:00+05:30"}}}
    assert close_of(feed, dh, "NIF50", d28, eve) == 25390.65             # Dhan's final reading, the level the Dashboard shows
    assert close_of(feed, {**dh, "t": "2026-12-28T15:35:00+05:30"}, "NIF50", d28, eve) is None      # read before the closing auction's result (task #960)
    assert close_of(feed, None, "NIF50", d28, eve) is None                # only 24 Dec's is held: no close, never an older one
    assert close_of({"items": [{**row, "date": "2026-12-28", "close": 25390.65}]}, None, "NIF50", d28, morn) == 25390.65
    assert close_of(feed, dh, "NIF50", d28, datetime(2026, 12, 28, 12, 0, tzinfo=IST)) is None and close_of(None, None, "NIF50", d28, eve) is None
