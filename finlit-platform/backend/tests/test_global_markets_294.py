"""Task #294: the dashboard's global markets card: overseas indices, gold, crude, the rupee, the dollar and US yields, with 1-day, 1-week and 1-month
moves. Since Global Desk Part 1 (docs/WORLD.md) the card reads FinLit's world data store; tests/test_world_markets.py holds the store's own tests."""
from datetime import date, datetime, timedelta, timezone

from finlit import global_markets as gm
from finlit.world import markets as wm
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

PTS = [(date(2026, 10, 19), 7700.0), (date(2026, 11, 12), 7600.0), (date(2026, 11, 18), 7323.8), (date(2026, 11, 19), 7175.83)]


def test_moves_are_percent_for_prices_and_points_for_a_yield():
    m = gm.moves(PTS, "pts")
    assert m["last"] == 7175.83 and m["asOf"] == "2026-11-19"
    assert m["d1"] == round((7175.83 / 7323.8 - 1) * 100, 2)                 # against the previous close
    assert m["w1"] == round((7175.83 / 7600.0 - 1) * 100, 2)                 # the close on or before a week earlier (12 Nov)
    assert m["m1"] == round((7175.83 / 7700.0 - 1) * 100, 2)                 # on or before 30 days earlier (19 Oct)
    y = gm.moves([(date(2026, 11, 18), 5.07), (date(2026, 11, 19), 5.04)], "%")
    assert y["d1"] == -0.03                                                   # a yield moves in percentage points
    assert gm.moves([], "pts") == {"last": None, "asOf": None, "d1": None, "w1": None, "m1": None, "line": []}


def test_sessions_follow_each_markets_local_hours():
    ny = next(s for s in gm.SERIES if s["key"] == "sp500")
    assert gm.session_now(ny, datetime(2026, 11, 20, 15, 0, tzinfo=timezone.utc))["open"] is True       # 10:00 in New York, a Friday
    assert gm.session_now(ny, datetime(2026, 11, 21, 15, 0, tzinfo=timezone.utc))["open"] is False      # Saturday
    assert gm.session_now(gm.HOME, datetime(2026, 11, 20, 5, 0, tzinfo=timezone.utc))["open"] is True   # 10:30 IST


def test_rows_say_their_source_delay_and_date_or_why_they_are_empty():
    now = datetime(2026, 11, 21, 9, 0, tzinfo=timezone.utc)
    reg = wm.seed_register()
    rates = [(date(2026, 11, 18), 5.07), (date(2026, 11, 19), 5.04)]
    stored = {"us10y": {"fed-h15": rates}, "sp500": {"fred-csv": PTS}}
    no_keys = {"TWELVEDATA_API_KEY": "", "EODHD_API_KEY": ""}
    picked = {s["key"]: wm.pick(s["chain"], stored, reg, env=no_keys, now=now) for s in gm.SERIES}
    out = gm.build(picked, now)
    rows = {r["key"]: r for r in out["rows"]}
    us10y = rows["us10y"]
    assert us10y["last"] == 5.04 and us10y["source"] == "Federal Reserve (H.15)" and us10y["sourceId"] == "fed-h15"
    assert us10y["delay"] == "End of day" and us10y["as_of"] == "2026-11-19" == us10y["asOf"] and us10y["class"] == "rate"
    sp = rows["sp500"]
    assert sp["last"] == 7175.83 and sp["source"] == "FRED" and sp["delay"] == "End of day" and sp["as_of"] == "2026-11-19" and sp["class"] == "index"
    assert sp["place"]["city"] == "New York" and rows["gold"]["place"] is None
    assert rows["dax"]["last"] is None and rows["dax"]["why"].startswith("Not connected yet") and rows["dax"]["live"] == "/markets"
    assert rows["brent"]["why"] == wm.NO_DATA                                 # nothing stored yet
    assert rows["brent"]["instrument"] is None
    assert out["summary"]["indices"] == 1 and out["summary"]["markets"] == 7 and "not investment advice" in out["disclaimer"]
    assert out["sources"].startswith("FRED graph CSV") and "Federal Reserve H.15 data download" in out["sources"]


def test_crude_reads_the_front_month_futures_first_and_the_weekly_eia_spot_behind_them():
    """Task 748, D-03 (seen 15 Dec 2026): the card showed Brent and WTI from EIA's weekly-published spot history (8 Dec) while /world/markets
    had the day's futures figure."""
    now = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
    reg = wm.seed_register()
    spot = [(date(2026, 12, 5), 100.1), (date(2026, 12, 8), 101.36)]
    fut = [(date(2026, 12, 14), 83.0), (date(2026, 12, 15), 83.17), (date(2026, 12, 16), 84.01)]
    both = {"brent": {"eia-spot-hist": spot}, "brent_f": {"yahoo-chart": fut}, "wti": {"eia-spot-hist": spot}}
    chain = {s["key"]: s for s in gm.SERIES}
    assert chain["brent"]["chain"][0] == ("yahoo-chart", "brent_f") and chain["wti"]["chain"][0] == ("yahoo-chart", "wti_f")
    rows = {r["key"]: r for r in gm.build({k: wm.pick(chain[k]["chain"], both, reg, now=now) for k in ("brent", "wti")}, now)["rows"]}
    b = rows["brent"]
    assert (b["last"], b["as_of"], b["sourceId"], b["instrument"]) == (84.01, "2026-12-16", "yahoo-chart", "ICE Brent futures, front month")
    assert b["d1"] == round((84.01 / 83.17 - 1) * 100, 2)                    # futures against futures, never against the spot price
    w = rows["wti"]                                                           # no futures stored: the EIA spot price, said as such
    assert w["sourceId"] in ("eia-spot-hist", None) and w["instrument"] is None


async def test_the_endpoint_answers_everyone_from_the_store(app, anon):  # noqa: F811
    from finlit.world import register
    st = app.state.store
    await register.sync(st.pool)
    gm.forget()
    await st.redis.delete(gm.CACHE_KEY)
    day = date.today() - timedelta(days=1)
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_quotes_daily WHERE symbol IN ('us10y', 'sp500')")
        await conn.executemany("INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class) VALUES ($1, $2, $3, $4, $5, $6)",
                               [("us10y", day - timedelta(days=1), 4.10, None, "fed-h15", "rate"), ("us10y", day, 4.12, 4.10, "fed-h15", "rate"),
                                ("sp500", day, 7000.0, None, "fred-csv", "index")])
    try:
        r = await anon.get("/api/global-markets")
        assert r.status_code == 200 and "public" in r.headers["cache-control"]
        b = r.json()
        rows = {x["key"]: x for x in b["rows"]}
        assert rows["us10y"]["last"] == 4.12 and rows["us10y"]["source"] == "Federal Reserve (H.15)" and rows["us10y"]["delay"] == "End of day"
        assert rows["us10y"]["as_of"] == day.isoformat() and rows["us10y"]["d1"] == 0.02
        assert rows["sp500"]["last"] == 7000.0 and rows["sp500"]["source"] == "FRED" and rows["sp500"]["as_of"] == day.isoformat()
        assert "open" in b["home"] and b["summary"]["markets"] == 7
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM world_quotes_daily WHERE symbol IN ('us10y', 'sp500')")
        gm.forget()
        await st.redis.delete(gm.CACHE_KEY)


def test_a_cached_answer_keeps_its_age_after_a_restart():
    import time
    old = (datetime.now(timezone.utc) - timedelta(minutes=67)).isoformat(timespec="seconds")
    assert time.time() - gm.built_at({"builtAt": old}) > 60 * 60
    assert abs(gm.built_at({}) - time.time()) < 5
