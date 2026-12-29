"""Global Desk Part 1 (docs/WORLD.md): the world data store (world/markets.py, table world_quotes_daily, migration 183), the shared official
fetchers (world/series.py, moved from lab/global_cues.py), the market-data feeds (world/quotes.py, moved from global_markets.py), the world-markets
job and its freshness datasets, and the public tracker (/api/global-markets): every row with its source, delay and as-of date, or a dash and the
reason when its data is missing."""
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from finlit import global_markets as gm
from finlit import wording
from finlit.jobs import freshness
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.lab import global_cues as G
from finlit.world import markets as wm
from finlit.world import quotes, register, series
from finlit.world.adapters import us_rates
from finlit.world.register_data import SOURCES
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

SEED = {s["id"]: s for s in SOURCES}
NOW = datetime(2026, 12, 7, 2, 0, tzinfo=timezone.utc)
DAYS = [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)]
NO_KEYS = {"TWELVEDATA_API_KEY": "", "EODHD_API_KEY": ""}
RDAYS = [date.today() - timedelta(days=k) for k in (5, 4, 3)]     # the integration tests: closes a few days old, inside every age limit
LAST = RDAYS[-1]


# ------------------------------------------------------------------------------------------------ the fetchers moved, nothing else changed
def test_the_lab_and_the_adapters_read_the_one_set_of_fetchers():
    for name in ("refresh", "collect", "parse_frb", "parse_treasury", "parse_eia", "parse_nyfed", "parse_csv", "frb_url", "_source_of"):
        assert getattr(G, name) is getattr(series, name), name
    assert G.FRED is series.FRED and G.SERIES is series.SERIES and G.SOURCES_META == series.SOURCES_META == "glob.sources"
    assert us_rates.parse_frb is series.parse_frb and us_rates.parse_treasury is series.parse_treasury
    assert set(series.SERIES.values()) == {"glob." + v[0].lower() for v in series.FRED.values()}       # the macro_points glob.* keys stay
    assert all(series.REGISTER[via] in SEED for via in series.PUBLISHER)                             # every publisher is a register row
    assert series._source_of("us10y", "frb_h15", 2026)["sourceId"] == "fed-h15" and series._source_of("brent", "fred", 2026)["sourceId"] == "fred-csv"


def test_the_market_feeds_parse_as_before():
    assert quotes.parse_twelve({"values": [{"datetime": "2026-12-04", "close": "8100.5"}, {"datetime": "2026-12-03", "close": "8090"}]}) == \
        ({date(2026, 12, 3): 8090.0, date(2026, 12, 4): 8100.5}, None)
    assert quotes.parse_twelve({"status": "error", "message": "plan"})[1] == "Twelve Data did not return this series: plan"
    assert quotes.parse_eodhd([{"date": "2026-12-04", "close": 921.4}, {"date": "2026-12-03", "close": None}]) == ({date(2026, 12, 4): 921.4}, None)
    assert quotes.parse_eodhd({"message": "no"})[1] == "EODHD did not return this series: no"
    assert {s["key"] for s in quotes.MARKET} >= {"sp500", "nasdaq", "dow", "nikkei", "ftse", "dax", "cac", "hangseng", "shanghai", "gold"}
    assert all(sym in wm.ALIASES["ftse"] for sym in quotes.TRACKERS) and wm.class_of("ftse_isf") == "fund" and wm.class_of("gold") == "commodity"


# ------------------------------------------------------------------------------------------------ every public row: a register row, source, delay, as-of
def _all_stored(symbols):
    pts = [(d, 1.0 + i / 10) for i, d in enumerate(DAYS)]
    return {sym: {sid: pts for sid in SEED} for sym in symbols}


def test_every_public_row_maps_to_a_register_row():
    """Every source of every tracker row is a register row, and every row with a figure carries its source, delay and as-of date. The rows shown
    on the live site on 7 Dec 2026 (index levels, gold, the FTSE 100 through its tracker fund) all keep their figures."""
    reg = wm.seed_register()
    for s in gm.SERIES:
        assert s["chain"] and all(sid in SEED for sid, _ in s["chain"]), s["key"]
    stored = _all_stored({sym for s in gm.SERIES for _, sym in s["chain"]})
    out = gm.build({s["key"]: wm.pick(s["chain"], stored, reg, env=NO_KEYS, fred_of=gm.FRED_OF.get(s["key"]), now=NOW) for s in gm.SERIES}, NOW)
    assert all(r["last"] is not None for r in out["rows"]), [r["key"] for r in out["rows"] if r["last"] is None]
    for r in out["rows"]:
        assert r["sourceId"] in SEED and r["source"] and r["delay"] and r["as_of"] == "2026-12-04" and r["why"] is None, r["key"]
        assert r["delay"] in ("End of day", "End of day, published weekly", "Daily reference rate, 13:30 IST", "Delayed 15 min"), r   # crude: futures (task 748, D-03)
    rows = {r["key"]: r for r in out["rows"]}
    # task #660 (M2): the four indices FRED posts a working day late read the closes World markets stores, with FRED behind them
    for k in ("sp500", "nasdaq", "dow", "nikkei"):
        assert rows[k]["source"] == "Yahoo Finance" and dict((s["key"], s["chain"]) for s in gm.SERIES)[k] == (("yahoo-chart", k), ("fred-csv", k))
    assert rows["dax"]["source"] == "Twelve Data" and rows["us10y"]["source"] == "Federal Reserve (H.15)"
    assert out["summary"]["indices"] == 9
    # task #660 (O2): the FTSE 100 is the index level or a dash with its reason, never the price of a fund that tracks it
    ftse = next(s for s in gm.SERIES if s["key"] == "ftse")
    funds = {"ftse_isf": {"eodhd-free": [(d, 900.0 + i) for i, d in enumerate(DAYS)]}}
    none = gm.row(ftse, wm.pick(ftse["chain"], funds, reg, now=NOW), NOW)
    assert none["last"] is None and none["why"] and none["tracker"] is None
    level = gm.row(ftse, wm.pick(ftse["chain"], {**funds, "ftse": {"yahoo-chart": [(d, 10900.0 + i) for i, d in enumerate(DAYS)]}}, reg, now=NOW), NOW)
    assert level["unit"] == "pts" and level["last"] > 10900 and level["tracker"] is None and level["source"] == "Yahoo Finance"


@pytest.mark.parametrize("keys", [NO_KEYS, {"TWELVEDATA_API_KEY": "x", "EODHD_API_KEY": "y"}], ids=["no keys", "keys set"])
def test_the_no_key_dash(keys):
    """A row with nothing stored: with no market-data key on the server it says so; with a key, the last fetch's reason or that nothing is stored
    yet. What is stored keeps showing after a key is removed."""
    reg = wm.seed_register()
    for key in ("ftse", "dax", "hangseng", "gold"):
        s = next(x for x in gm.SERIES if x["key"] == key)
        got = wm.pick(s["chain"], {}, reg, env=keys, now=NOW)
        assert got["points"] == [] and got["source"] is None
        if keys is NO_KEYS:
            who = "Twelve Data" if key == "ftse" else "EODHD or Twelve Data"        # task #660 (O2): the FTSE 100 no longer reads EODHD's fund
            assert got["why"] == f"Not connected yet: this series needs a market-data key on the server ({who})."
        else:
            assert got["why"] == wm.NO_DATA
    dax = next(x for x in gm.SERIES if x["key"] == "dax")
    assert wm.pick(dax["chain"], {}, reg, env=keys, reason="EODHD could not be read (answered HTTP 500); the next run asks again.",
                   now=NOW)["why"].startswith("EODHD could not be read")
    got = wm.pick(dax["chain"], {"dax": {"eodhd-free": [(date(2026, 12, 4), 24000.0)]}}, reg, env=NO_KEYS, now=NOW)
    assert got["points"] == [(date(2026, 12, 4), 24000.0)] and got["why"] is None and got["source"] == "EODHD"
    assert gm.row(dax, wm.pick(dax["chain"], {}, reg, env=NO_KEYS), NOW)["live"] == "/markets"   # a dashed index row links to the Live strip


def test_pick_follows_the_chain_the_console_switch_the_newest_day_and_the_age_limit():
    reg = wm.seed_register()
    h15 = [(date(2026, 12, 2), 4.10), (date(2026, 12, 3), 4.12)]
    tsy = [(date(2026, 12, 3), 4.99), (date(2026, 12, 4), 4.15)]               # the Treasury has a newer day
    rates = gm._chain(gm.RATES, "us10y")
    got = wm.pick(rates, {"us10y": {"fed-h15": h15, "treasury-yield-curve": tsy}}, reg)
    assert got["points"] == [(date(2026, 12, 2), 4.10), (date(2026, 12, 3), 4.12), (date(2026, 12, 4), 4.15)]   # H.15 wins a day both have
    assert got["sourceId"] == "treasury-yield-curve" and got["source"] == "US Treasury" and got["class"] == "rate"
    reg["fed-h15"] = {**reg["fed-h15"], "enabled": False}                    # switched off in Console > World sources
    assert wm.pick(rates, {"us10y": {"fed-h15": h15}}, reg)["why"] == "FinLit has paused Federal Reserve H.15 data download for now."
    fred = wm.pick(gm._chain(gm.CRUDE, "brent"), {"brent": {"fred-csv": h15}}, reg, fred_of="U.S. EIA")
    assert fred["source"] == "FRED (copy of U.S. EIA)" and fred["delay"] == "End of day"
    assert wm.pick((("fed-h10", "dxy"),), {"dxy": {"fed-h10": h15}}, reg)["delay"] == "End of day, published weekly"
    assert wm.pick((("fbil-ref-rate", "usdinr"),), {"usdinr": {"fbil-ref-rate": h15}}, reg)["delay"] == "Daily reference rate, 13:30 IST"
    # the age limit: a daily close 10 days old still shows; 11 days old is a dash with the reason (a weekly release has 21 days, EIA 16)
    old = [(date(2026, 11, 26), 7000.0)]
    sp = (("fred-csv", "sp500"),)
    assert wm.pick(sp, {"sp500": {"fred-csv": old}}, reg, now=datetime(2026, 12, 6, 2, 0, tzinfo=timezone.utc))["why"] is None
    late = wm.pick(sp, {"sp500": {"fred-csv": old}}, reg, now=NOW)
    assert late["points"] == [] and late["why"] == ("The newest close from FRED is from 26 Nov 2026, more than 10 days old; the row shows figures "
                                                     "again when a newer one arrives.")
    assert wm.pick((("fed-h10", "eurusd"),), {"eurusd": {"fed-h10": [(date(2026, 11, 23), 1.09)]}}, reg, now=NOW)["why"] is None
    assert wm.pick((("eia-spot-hist", "brent"),), {"brent": {"eia-spot-hist": [(date(2026, 11, 24), 63.0)]}}, reg, now=NOW)["why"] is None
    # the FTSE 100: the index only (task #660, O2)
    ftse = next(s for s in gm.SERIES if s["key"] == "ftse")["chain"]
    both = {"ftse": {"twelvedata-free": [(date(2026, 12, 3), 9700.0)]}, "ftse_isf": {"eodhd-free": [(date(2026, 12, 4), 921.4)]}}
    got = wm.pick(ftse, both, reg, now=NOW)
    assert got["points"] == [(date(2026, 12, 3), 9700.0)] and got["tracker"] is None


def test_the_words_describe_and_never_advise():
    text = [gm.DISCLAIMER, wm.NO_DATA, wm.no_key(["X"]), wm.paused("X"), wm.stale("X", date(2026, 12, 1), 10), quotes.no_key(["eodhd-free"]),
            *wm.DELAY.values(), *wm.DELAY_OF.values(), *wm.SHORT.values(), *(s["label"] for s in gm.SERIES),
            series.__doc__, wm.__doc__, gm.__doc__, quotes.__doc__]
    for t in text:
        assert not wording.problems(t), (t, wording.problems(t))


# ------------------------------------------------------------------------------------------------ the job and its datasets
def test_the_world_markets_job_is_declared():
    job = next(j for j in build_jobs({}) if j.name == "world-markets")
    assert job.args == ("refresh-world-markets", "--max-minutes", "2") and job.cls == "light" and job.max_runtime_min == 5 and job.weight_mb == 100   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert job.interval_min == 60 and job.sla.kind == "hours" and job.sla.hours == 3
    assert job.owns == ("world_rates", "world_crude", "world_indices") and LIMIT_POLICY["world-markets"].startswith("deadline")
    assert next(j for j in build_jobs({}) if j.name == "global-cues").args == ("refresh-global-cues", "--max-minutes", "2")   # the Lab's job unchanged


def test_freshness_judges_the_store():
    ix, fresh, crude = freshness.judge_world(date(2026, 12, 4), date(2026, 11, 28), datetime(2026, 12, 8, 23, 0, tzinfo=timezone.utc), date(2026, 12, 4))
    assert fresh.key == "world_rates" and fresh.status == "fresh" and fresh.jobs == ["world-markets"]       # Friday's close on Tuesday night
    assert crude.key == "world_crude" and crude.status == "fresh" and ix.key == "world_indices" and ix.status == "fresh"
    late = freshness.judge_world(date(2026, 11, 27), None, datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc))
    assert late[1].status == "stale" and late[2].status == "unknown" and late[0].status == "unknown"
    rep = freshness.evaluate_facts({"world_rates_newest": date(2026, 12, 4)}, datetime(2026, 12, 7, 2, 0, tzinfo=timezone.utc), disk=10.0)
    assert {"world_rates", "world_crude", "world_indices"} <= {d["key"] for d in rep["datasets"]}


# ------------------------------------------------------------------------------------------------ the store, filled and read
def _transport(calls, answers=None):
    """Every host answers 503, except the requests given ((exact host, a part of the path or query) -> body). `calls` gets each request's host."""
    async def h(req: httpx.Request):
        calls.append(req.url.host)
        for (host, part), body in (answers or {}).items():
            if req.url.host == host and (part in req.url.path or part in req.url.query.decode()):
                return httpx.Response(200, text=body) if isinstance(body, str) else httpx.Response(200, json=body)
        return httpx.Response(503)
    return httpx.MockTransport(h)


async def _seed_macro(conn, fetched: datetime, keys=None):
    for key in keys or series.FRED:
        await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ($1, $2, $3) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                               [(series.SERIES[key], d, 4.0 + i / 100) for i, d in enumerate(RDAYS)])
    await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ('usdinr_d', $1, $2) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                           [(d, 90.0 + i / 10) for i, d in enumerate(RDAYS)])
    meta = {k: {"via": "frb_h15" if k in ("us10y", "us2y") else "eia" if k in ("brent", "wti") else "nyfed" if k == "fedfunds" else "frb_h10",
                "fetchedAt": fetched.isoformat()} for k in series.FRED}
    meta["us2y"] = {"via": "fred", "fetchedAt": fetched.isoformat()}  # FRED gave it (its publishers did not answer)
    await conn.execute("INSERT INTO macro_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body",
                       series.SOURCES_META, json.dumps(meta))


async def _clean(conn, redis=None):
    await conn.execute("DELETE FROM world_quotes_daily")
    await conn.execute("DELETE FROM macro_points WHERE series LIKE 'glob.%' OR series = 'usdinr_d'")
    await conn.execute("DELETE FROM macro_meta WHERE key = ANY($1::text[])", [series.SOURCES_META, wm.QUOTES_META])
    if redis is not None:
        for k in await redis.keys("world-quotes:eod:*"):
            await redis.delete(k)


def _fred_csv(sid: str, base: float) -> str:
    return f"observation_date,{sid}\n" + "".join(f"{d.isoformat()},{base + i}\n" for i, d in enumerate(RDAYS))


@pytest.mark.integration
async def test_the_job_fills_the_store_with_every_row_and_the_page_shows_them(app, anon):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        await _clean(conn, st.redis)
        await _seed_macro(conn, now - timedelta(hours=1))
    eod = [{"date": d.isoformat(), "close": 900.0 + i} for i, d in enumerate(RDAYS)]
    fred, eodhd = "fred.stlouisfed.org", "eodhd.com"
    answers = {(fred, "id=SP500"): _fred_csv("SP500", 7400), (fred, "id=NASDAQCOM"): _fred_csv("NASDAQCOM", 24000),
               (fred, "id=DJIA"): _fred_csv("DJIA", 50000), (fred, "id=NIKKEI225"): _fred_csv("NIKKEI225", 59000),
               (fred, "id=DEXINUS"): _fred_csv("DEXINUS", 88),
               **{(eodhd, f"/eod/{code}"): eod for code in ("GDAXI.INDX", "FCHI.INDX", "HSI.INDX", "SSEC.INDX", "XAUUSD.FOREX", "ISF.LSE")}}
    calls: list = []
    async with st.pool.acquire() as conn:                       # what World markets' own job stores (world/screen.py)
        await conn.executemany("INSERT INTO world_quotes_daily (symbol, date, close, source, class, fetched_at) VALUES ('ftse', $1, $2, 'yahoo-chart', 'index', now())",
                               [(d, 10900.0 + i) for i, d in enumerate(RDAYS)])
    async with httpx.AsyncClient(transport=_transport(calls, answers)) as c:
        out = await wm.refresh(st, client=c, now=now, env={"EODHD_API_KEY": "k", "TWELVEDATA_API_KEY": ""})
    assert out["asked"] == [] and set(calls) == {fred, eodhd} and out["status"] == "ok", out   # the official series were fetched an hour ago
    async with st.pool.acquire() as conn:
        rows = {(r["symbol"], r["date"], r["source"]): r for r in await conn.fetch("SELECT * FROM world_quotes_daily")}
    r = rows[("us10y", LAST, "fed-h15")]
    assert r["class"] == "rate" and r["close"] == 4.02 and r["prev"] == 4.01
    assert rows[("sp500", LAST, "fred-csv")]["class"] == "index" and rows[("ftse_isf", LAST, "eodhd-free")]["class"] == "fund"
    assert rows[("gold", LAST, "eodhd-free")]["class"] == "commodity" and ("usdinr", LAST, "fbil-ref-rate") in rows
    # a second run within the hour asks nothing and still says ok
    calls.clear()
    async with httpx.AsyncClient(transport=_transport(calls)) as c:
        assert (await wm.refresh(st, client=c, now=now + timedelta(minutes=10), env={"EODHD_API_KEY": "k"}))["status"] == "ok" and calls == []
    # the public answer, rebuilt from the store at once: every row with its figure, source, delay and as-of date
    b = (await anon.get("/api/global-markets")).json()
    rows = {x["key"]: x for x in b["rows"]}
    assert all(x["last"] is not None and x["source"] and x["delay"] and x["as_of"] == LAST.isoformat() for x in b["rows"]), \
        [(x["key"], x["why"]) for x in b["rows"] if x["last"] is None]
    assert rows["sp500"]["last"] == 7402 and rows["sp500"]["source"] == "FRED" and rows["dax"]["source"] == "EODHD"
    assert rows["ftse"]["unit"] == "pts" and rows["ftse"]["last"] == 10902 and rows["ftse"]["tracker"] is None and rows["gold"]["last"] == 902
    assert rows["usdinr"]["last"] == 90.2 and rows["usdinr"]["source"] == "FBIL" and rows["usdinr"]["delay"] == "Daily reference rate, 13:30 IST"
    assert rows["us2y"]["source"] == "FRED (copy of Federal Reserve (H.15))" and rows["dxy"]["delay"] == "End of day, published weekly"
    async with st.pool.acquire() as conn:
        await _clean(conn, st.redis)
    gm.forget()


@pytest.mark.integration
async def test_the_job_asks_only_for_series_not_fetched_lately_and_a_silent_source_leaves_it_partial(app):  # noqa: F811
    st = app.state.store
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        await _clean(conn, st.redis)
        await _seed_macro(conn, now - timedelta(hours=1))
        meta = json.loads(await conn.fetchval("SELECT body FROM macro_meta WHERE key = $1", series.SOURCES_META))
        meta["brent"]["fetchedAt"] = (now - timedelta(hours=8)).isoformat()   # global-cues fetched it this morning, 8 hours ago
        del meta["us2y"]["fetchedAt"]                                          # stored before Part 1: no fetch time
        await conn.execute("UPDATE macro_meta SET body = $2::jsonb WHERE key = $1", series.SOURCES_META, json.dumps(meta))
    calls: list = []
    async with httpx.AsyncClient(transport=_transport(calls)) as c:
        out = await wm.refresh(st, client=c, now=now, max_minutes=0.2, request_s=1.0, env={})
    assert set(out["asked"]) == {"brent", "us2y"}                              # us2y has no fetch time (stored before Part 1)
    hosts = set(calls)                                                         # each request's parsed host (httpx.URL.host), compared exactly
    assert {"www.eia.gov"} <= hosts <= {"www.eia.gov", "www.federalreserve.gov", "home.treasury.gov", "fred.stlouisfed.org"}   # no key: the market-data feeds are not asked
    assert out["status"] == "partial" and {"brent", "us2y", "sp500"} <= set(out["failed"]) and "brent" in out["stored"]   # what is held keeps serving
    assert out["marketWhy"]["dax"] == "Not connected yet: this series needs a market-data key on the server (EODHD or Twelve Data)."
    assert "dax" not in out["failed"]                                         # a key not set is not a failure of the run
    async with st.pool.acquire() as conn:
        why = await wm.reasons(conn)
        await _clean(conn, st.redis)
    assert why["sp500"].startswith("FRED ") and why["dax"].startswith("Not connected yet")
    gm.forget()
